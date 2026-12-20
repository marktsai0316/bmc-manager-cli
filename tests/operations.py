"""Phase 6：全部操作限定獨立 loopback fixture。"""
import os
import sys
import json
import signal
import subprocess
from pathlib import Path
import time

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
sys.dont_write_bytecode = True
from simulator.redfish import fixture
from simulator.operations import SYSTEM, RESET, SENSORS


def command(args):
    launcher = ["bmcmgr.cmd"] if os.name == "nt" else ["bash", "bin/bmcmgr"]
    return launcher + ["-H","127.0.0.1","--port",str(server.server_port),"--ca-file",str(ca),
                       "-o","json"] + args.split()


def run(args, code=0, answer=None):
    if answer is None:
        p = subprocess.run(command(args), stdin=subprocess.DEVNULL, capture_output=True,
                           cwd=root,timeout=90)
        output, err = p.stdout, p.stderr
    else:
        import pty
        master, slave = pty.openpty()
        try:
            p = subprocess.Popen(command(args), stdin=slave, stderr=slave, stdout=subprocess.PIPE,cwd=root)
            os.write(master, answer.encode())
            output,_ = p.communicate(timeout=15)
            err = os.read(master,4096)
        finally:
            os.close(master)
            os.close(slave)
    assert p.returncode==code, (args,p.returncode,err)
    if code:
        return
    if args.startswith("log export"):
        return json.loads(output)
    rows = [json.loads(line)["results"][0]["data"] for line in output.splitlines()]
    return rows[0] if len(rows)==1 else rows


with fixture(hardware=1, faults=["cpu","fan","psu"]) as (server,ca):
    assert run("diag")["TLS"]=="verified"
    assert run("health")["Overall"]=="Critical"
    assert len(run("log critical")["Events"])==3
    assert len(run("log export --severity Critical")["Events"])==3
    assert run("log list --since 2999-01-01")["Events"]==[]
    assert run("power consumption")["Sensors"][0]["Reading"]==0
    assert run("power off --dry-run")["Action"]=="ForceOff"
    assert run("log clear --dry-run")["Status"]=="preview"
    assert not any(m=="POST" for m,_ in server.requests)
    assert len(run("power watch --count 2 --interval 1"))==2
    run("power off",9)
    if os.name != "nt":
        run("power off",12,"off\nwrong\n")
        assert server.hardware[SYSTEM]["PowerState"]=="On"
        for action in ["off","on","restart","graceful-shutdown","cycle","reset"]:
            run("power "+action,0,action+"\n127.0.0.1\n")
            state = "Off" if action in ("off","graceful-shutdown") else "On"
            assert run("power status")["Systems"][0]["PowerState"]==state
        assert len(run("log list")["Events"])==10
        run("log clear",0,"clear\n127.0.0.1\n")
        assert run("log list")["Events"]==[]
        original = server.ops.post
        def slow(path, body):
            result = original(path,body)
            time.sleep(2)
            return result
        server.ops.post = slow
        previous = server.requests.count(("POST",RESET))
        run("power restart -t 1",7,"restart\n127.0.0.1\n")
        assert server.requests.count(("POST",RESET))==previous+1
        time.sleep(1.2)
        proc = subprocess.Popen(command("power watch --interval 2"),cwd=root,stdout=subprocess.PIPE,
                                start_new_session=True)
        assert proc.stdout.readline()
        os.killpg(proc.pid,signal.SIGINT)
        assert proc.wait(timeout=10)==12
    server.hardware[SYSTEM]["Actions"]["#ComputerSystem.Reset"]["ResetType@Redfish.AllowableValues"]=[]
    run("power off --dry-run",6)

with fixture(hardware=1) as (server,ca):
    assert run("health")["Overall"]=="OK"
    del server.hardware[SENSORS+"Rail12V"]["Status"]
    assert run("health sensor")["Overall"]=="Unknown"
print("Power, health, log, watch and diagnostic checks passed")
