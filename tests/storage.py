"""T08 / M16：儲存設備探索與故障狀態，只使用本機 HTTPS。"""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixture_cli import invoke
from simulator.redfish import fixture
from simulator.operations import SYSTEM

raid = SYSTEM + "/Storage/RAID"


def run(args, code=0, table=False):
    return invoke(server, ca, args, code, table=table)


with fixture(hardware=1) as (server, ca):
    summary = run("storage list")["Storage"]
    assert [r["Drives"] for r in summary] == [6, 2]
    assert [r["Volumes"] for r in summary] == [2, 0]
    assert run("storage controller")["Controllers"][0]["SupportedDeviceProtocols"] == ["SAS","SATA"]
    drives = run("storage drive")["Drives"]
    assert [r["Protocol"] for r in drives] == ["SAS"]*4 + ["SATA"]*2 + ["NVMe"]*2
    assert [r["CapacityBytes"] for r in drives] == [4000*10**9]*4 + [960*10**9]*2 + [1920*10**9]*2
    assert run("storage drive Drive1")["Drives"] == [drives[0]]
    assert b"Drive8" in run("storage drive", table=True)
    assert [r["CapacityBytes"] for r in run("storage volume")["Volumes"]] == [12*10**12, 960*10**9]
    volumes = run("storage raid")["RAID"]
    assert [(r["RAIDType"],len(r["Drives"])) for r in volumes] == [("RAID5",4),("RAID1",2)]
    assert run("health storage") == {"Overall":"OK","Storage":"OK"}
    run("storage drive Drive99", 6)
    for invalid in ("storage raid create", "storage drive ../bad", "storage list extra", "storage drive --dry-run"):
        run(invalid, 2)
    docs = server.hardware
    del docs[raid + "/Drives/Drive1"]["Status"]
    assert run("health storage")["Overall"] == "Unknown"
    del docs[raid]["Controllers"]
    docs[raid]["StorageControllers"] = [{"MemberId":"C1","Model":"Embedded"}]
    assert run("storage controller")["Controllers"][0]["Id"] == "C1"
    docs[raid]["Drives"] = [{"@odata.id":"https://example.invalid/redfish/v1/Drives/1"}]
    run("storage drive", 11)
    del docs[SYSTEM]["Storage"]
    run("storage list", 6)
    assert run("health storage")["Storage"] == "Unknown"
    assert all(method == "GET" for method, _ in server.requests)

with fixture(hardware=1, faults=["drive"]) as (server, ca):
    assert run("storage drive Drive1")["Drives"][0]["Health"] == "Critical"
    assert run("storage list")["Storage"][0]["Health"] == "Critical"
    data, system = run("storage raid")["RAID"]
    assert data["State"] == "Degraded" and data["Health"] == "Warning" and system["Health"] == "OK"
    assert run("health storage")["Overall"] == "Critical"
    health = run("health")
    assert health["Overall"] == health["Storage"] == "Critical" and health["Sensor"] == "OK"
    events = run("log critical")["Events"]
    assert len(events) == 1 and "Drive1" in events[0]["Message"]
    assert all(method == "GET" for method, _ in server.requests)
print("T08 Storage passed")
