"""T08 BIOS 讀取、暫存、套用與例外處理。"""
import os
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixture_cli import invoke
from simulator.redfish import fixture
from simulator.operations import BASE, SETTINGS, RESET


def run(args, *options, **kwargs):
    return invoke(server, ca, "bios " + args, *options, **kwargs)


with fixture(hardware=1) as (server, ca):
    assert run("info")["BiosVersion"] == "1.20"
    assert len(run("attributes")["Attributes"]) == 7
    assert run("get BootMode")["Value"] == "UEFI"
    assert b"MemoryFrequency" in run("registry", table=True)
    assert len(run("registry")["Registry"]) == 7
    assert run("pending") == {"Pending": {}}
    assert run("set BootMode Legacy --dry-run")["Change"] == {"BootMode": "Legacy"}
    defaults = run("reset-default --dry-run")["Change"]
    assert defaults["BootMode"] == "UEFI" and "MemoryFrequency" not in defaults
    run("get Unknown", 6)
    for invalid in ("set Unknown x", "set MemoryFrequency 4800", "set BootMode Bad", "pending"):
        run(invalid + " --dry-run", 2)
    run("set BootMode Legacy", 9)
    server.hardware[BASE]["Oem"]["Bmcmgr"]["Simulator"] = False
    run("reset-default --dry-run", 6)
    server.hardware[BASE]["Oem"]["Bmcmgr"]["Simulator"] = True
    assert all(method != "PATCH" for method, _ in server.requests)

    ops = server.ops
    tag = ops.etag(SETTINGS)
    assert ops.patch(SETTINGS, {"Attributes": {"BootMode":"Legacy", "MemoryFrequency":"3200"}}, tag) == 400
    assert not ops.bios.pending
    assert ops.patch(SETTINGS, {"Attributes": {"BootMode":"Legacy"}}, tag) == 204
    assert ops.patch(SETTINGS, {"Attributes": defaults}, tag) == 412
    assert run("pending")["Pending"] == {"BootMode":"Legacy"}
    assert run("get BootMode")["Value"] == "UEFI"
    ops.post(RESET, {"ResetType":"ForceOff"})
    assert ops.bios.pending
    ops.post(RESET, {"ResetType":"On"})
    assert run("get BootMode")["Value"] == "Legacy" and not ops.bios.pending
    if os.name != "nt":
        yes = "set\n127.0.0.1\n"
        run("set BootMode UEFI", 12, "no\n")
        run("reset-default", 12, "reset-default\nwrong\n")
        assert not ops.bios.pending
        run("set PowerProfile Performance", answer=yes)
        run("set PowerProfile Balanced", answer=yes)
        assert not ops.bios.pending
        run("set TurboMode Disabled", answer=yes)
        run("set BootMode UEFI", answer=yes)
        assert run("pending")["Pending"] == {"TurboMode":"Disabled", "BootMode":"UEFI"}
        invoke(server, ca, "power restart", answer="restart\n127.0.0.1\n")
        assert run("get TurboMode")["Value"] == "Disabled"
        assert run("pending")["Pending"] == {}
        run("reset-default", answer="reset-default\n127.0.0.1\n")
        assert run("pending")["Pending"] == {"TurboMode":"Enabled"}
        invoke(server, ca, "power cycle", answer="cycle\n127.0.0.1\n")
        assert run("get TurboMode")["Value"] == "Enabled"
        original = ops.patch
        for status, code in ((403, 5), (412, 11)):
            ops.patch = lambda *args: status
            run("set BootMode Legacy", code, yes)

        def disconnect(*args):
            original(*args)
            raise ConnectionResetError

        def slow(*args):
            result = original(*args)
            time.sleep(2)
            return result

        for handler, code in ((disconnect, 3), (slow, 7)):
            ops.patch = handler
            before = server.requests.count(("PATCH", SETTINGS))
            run("set BootMode Legacy -t 1", code, yes)
            assert server.requests.count(("PATCH", SETTINGS)) == before + 1
        time.sleep(1.2)
print("T08 BIOS passed", "(POSIX terminal checks skipped)" if os.name == "nt" else "")
