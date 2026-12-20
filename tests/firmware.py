"""T09 / V13：只驗證本機測試映像，所有預檢只能 GET。"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from simulator.redfish import fixture
from simulator.operations import BASE, SYSTEM
from fixture_cli import invoke


def preview(filename, target="bmc", code=0):
    cmd = ["bmcmgr.cmd"] if os.name == "nt" else ["bash", "bin/bmcmgr"]
    cmd += ["-H","127.0.0.1","--port",str(server.server_port),"--ca-file",str(ca),
            "firmware","update","--target",target,"--file",str(filename),"--dry-run","-o","json"]
    p = subprocess.run(cmd, cwd=root, stdin=subprocess.DEVNULL, capture_output=True, timeout=90)
    assert p.returncode == code, (p.returncode, p.stderr, p.stdout)
    assert b"command=firmware.update" in p.stderr and f"exit={code}".encode() in p.stderr
    data = json.loads(p.stdout)["results"][0]
    assert data["status"] == ("error" if code else "ok")
    if not code:
        assert data["data"]["Uploaded"] is False
        assert data["data"]["SHA256"] == hashlib.sha256(filename.read_bytes()).hexdigest()
        return data["data"]


with fixture(hardware=1) as (server, ca), tempfile.TemporaryDirectory() as tmp:
    docs = server.hardware
    service = docs[BASE + "UpdateService"]
    component = docs[BASE + "UpdateService/FirmwareInventory/BMC"]
    image = root/"simulator/firmware/bmc.bin"
    bios = image.with_name("bios.bin")
    expected = {"BMC":"2.10", "BIOS":"1.20", "RAID":"2.10", "CPLD":"1.05", "PSU":"1.08", "NIC":"3.20"}
    rows = invoke(server, ca, "firmware inventory")["Firmware"]
    assert len(rows) == 6 and {r["Id"]:r["Version"] for r in rows} == expected
    assert b"BMC" in invoke(server, ca, "firmware bmc", table=True)
    assert invoke(server, ca, "firmware bios")["Firmware"][0]["Version"] == "1.20"
    assert invoke(server, ca, "firmware status")["PreflightOnly"] is False
    for invalid in ("update --target bmc --file demo.bin", "update --target nic --file demo.bin --dry-run",
                    "update --target bmc --dry-run", "update --file demo.bin --dry-run",
                    "inventory --dry-run", "status --target bmc"):
        invoke(server, ca, "firmware " + invalid, 2)
    assert preview(image)["NewVersion"] == "2.11"
    assert preview(bios, "bios")["NewVersion"] == "1.21"
    preview(bios, code=2)
    path = Path(tmp)/"sample image.bin"
    preview(path, code=2)
    path.write_bytes(image.read_bytes())
    assert preview(path)["Status"] == "preview"
    for content in (b"", b"x"*1048577, image.read_bytes()+b" "):
        path.write_bytes(content)
        path.with_suffix(".sha256").write_text(hashlib.sha256(content).hexdigest())
        preview(path, code=2)
    for obj, key, invalid in (
        (service, "ServiceEnabled", False), (service, "MaxImageSizeBytes", 1),
        (service["Oem"]["Bmcmgr"], "Targets", ["BIOS"]),
        (component, "Version", "2.11"), (component, "Version", "2.12"),
        (component, "Version", "unknown"), (component, "Updateable", False),
        (docs[SYSTEM], "Model", "Other"), (docs[SYSTEM], "Manufacturer", "Other"),
        (docs[BASE]["Oem"]["Bmcmgr"], "Simulator", False)):
        original = obj[key]
        obj[key] = invalid
        preview(image, code=6)
        obj[key] = original
    assert component["Version"] == "2.10"
    service["FirmwareInventory"]["@odata.id"] = "https://example.invalid/redfish/v1/Inventory"
    invoke(server, ca, "firmware inventory", 11)
    del docs[BASE]["UpdateService"]
    invoke(server, ca, "firmware status", 6)
    assert all(method == "GET" for method, _ in server.requests)
print("T09/V13 firmware inventory and local preflight passed")
