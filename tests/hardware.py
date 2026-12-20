"""T06 使用獨立 SQLite 與 HTTPS fixture，不存取使用者資產。"""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from simulator.redfish import fixture, ROOT


def cli(*args, code=0, table=False):
    launcher = ["bmcmgr.cmd"] if os.name == "nt" else ["bash", "bin/bmcmgr"]
    cmd = launcher + ([] if table else ["-o","json"]) + list(map(str,args))
    p = subprocess.run(cmd, cwd=root, env=env, capture_output=True, timeout=100,
                       stdin=subprocess.DEVNULL)
    if p.returncode != code:
        raise RuntimeError((args, p.returncode, p.stderr[:200]))
    if table or code:
        return p.stdout
    data = json.loads(p.stdout)
    return data if "results" not in data else data["results"][0]["data"]


with tempfile.TemporaryDirectory() as tmp, fixture(hardware=1) as (a,ca), fixture(hardware=2) as (b,cb):
    env = dict(os.environ, LOCALAPPDATA=tmp, XDG_DATA_HOME=tmp)
    folder = Path(tmp)/"bmcmgr"
    if os.name == "nt":
        folder /= "data"
    folder.mkdir(mode=0o700,parents=True)
    db = folder/"devices.sqlite3"
    sql = (root/"database/migrations/001.sql").read_text()
    with sqlite3.connect(db) as conn:
        conn.executescript(sql)
        conn.execute("INSERT INTO schema_version VALUES(1,'old',?)",(hashlib.sha256(sql.encode()).hexdigest(),))
        conn.execute("PRAGMA user_version=1")
    conn.close()
    db.chmod(0o600)
    manifest = Path(tmp)/"instances.json"
    nodes = [dict(host="127.0.0.1",port=s.server_port,ca=str(cert)) for s,cert in [(a,ca),(b,cb)]]
    manifest.write_text(json.dumps(nodes))
    saved = cli("discover","--simulator",manifest,"--save")["candidates"]
    assert len(saved)==2 and len(list(folder.glob("devices-v1-*.sqlite3")))==1
    replacement = Path(tmp)/"new-ca.pem"
    replacement.write_bytes(ca.read_bytes())
    nodes[0]["ca"] = str(replacement)
    manifest.write_text(json.dumps(nodes))
    updated = cli("discover","--simulator",manifest,"--save")["candidates"]
    assert all(n["action"]=="added" for n in saved)
    assert [(n["alias"],n["port"]) for n in updated]==[(n["alias"],n["port"]) for n in saved]
    assert all(n["action"]==("updated" if n["port"]==a.server_port else "unchanged") for n in updated)
    alias = next(n["alias"] for n in saved if n["port"]==a.server_port)
    dev = ["-d",alias]
    assert Path(cli("device","info",alias)["ca_file"])==replacement.resolve()
    assert cli("device","ping",alias)["Status"]=="ok"
    assert cli(*dev,"system","info")["Systems"][0]["MemoryGiB"]==512
    assert cli(*dev,"bmc","version")["Managers"][0]["FirmwareVersion"]=="2.10"
    assert b"Demo" in cli(*dev,"system","cpu",table=True)
    assert len(cli(*dev,"system","memory")["Memory"])==8
    assert len(cli(*dev,"system","pcie")["PCIeDevices"])==2
    readings = cli(*dev,"sensor","list")["Sensors"]
    assert any(s["Unit"]=="V" and s["Reading"]==12.1 for s in readings)
    assert any(s["Reading"]==0 for s in readings)
    assert len(cli(*dev,"sensor","fan")["Sensors"])==2
    assert cli(*dev,"sensor","temperature")["Sensors"][0]["Unit"]=="°C"
    assert cli(*dev,"sensor","threshold")["Sensors"][0]["Thresholds"]["UpperCritical"]==90
    assert cli(*dev,"inventory","refresh")["source"]=="live"
    size = len(a.requests)
    assert cli(*dev,"inventory","export")["source"]=="cache" and len(a.requests)==size
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE inventory SET observed_at='2001-01-01T00:00:00+00:00'")
    conn.close()
    a.hardware[ROOT+"Systems"]["Members"].append({"Id":"extra"})
    values = cli(*dev,"inventory","list")
    assert values["source"]=="live" and len(values["Systems"])==2
    assert values["Systems"][1]["Health"] is None
    cli(*dev,"system","info","--ca-file",cb,code=10)
    assert all(method=="GET" for method,path in a.requests+b.requests)
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE devices SET simulator=0,ca_file=NULL,alias='demo01' WHERE alias=?", (alias,))
        conn.execute("DELETE FROM devices WHERE alias!='demo01'")
    save = ["discover","--simulator",manifest,"--save"]
    cli(*save,code=12)
    assert len(cli("device","list")["devices"])==1
    if os.name != "nt":
        import pty
        for answer, expected in [(b"\n",12),(b"yes\n",0)]:
            master, slave = pty.openpty()
            try:
                p = subprocess.Popen(["bash","bin/bmcmgr",*map(str,save)],env=env,cwd=root,
                                     stdin=slave,stderr=slave,stdout=subprocess.PIPE)
                os.write(master,answer)
                p.communicate(timeout=30)
                assert p.returncode==expected
                assert b"demo01" in os.read(master,4096)
            finally:
                os.close(master)
                os.close(slave)
            if expected:
                assert cli("device","info","demo01")["ca_file"] is None
                assert len(cli("device","list")["devices"])==1
        assert cli("device","info","demo01")["simulator"]==0
        assert cli("device","ping","demo01")["Status"]=="ok"
        assert all(item["action"]=="unchanged" for item in cli(*save)["candidates"])
    print("Hardware, migration, cache and simulator save passed")
