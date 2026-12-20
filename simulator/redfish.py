"""僅限 loopback 的 HTTPS 測試服務，每次啟動重建測試 CA 與狀態。"""
import base64
import contextlib
import http.server
import json
import os
from pathlib import Path
import secrets
import ssl
import subprocess
import sys
import tempfile
import threading
import time

if __package__:
    from .accounts import Accounts, SERVICE, valid_password
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from accounts import Accounts, SERVICE, valid_password

ROOT = "/redfish/v1/"
SESSIONS = ROOT + "Local/Sessions"


class Handler(http.server.BaseHTTPRequestHandler):
    def handle(self):
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *_):
        pass

    def send(self, code, value=None, **headers):
        payload = json.dumps(value).encode() if value is not None else b""
        self.send_response(code)
        self.send_header("Content-Length", str(len(payload)))
        for key, val in headers.items():
            self.send_header(key.replace("_", "-"), val)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if value is not None:
            try:
                self.wfile.write(payload)
            except OSError:
                pass

    def account_request(self, method, path):
        body = {}
        if method in ("POST", "PATCH"):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 4096:
                    return self.send(400)
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict):
                    return self.send(400)
            except ValueError:
                return self.send(400)
        with self.server.ops.lock:
            actor = self.server.accounts.actor(self.headers)
            if not actor and ("Authorization" in self.headers or "X-Auth-Token" in self.headers):
                return self.send(401)
            code, data, headers = self.server.accounts.handle(method, path, self.headers, body, actor)
        return self.send(code, data, **headers)

    def handle_request(self):
        s, path, verb = self.server, self.path, self.command
        s.requests.append((verb, path))
        if s.hardware and path.startswith((SERVICE, SESSIONS)):
            return self.account_request(verb, path)
        if verb == "GET" and path in s.hardware:
            with s.ops.lock:
                if ("Authorization" in self.headers or "X-Auth-Token" in self.headers) and not s.accounts.actor(self.headers):
                    return self.send(401)
                s.tasks.advance()
                if path in s.tasks.versions:
                    s.tasks.refresh(path)
                    return self.send(200, s.hardware[path], **s.tasks.headers(path))
                if path == s.drive:
                    return self.send(200, s.media.drive, ETag=s.media.etag)
                s.ops.update()
                if path in s.ops.versions:
                    return self.send(200, s.hardware[path], ETag=s.ops.etag(path), Allow="GET, PATCH")
                return self.send(200, s.hardware[path])
        if verb == "DELETE" and s.hardware and path in s.tasks.versions:
            with s.ops.lock:
                if s.accounts.managed or "Authorization" in self.headers or "X-Auth-Token" in self.headers:
                    actor = s.accounts.actor(self.headers)
                    if not actor:
                        return self.send(401)
                    if s.accounts.rows[actor]["RoleId"] == "ReadOnly":
                        return self.send(403)
                return self.send(s.tasks.cancel(path, self.headers.get("If-Match")))
        patchable = verb == "PATCH" and s.hardware and path in s.ops.versions
        if patchable or (verb == "POST" and s.hardware and path in (*s.actions, s.simulate)):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 1024:
                    return self.send(400)
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict):
                    return self.send(400)
            except ValueError:
                return self.send(400)
            with s.ops.lock:
                if s.accounts.managed or "Authorization" in self.headers or "X-Auth-Token" in self.headers:
                    actor = s.accounts.actor(self.headers)
                    if not actor:
                        return self.send(401)
                    if s.accounts.rows[actor]["RoleId"] == "ReadOnly":
                        return self.send(403)
                    if path == s.simulate and s.accounts.rows[actor]["RoleId"] != "Administrator":
                        return self.send(403)
                if path in s.media.actions:
                    code = s.media.post(path, body, self.headers.get("If-Match"))
                    if code == 204 and s.media.scenario == "disconnect":
                        self.close_connection = True
                        return
                    return self.send(code)
                if path == s.simulate:
                    code, uri = s.tasks.submit(body)
                    if code != 202:
                        return self.send(code)
                    if s.tasks.scenario == "disconnect":
                        self.close_connection = True
                        return
                    return self.send(202, {"@odata.id":uri}, Location=uri, Retry_After="1")
                if patchable:
                    return self.send(s.ops.patch(path, body, self.headers.get("If-Match")))
                return self.send(s.ops.post(path, body))
        if path == ROOT:
            return self.send(200, {"RedfishVersion": "1.16.0", "Systems": {"@odata.id": ROOT+"Systems"},
                                   "SessionService": {"@odata.id": ROOT+"Local"}})
        if path == ROOT+"Local":
            return self.send(200, {"Sessions": {"@odata.id": SESSIONS}})
        if s.hardware:
            return self.send(404)
        if path == SESSIONS and verb == "POST":
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if data != {"UserName": "tester", "Password": s.password}:
                return self.send(401)
            s.token = secrets.token_hex(24)
            return self.send(201, {}, Location=s.location, X_Auth_Token=s.token)
        basic = "Basic " + base64.b64encode(("tester:"+s.password).encode()).decode()
        if not ((s.token and self.headers.get("X-Auth-Token") == s.token)
                or self.headers.get("Authorization") == basic):
            return self.send(401)
        if path == SESSIONS+"/42" and verb == "DELETE":
            s.token = None
            return self.send(204)
        if path == ROOT+"Systems":
            return self.send(200, {"Members": [{"Id": "one"}], "Members@odata.nextLink": ROOT+"Systems?page=2"})
        if path == ROOT+"Systems?page=2":
            return self.send(200, {"Members": [{"Id": "two"}], "Password": s.password})
        if path == ROOT+"Echo":
            return self.send(200, {"Echo": s.password, "Detail": s.token, "PrivateKey": s.password})
        if path == ROOT+"Loop":
            return self.send(200, {"Members": [], "Members@odata.nextLink": path})
        if path == ROOT+"Cross":
            return self.send(200, {"Members": [], "Members@odata.nextLink": "https://example.invalid/redfish/v1/"})
        if path == ROOT+"Redirect":
            return self.send(302, Location="https://example.invalid/")
        if path == ROOT+"Slow":
            time.sleep(2)
            return self.send(200, {})
        if path in (ROOT+"Retry", ROOT+"Expire") and s.requests.count((verb, path)) == 1:
            return self.send(429 if path.endswith("Retry") else 401, Retry_After="0")
        if path in (ROOT+"Retry", ROOT+"Expire", ROOT+"Task"):
            return self.send(200, {"Status": "ok"})
        if path == ROOT+"Denied":
            return self.send(403)
        if path in (ROOT+"Item", ROOT+"Conflict"):
            if verb == "GET":
                return self.send(200, {"Id": "one"}, ETag='"v1"', Allow="GET, PUT, PATCH, DELETE")
            if verb == "POST":
                self.rfile.read(int(self.headers["Content-Length"]))
                return self.send(202, {}, Location=ROOT+"Task", Retry_After="0")
            if self.headers.get("If-Match") != '"v1"' or path.endswith("Conflict"):
                return self.send(412)
            if verb != "DELETE":
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if data != {"Enabled": True}:
                    return self.send(400)
            return self.send(204)
        return self.send(404)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = handle_request


class Revocations(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        data = self.server.crl
        self.send_response(200)
        self.send_header("Content-Type", "application/pkix-crl")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@contextlib.contextmanager
def fixture(expired=False, mismatch=False, port=0, hardware=0, faults=(), admin_password=None, firmware_scenario="success", media_scenario="success"):
    with tempfile.TemporaryDirectory() as folder, http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), Revocations) as crls:
        ca = Path(folder) / "ca.pem"
        tool = "openssl"
        if os.name == "nt":
            git = Path(os.environ["ProgramFiles"]) / "Git"
            packaged = Path(__file__).resolve().parents[1] / "runtime/python/openssl.exe"
            tool = str(packaged if packaged.is_file() else next(
                git / sub / "bin/openssl.exe" for sub in ("ucrt64", "mingw64", "usr")
                if (git / sub / "bin/openssl.exe").exists()))

        def cert(*args):
            subprocess.run([tool, *args], cwd=folder, capture_output=True, check=True)

        Path(folder, "test.cnf").write_text("""[req]
distinguished_name=dn
[dn]
[ca]
default_ca=local
[local]
database=index
serial=serial
new_certs_dir=.
certificate=ca.pem
private_key=ca.key
default_md=sha256
policy=names
[names]
commonName=supplied
""")
        cert("req", "-config", "test.cnf", "-new", "-x509", "-nodes", "-newkey", "rsa:2048", "-days", "1",
             "-keyout", "ca.key", "-out", "ca.pem", "-subj", "/CN=LocalTestCA",
             "-addext", "basicConstraints=critical,CA:TRUE",
             "-addext", "keyUsage=critical,keyCertSign,cRLSign", "-addext", "subjectKeyIdentifier=hash")
        cert("req", "-config", "test.cnf", "-new", "-nodes", "-newkey", "rsa:2048", "-keyout", "test.key",
             "-out", "test.csr", "-subj", "/CN=localhost")
        san = "DNS:wrong.invalid" if mismatch else "IP:127.0.0.1"
        url = f"http://127.0.0.1:{crls.server_port}/{secrets.token_hex(8)}.crl"
        Path(folder, "ext").write_text("subjectAltName="+san+"\nextendedKeyUsage=serverAuth\n"
                                       "authorityKeyIdentifier=keyid:always\ncrlDistributionPoints=URI:"+url+"\n")
        Path(folder, "index").touch()
        Path(folder, "serial").write_text("01\n")
        dates = ["-startdate", "200101000000Z", "-enddate", "210101000000Z"] if expired else ["-days", "1"]
        cert("ca", "-batch", "-config", "test.cnf", "-notext", "-in", "test.csr",
             *dates, "-extfile", "ext", "-out", "test.pem")
        cert("ca", "-gencrl", "-config", "test.cnf", "-crldays", "1", "-out", "test.crl")
        cert("crl", "-in", "test.crl", "-outform", "DER", "-out", "test.der")
        crls.crl = Path(folder, "test.der").read_bytes()
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(Path(folder, "test.pem"), Path(folder, "test.key"))
        with http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
            server.hardware = {}
            if hardware:
                if __package__:
                    from .hardware import resources
                    from .tasks import Tasks, SIMULATE
                    from .media import Media, DRIVE
                    from .operations import Operations, RESET, CLEAR
                else:
                    from hardware import resources
                    from tasks import Tasks, SIMULATE
                    from media import Media, DRIVE
                    from operations import Operations, RESET, CLEAR
                server.hardware = resources(hardware)
                server.tasks = Tasks(server.hardware, firmware_scenario)
                server.simulate = SIMULATE
                server.accounts = Accounts(server.hardware, admin_password)
                admin_password = None
                server.ops = Operations(server.hardware, faults)
                server.media = Media(server.ops, media_scenario)
                server.drive = DRIVE
                server.actions = (RESET, CLEAR, *server.media.actions)
            # 延後至工作執行緒才交握，避免閒置連線阻塞 shutdown。
            server.socket = ctx.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
            server.token, server.password = None, None if hardware else secrets.token_hex(20) + '"\\! $'
            server.location, server.requests = SESSIONS+"/42", []
            thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
            crl_thread = threading.Thread(target=crls.serve_forever, args=(0.05,), daemon=True)
            crl_thread.start()
            thread.start()
            try:
                yield server, ca
            finally:
                server.shutdown()
                crls.shutdown()
                crl_thread.join()
                thread.join()


def wait_for_stop():
    import sys
    stop = threading.Event()

    def read_command():
        try:
            for line in sys.stdin:
                if line.strip().lower() in ("q", "quit", "exit"):
                    stop.set()
                    return
        except (OSError, ValueError):
            return

    print("Press Ctrl+C or type q and press Enter to stop.", file=sys.stderr, flush=True)
    try:
        threading.Thread(target=read_command, daemon=True).start()
        # Windows Python 3.12 無限等待時可能無法處理 Ctrl+C。
        while not stop.wait(0.1):
            pass
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, choices=range(1, 33), default=1)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--fault", choices=["cpu","fan","psu","drive"], action="append", default=[])
    parser.add_argument("--admin-prompt", action="store_true", help="Set temporary tester password interactively")
    parser.add_argument("--media-scenario", choices=["success", "failure", "denied", "disconnect"],
                        default="success", help="Virtual media action result")
    parser.add_argument("--firmware-scenario", choices=["success", "failure", "disconnect", "timeout"],
                        default="success")
    options = parser.parse_args()
    admin = None
    if options.admin_prompt:
        import getpass
        import warnings
        if not sys.stdin.isatty() or options.count != 1:
            parser.error("Use an interactive terminal and one simulator")
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            try:
                admin = getpass.getpass("Temporary tester password (12-128 printable ASCII): ")
                if not valid_password(admin) or admin != getpass.getpass("Repeat password: "):
                    parser.error("Invalid password or mismatch")
            except (getpass.GetPassWarning, EOFError, KeyboardInterrupt):
                parser.error("Secure input unavailable or cancelled")
    if not 0 <= options.port <= 65536-options.count:
        parser.error("Invalid port range")
    with contextlib.ExitStack() as stack:
        try:
            instances = [stack.enter_context(fixture(port=options.port+i if options.port else 0,
                                                     hardware=i+1, faults=options.fault, admin_password=admin,
                                                     firmware_scenario=options.firmware_scenario,
                                                     media_scenario=options.media_scenario))
                         for i in range(options.count)]
            admin = None
        except OSError as exc:
            parser.error(str(exc))
        manifest = instances[0][1].parent / "instances.json"
        manifest.write_text(json.dumps([dict(host="127.0.0.1", port=s.server_port, ca=str(c))
                                        for s, c in instances]))
        with contextlib.suppress(KeyboardInterrupt):
            if options.count > 1:
                print(f'discover --simulator "{manifest}"', flush=True)
            for server, ca in instances:
                print(f'-H 127.0.0.1 --port {server.server_port} --ca-file "{ca}" redfish root', flush=True)
            if options.count == 1:
                print(f'discover --simulator "{manifest}"', flush=True)
            wait_for_stop()
    print("Simulator stopped.", flush=True)
