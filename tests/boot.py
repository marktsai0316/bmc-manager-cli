"""T08：以本機 HTTPS 模擬器驗證開機設定及重啟行為。"""
import os
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixture_cli import invoke
from simulator.redfish import fixture
from simulator.operations import BASE, SYSTEM, RESET, SETTINGS


def run(args, *options, **kwargs):
    return invoke(server, ca, "boot " + args, *options, **kwargs)


with fixture(hardware=1) as (server, ca):
    ops = server.ops
    boot = ops.boot
    initial = {"Target": "None", "Mode": "Disabled", "LastBoot": "Hdd"}
    assert run("status") == initial
    order = run("order")["Order"]
    options = run("options")["Options"]
    assert len(order) == len(options) == 4
    assert [r["BootOptionReference"] for r in order] == [r["BootOptionReference"] for r in options]
    assert b"PXE IPv4" in run("options", table=True)
    for name, target in (("pxe","Pxe"), ("hdd","Hdd"), ("usb","Usb"), ("cd","Cd"), ("bios","BiosSetup")):
        assert run("override " + name + " --dry-run") == {"Status":"preview", "Target":target, "Mode":"Once"}
    assert run("override usb continuous --dry-run")["Mode"] == "Continuous"
    assert run("override none --dry-run")["Mode"] == "Disabled"
    for invalid in ("override none once", "override xyz", "override pxe bad", "status --dry-run", "order x"):
        run(invalid, 2)
    run("override cd", 9)
    server.hardware[BASE]["Oem"]["Bmcmgr"]["Simulator"] = False
    run("override usb --dry-run", 6)
    server.hardware[BASE]["Oem"]["Bmcmgr"]["Simulator"] = True
    for key, value in ((boot.target,"Pxe"), (boot.mode,"Once")):
        allowed = boot.data[key + boot.allowed]
        allowed.remove(value)
        run("override pxe --dry-run", 6)
        allowed.append(value)
    assert not any(method == "PATCH" for method, _ in server.requests)
    assert run("status") == initial

    tag = ops.etag(SYSTEM)
    assert ops.patch(SYSTEM, {"Boot":{boot.target:"None", boot.mode:"Once"}}, tag) == 400
    patch = {"Boot":{boot.target:"Pxe", boot.mode:"Once"}}
    assert ops.patch(SYSTEM, patch, tag) == 204
    assert ops.patch(SYSTEM, patch, tag) == 412
    ops.post(RESET, {"ResetType":"On"})
    ops.post(RESET, {"ResetType":"ForceOff"})
    assert run("status")["Mode"] == "Once"
    ops.post(RESET, {"ResetType":"On"})
    assert run("status") == dict(initial, LastBoot="Pxe")
    ops.post(RESET, {"ResetType":"PowerCycle"})
    assert run("status") == initial
    if os.name != "nt":
        yes = "override\n127.0.0.1\n"
        run("override pxe", 12, "no\n")
        run("override pxe", 12, "override\nwrong\n")
        assert run("status") == initial
        invoke(server, ca, "bios set BootMode Legacy", answer="set\n127.0.0.1\n")
        assert run("override bios once", answer=yes)["Status"] == "accepted"
        invoke(server, ca, "power restart", answer="restart\n127.0.0.1\n")
        assert run("status") == dict(initial, LastBoot="BiosSetup")
        assert ops.bios.active["BootMode"] == "Legacy" and not server.hardware[SETTINGS]["Attributes"]
        run("override usb continuous", answer=yes)
        for action in ("reset", "cycle"):
            invoke(server, ca, "power " + action, answer=action + "\n127.0.0.1\n")
            assert run("status") == {"Target":"Usb", "Mode":"Continuous", "LastBoot":"Usb"}
        run("override none", answer=yes)
        assert run("status") == dict(initial, LastBoot="Usb")
        invoke(server, ca, "power restart", answer="restart\n127.0.0.1\n")
        assert run("status") == initial and run("order")["Order"] == order
        original = ops.patch
        for status, code in ((403, 5), (412, 11)):
            ops.patch = lambda *args: status
            run("override hdd", code, yes)

        def disconnect(*args):
            original(*args)
            raise ConnectionResetError

        def slow(*args):
            result = original(*args)
            time.sleep(2)
            return result

        for handler, code in ((disconnect, 3), (slow, 7)):
            ops.patch = handler
            before = server.requests.count(("PATCH", SYSTEM))
            run("override pxe -t 1", code, yes)
            assert server.requests.count(("PATCH", SYSTEM)) == before + 1
        time.sleep(1.2)
print("T08 Boot passed", "(POSIX terminal checks skipped)" if os.name == "nt" else "")
