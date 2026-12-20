"""T05 / T17。只使用臨時 CA、本機 HTTPS 模擬器和隨機測試密碼。"""
import json
import os
from pathlib import Path
import subprocess
import sys
import signal
import time

sys.dont_write_bytecode = True
project = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project))
from simulator.redfish import ROOT, SESSIONS, fixture

launcher = ["bmcmgr.cmd"] if os.name == "nt" else ["bash", "bin/bmcmgr"]


def command(args, trust=True):
    return launcher + ["-o", "json", "-H", "127.0.0.1", "--port", str(server.server_port)] + (
        ["--ca-file", str(ca)] if trust else []) + args.split()


def check(args, code=0, trust=True, bad=False):
    value = "wrong" if bad else server.password
    result = subprocess.run(command(args, trust), input=(value+"\n").encode(), capture_output=True,
                            cwd=project, timeout=30)
    if result.returncode != code:
        raise AssertionError((args, code, result.returncode))
    assert server.password.encode() not in result.stdout+result.stderr
    data = json.loads(result.stdout)
    assert data["summary"]["failed"] == int(bool(code))
    return data["results"][0]["data"]


def write(verb, resource="Item", code=0, preview=False):
    import pty
    import select
    import termios
    body = ca.parent / "changes.json"
    body.write_text('{"Enabled":true}')
    argv = command(f"-u tester redfish {verb} {ROOT}{resource}")
    if verb != "delete":
        argv += ["--data", str(body)]
    if preview:
        argv.append("--dry-run")
    master, slave = pty.openpty()
    proc = subprocess.Popen(argv, stdin=slave, stderr=slave, stdout=subprocess.PIPE, cwd=project)
    logs = bytearray()
    try:
        for prompt, value in [(b"Password:", server.password), (b"Confirm by typing", "127.0.0.1")]:
            if preview and prompt.startswith(b"Confirm"):
                break
            while prompt not in logs:
                if not select.select([master], [], [], 5)[0]:
                    raise RuntimeError((verb, proc.poll()))
                logs.extend(os.read(master, 4096))
            if prompt.startswith(b"Password"):
                for _ in range(100):
                    if not termios.tcgetattr(slave)[3] & termios.ECHO:
                        break
                    select.select([], [], [], .01)
                else:
                    raise RuntimeError("echo")
            os.write(master, (value+"\n").encode())
        out, _ = proc.communicate(timeout=10)
        assert proc.returncode == code, (verb, proc.returncode)
        assert server.password.encode() not in out+logs
        assert json.loads(out)["summary"]["failed"] == int(bool(code))
        assert server.token is None
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        os.close(master)
        os.close(slave)


with fixture() as (server, ca):
    assert check("redfish root")["RedfishVersion"] == "1.16.0"
    check("diag redfish")
    check("redfish root", 10, False)
    check("redfish get /redfish/v1/../oops", 2)
    check("redfish get /redfish/v1/Systems", 4)
    prefix = "-u tester --password-stdin "
    fetch = prefix+"redfish get "+ROOT
    check(fetch+"Systems", 4, bad=True)
    assert len(check(fetch+"Systems")["Members"]) == 2
    assert not server.token and ("DELETE", SESSIONS+"/42") in server.requests
    assert check(fetch+"Echo") == {"Echo": "[redacted]", "Detail": "[redacted]"}
    assert check(prefix+"--auth basic redfish get "+ROOT+"Item")["@odata.etag"] == '"v1"'
    for name, code in [("Denied", 5), ("Missing", 11), ("Retry", 0), ("Expire", 0),
                       ("Cross", 11), ("Loop", 11), ("Redirect", 11), ("Slow -t 1", 7)]:
        check(fetch+name, code)
        assert server.token is None
    if os.name != "nt":
        previous = server.requests.count(("GET", ROOT+"Slow"))
        proc = subprocess.Popen(command(fetch+"Slow"), cwd=project, start_new_session=True,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        proc.stdin.write((server.password+"\n").encode())
        proc.stdin.flush()
        for _ in range(200):
            if server.requests.count(("GET", ROOT+"Slow")) > previous:
                break
            time.sleep(.02)
        else:
            raise RuntimeError("request did not start")
        os.killpg(proc.pid, signal.SIGINT)
        proc.communicate(timeout=10)
        assert proc.returncode == 12 and server.token is None, (proc.returncode, bool(server.token))
        write("patch", preview=True)
        assert ("PATCH", ROOT+"Item") not in server.requests
        for method in ("post", "patch", "put", "delete"):
            write(method)
        write("patch", "Conflict", 11)
        assert server.requests.count(("PATCH", ROOT+"Conflict")) == 1
    server.location = "https://example.invalid/redfish/v1/Sessions/5"
    check(fetch+"Systems", 11)
    assert server.requests[-1] == ("POST", SESSIONS)

for options in ({"expired": True}, {"mismatch": True}):
    with fixture(**options) as (server, ca):
        check("redfish root", 10)
        assert not server.requests
print("Redfish HTTPS tests passed")
