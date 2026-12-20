"""T09 / V13：本機模擬更新、回讀版本、競爭與結果不明。"""
import http.client
import json
import os
from pathlib import Path
import signal
import secrets
import ssl
import subprocess
import sys
import time

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from fixture_cli import invoke
from simulator.redfish import fixture
from simulator.tasks import IMAGES, SIMULATE, INVENTORY, TASKS, UPDATE
from simulator.operations import SYSTEM, MANAGER


def arguments(target):
    return f"firmware update --target {target} --file simulator/firmware/{target}.bin --wait --interval 1"


def post(target, expected, corrupt=False):
    old, new, digest = IMAGES[target]
    body = {"Target":target, "CurrentVersion":old, "NewVersion":new, "SHA256":"wrong" if corrupt else digest}
    conn = http.client.HTTPSConnection("127.0.0.1", server.server_port,
                                       context=ssl.create_default_context(cafile=str(ca)), timeout=10)
    try:
        conn.request("POST", SIMULATE, json.dumps(body))
        res = conn.getresponse()
        assert res.status == expected, (res.status, expected)
        return res.getheader("Location")
    finally:
        conn.close()


def update(target, code=0, answer=None, extra="", interrupt=False):
    import pty
    import select
    cmd = ["bash","bin/bmcmgr","-H","127.0.0.1","--port",str(server.server_port),
           "--ca-file",str(ca),"-o","json",*arguments(target).split(),*extra.split()]
    master, slave = pty.openpty()
    proc = subprocess.Popen(cmd, cwd=root, stdin=slave, stderr=slave,
                            stdout=subprocess.PIPE, start_new_session=True)
    logs = bytearray()
    try:
        os.write(master, (answer or (target+"\n127.0.0.1\n")).encode())
        if interrupt:
            while b"accepted" not in logs:
                assert select.select([master], [], [], 12)[0]
                logs.extend(os.read(master,4096))
            os.killpg(proc.pid,signal.SIGINT)
        out,_ = proc.communicate(timeout=30)
        while select.select([master], [], [], 0)[0]:
            logs.extend(os.read(master,4096))
        assert proc.returncode == code, (proc.returncode,code,out,logs)
        if interrupt:
            assert b"result=Submitting" in logs
        else:
            assert b"command=firmware.update" in logs and f"exit={code}".encode() in logs
            row = json.loads(out)["results"][0]
            assert row["status"] == ("error" if code else "ok")
            return row["data"]
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        os.close(master)
        os.close(slave)


with fixture(hardware=1) as (server,ca):
    server.hardware["/redfish/v1/TaskService"]["ServiceEnabled"] = False
    invoke(server,ca,arguments("bmc"),6)
    server.hardware["/redfish/v1/TaskService"]["ServiceEnabled"] = True
    caps = server.hardware[UPDATE]["Oem"]["Bmcmgr"]
    caps["SimulateUpdate"] = "https://example.invalid/other"
    invoke(server,ca,arguments("bmc"),6)
    caps["SimulateUpdate"] = SIMULATE
    invoke(server,ca,arguments("bmc"),9)
    assert not any(verb=="POST" for verb,_ in server.requests)
    post("BMC",400,True)
    server.tasks.update_duration = 60
    path = post("BMC",202)
    assert path == TASKS + "/8"
    post("BIOS",409)
    invoke(server,ca,arguments("bios"),6)
    assert invoke(server,ca,"firmware status")["ActiveTask"] == "8"
    invoke(server,ca,"task cancel 8 --dry-run",6)
    server.tasks.update_duration = .001
    assert invoke(server,ca,"task status 8")["TaskState"] == "Completed"
    assert server.hardware[MANAGER]["FirmwareVersion"] == "2.11"
    post("BMC",409)
    assert post("BIOS",202) == TASKS + "/9"
    time.sleep(.02)
    assert invoke(server,ca,"firmware bios")["Firmware"][0]["Version"] == "1.21"
    assert server.hardware[SYSTEM]["BiosVersion"] == "1.21"

with fixture(hardware=1,admin_password=secrets.token_hex(20)) as (server,ca):
    post("BMC",401)

if os.name != "nt":
    with fixture(hardware=1) as (server,ca):
        server.tasks.update_duration = 1.4
        update("bmc",12,"no\n")
        update("bmc",12,"bmc\nwrong\n")
        assert not any(verb=="POST" for verb,_ in server.requests)
        for target in ("bmc","bios"):
            row = update(target)
            assert row["Status"]=="Verified" and row["Uploaded"] is False
            assert row["ObservedVersion"]==IMAGES[target.upper()][1] and row["PercentComplete"]==100
            update(target,6)
        assert server.requests.count(("POST",SIMULATE)) == 2

    for scenario, code, outcome in (("failure",11,"Failed"), ("timeout",7,"Unknown"),
                                    ("disconnect",3,"Unknown"), ("success",12,None)):
        with fixture(hardware=1,firmware_scenario=scenario) as (server,ca):
            if scenario=="failure":
                server.tasks.update_duration = .05
            row = update("bmc",code,extra="--wait-timeout 1" if scenario=="timeout" else "",
                         interrupt=scenario=="success")
            if outcome:
                assert row["Status"] == outcome
            assert server.requests.count(("POST",SIMULATE)) == 1
            assert not any(verb=="DELETE" for verb,_ in server.requests)
            if scenario=="failure":
                assert server.hardware[INVENTORY+"BMC"]["Version"] == "2.10"
            else:
                server.tasks.update_duration = .001
                assert invoke(server,ca,"task status 8")["TaskState"] == "Completed"
                assert server.hardware[INVENTORY+"BMC"]["Version"] == "2.11"

    with fixture(hardware=1) as (server,ca):
        server.tasks.update_duration = .01
        original = server.tasks.advance

        def mismatch():
            original()
            if server.hardware.get(TASKS+"/8",{}).get("TaskState") == "Completed":
                server.hardware[INVENTORY+"BMC"]["Version"] = "2.10"

        server.tasks.advance = mismatch
        assert update("bmc",11)["Status"] == "Mismatch"
print("T09/V13 simulated update passed", "(POSIX terminal checks skipped)" if os.name == "nt" else "")
