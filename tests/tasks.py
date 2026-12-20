"""T09 / M25：進度、結果不明、取消與停止追蹤。"""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from fixture_cli import invoke
from simulator.redfish import fixture
from simulator.tasks import TASKS

job = TASKS + "/2"


def run(args, code=0, answer=None, table=False):
    return invoke(server, ca, "task " + args, code, answer, table)


def cmd(args):
    launcher = ["bmcmgr.cmd"] if os.name == "nt" else ["bash", "bin/bmcmgr"]
    return launcher + ["-H","127.0.0.1","--port",str(server.server_port),"--ca-file",str(ca),
                       "-o","json","task",*args.split()]


def result(args, code):
    proc = subprocess.run(cmd(args), cwd=root, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    assert proc.returncode == code, (args,proc.returncode,proc.stdout,proc.stderr)
    row = json.loads(proc.stdout)["results"][0]
    assert row["status"] == ("error" if code else "ok")
    return row["data"], proc.stderr


with fixture(hardware=1) as (server,ca):
    server.tasks.duration = 1.8
    final, log = result("wait 1 --interval 1 --wait-timeout 15", 0)
    assert final["TaskState"] == "Completed" and final["PercentComplete"] == 100
    assert b"New" in log and b"100%" in log
    rows = run("list")["Tasks"]
    assert len(rows) == 7 and rows[1]["Id"] == "2"
    assert b"Running" in run("status 2", table=True)
    assert run("status 4")["Message"] == "Simulated validation failure"
    for key, state in (("4","Exception"), ("5","Cancelled"), ("7","Unknown")):
        row, _ = result("wait " + key, 11)
        assert row["TaskState"] == state
    run("wait 4", 11, table=True)
    before = server.requests.count(("GET",job))
    row, _ = result("wait 2 --interval 20 --wait-timeout 1", 7)
    assert row["TaskState"] == "Unknown"
    assert server.requests.count(("GET",job)) == before + 1
    run("status 99", 11)
    run("wait 2 --count 1", 2)
    run("status 2 --interval 3", 2)
    run("status 2 --dry-run", 2)
    run("cancel 6 --dry-run", 6)
    run("cancel 3 --dry-run", 6)
    assert run("cancel 2 --dry-run")["Status"] == "preview"
    run("cancel 2", 9)
    assert run("status 2")["TaskState"] == "Running"
    server.hardware[job]["PercentComplete"] = 120
    run("status 2", 11)
    server.hardware[job]["PercentComplete"] = 40
    ref = server.hardware[TASKS]["Members"][1]
    ref["@odata.id"] = "https://example.invalid" + job
    run("status 2", 11)
    ref["@odata.id"] = job
    assert all(method == "GET" for method,_ in server.requests)
    assert server.tasks.cancel(job, '"old"') == 412
    if os.name != "nt":
        proc = subprocess.Popen(cmd("wait 2 --interval 5"), cwd=root, stderr=subprocess.PIPE,
                                stdout=subprocess.PIPE, start_new_session=True)
        try:
            assert b"Running" in proc.stderr.readline()
            os.killpg(proc.pid, signal.SIGINT)
            assert proc.wait(timeout=10) == 12
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        assert run("status 2")["TaskState"] == "Running"
        run("cancel 2", 12, "no\n")
        run("cancel 2", 12, "cancel\nwrong\n")
        assert ("DELETE",job) not in server.requests
        yes = "cancel\n127.0.0.1\n"
        original = server.tasks.cancel
        for status, code in ((403,5),(412,11)):
            server.tasks.cancel = lambda *_: status
            run("cancel 2", code, yes)
        server.tasks.cancel = original
        assert run("cancel 2", answer=yes)["TaskState"] == "Cancelled"
        run("cancel 2 --dry-run",6)
    else:
        assert server.tasks.cancel(job, server.tasks.headers(job)["ETag"]) == 204
    assert run("status 2")["TaskState"] == "Cancelled"

if os.name != "nt":
    with fixture(hardware=1) as (server,ca):
        original = server.tasks.cancel

        def disconnect(*args):
            original(*args)
            raise ConnectionResetError

        server.tasks.cancel = disconnect
        run("cancel 2", 3, "cancel\n127.0.0.1\n")
        assert server.requests.count(("DELETE",job)) == 1
        assert run("status 2")["TaskState"] == "Cancelled"
print("T09 Task passed", "(POSIX terminal checks skipped)" if os.name == "nt" else "")
