"""M15/T08：隔離帳號生命週期、權限與隱藏輸入測試。"""
import http.client
import json
import os
from pathlib import Path
import secrets
import ssl
import subprocess
import sys
import time

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from fixture_cli import invoke
from simulator.redfish import fixture, SESSIONS
from simulator.accounts import ACCOUNTS
from simulator.operations import RESET

admin, first, second = [secrets.token_hex(12) + '"\\! $' for _ in range(3)]


def request(method, path, body=None, token=None, tag=None, code=200):
    headers = {}
    if token:
        headers["X-Auth-Token"] = token
    if tag:
        headers["If-Match"] = tag
    conn = http.client.HTTPSConnection("127.0.0.1", server.server_port,
                                       context=ssl.create_default_context(cafile=str(ca)), timeout=10)
    try:
        conn.request(method, path, json.dumps(body) if body is not None else None, headers)
        res = conn.getresponse()
        data = res.read()
        assert res.status == code, (method, path, res.status, code)
        assert all(s.encode() not in data for s in (admin, first, second))
        return res.headers
    finally:
        conn.close()


def login(name, password, code=201):
    return request("POST", SESSIONS, {"UserName":name, "Password":password}, code=code).get("X-Auth-Token")


def change(method, path, body, code=204, token=None):
    return request(method, path, body, token or auth, request("GET",path)["ETag"], code)


def interactive(args, code=0, new=None, cancel=None, actor="tester", password=admin):
    import pty
    import select
    import termios

    cmd = ["bash", "bin/bmcmgr", "-H", "127.0.0.1", "--port", str(server.server_port),
           "--ca-file", str(ca), "-o", "json", "-u", actor, "user", *args.split()]
    master, slave = pty.openpty()
    proc = subprocess.Popen(cmd, cwd=root, stdin=slave, stderr=slave, stdout=subprocess.PIPE)
    logs = bytearray()
    prompts = [(b"Password:", password, True)]
    if code not in (4, 5, 9):
        prompts.append((b"Type ", "wrong" if cancel == 1 else args.split()[1], False))
        if cancel != 1:
            prompts.append((b"Confirm by typing", "wrong" if cancel == 2 else "127.0.0.1", False))
    if new:
        prompts += [(b"New test password", new[0], True), (b"Repeat new password", new[1], True)]
    try:
        for prompt, value, hidden in prompts:
            while prompt not in logs:
                assert select.select([master], [], [], 10)[0], (args, prompt, proc.poll())
                logs.extend(os.read(master, 4096))
            if hidden:
                for _ in range(100):
                    if not termios.tcgetattr(slave)[3] & termios.ECHO:
                        break
                    time.sleep(.01)
                else:
                    raise AssertionError("terminal echo enabled")
            os.write(master, (value + "\n").encode())
        out, _ = proc.communicate(timeout=20)
        while select.select([master], [], [], 0)[0]:
            logs.extend(os.read(master, 4096))
        assert all(s.encode() not in out+logs for s in (admin, first, second))
        assert proc.returncode == code, (args, proc.returncode, code)
        assert b"command=user." in logs and f"exit={code}".encode() in logs
        assert json.loads(out)["summary"]["failed"] == int(bool(code))
        assert not server.accounts.sessions
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        os.close(master)
        os.close(slave)


with fixture(hardware=1) as (server, ca):
    assert invoke(server, ca, "user list")["Accounts"] == [
        {"Id":"1","UserName":"tester","Enabled":True,"RoleId":"Administrator"}]
    assert b"tester" in invoke(server, ca, "user list", table=True)
    for args in ("add demo Operator","password tester","enable tester","role tester Administrator"):
        assert invoke(server, ca, "user " + args + " --dry-run")["Status"] == "preview"
    for args in ("disable tester","delete tester","role tester ReadOnly"):
        invoke(server, ca, "user " + args + " --dry-run", 5)
    for args in ("add tester Operator","add demo Root","password demo extra","delete missing"):
        invoke(server, ca, "user " + args + " --dry-run", 2)
    invoke(server, ca, "user add demo Operator", 4)
    invoke(server, ca, "-u tester user add demo Operator", 6)
    assert all(method == "GET" for method, _ in server.requests)

with fixture(hardware=1, admin_password=admin) as (server, ca):
    auth = login("tester", admin)
    path = ACCOUNTS + "/2"
    body = {"UserName":"demo", "RoleId":"Operator", "Password":first}
    request("POST", ACCOUNTS, body, code=401)
    stale = request("GET", ACCOUNTS)["ETag"]
    change("POST", ACCOUNTS, body, 201)
    request("DELETE", path, token=auth, tag=stale, code=412)
    change("POST", ACCOUNTS, body, 409)
    operator = login("demo", first)
    change("PATCH", path, {"RoleId":"Administrator"}, 403, operator)
    request("POST", RESET, {"ResetType":"On"}, operator, code=204)
    change("PATCH", path, {"RoleId":"ReadOnly"})
    request("GET", ACCOUNTS, token=operator, code=401)
    reader = login("demo", first)
    request("POST", RESET, {"ResetType":"On"}, reader, code=403)
    change("PATCH", path, {"Password":second})
    request("GET", ACCOUNTS, token=reader, code=401)
    login("demo", first, 401)
    change("PATCH", path, {"Enabled":False})
    login("demo", second, 401)
    change("PATCH", path, {"Enabled":True})
    login("demo", second)
    change("PATCH", path, {"RoleId":"Administrator"})
    change("DELETE", ACCOUNTS+"/1", None, 403)
    change("DELETE", path, None)
    for method, body in (("DELETE",None), ("PATCH",{"Enabled":False}), ("PATCH",{"RoleId":"Operator"})):
        change(method, ACCOUNTS+"/1", body, 403)

if os.name != "nt":
    with fixture(hardware=1, admin_password=admin) as (server, ca):
        interactive("add demo Operator", 12, cancel=1)
        interactive("add demo Operator", 12, cancel=2)
        interactive("add demo Operator", 2, (first, second))
        interactive("add demo Operator", new=(first, first))
        interactive("disable tester", 5)
        interactive("role demo ReadOnly", 5, actor="demo", password=first)
        interactive("disable demo")
        interactive("enable demo")
        interactive("role demo ReadOnly")
        interactive("password demo", new=(second, second))
        assert server.accounts.authenticate("demo", second)
        assert not server.accounts.authenticate("demo", first)
        interactive("delete demo")
        assert len(server.accounts.rows) == 1
        original = server.accounts.handle

        def lose_reply(method, path, *args):
            result = original(method, path, *args)
            if method == "POST" and path == ACCOUNTS:
                raise ConnectionResetError
            return result

        server.accounts.handle = lose_reply
        before = server.requests.count(("POST", ACCOUNTS))
        interactive("add demo Operator", 3, (first, first))
        assert server.requests.count(("POST", ACCOUNTS)) == before + 1

        def slow_reply(method, path, *args):
            result = original(method, path, *args)
            if method == "PATCH":
                time.sleep(1.5)
            return result

        server.accounts.handle = slow_reply
        before = sum(method == "PATCH" for method, _ in server.requests)
        interactive("disable demo -t 1", 7)
        assert sum(method == "PATCH" for method, _ in server.requests) == before + 1
print("T08 AccountService passed", "(POSIX terminal checks skipped)" if os.name == "nt" else "")
