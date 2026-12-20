"""T02、T03 僅操作測試資料庫與兩個 loopback 服務。"""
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
from simulator.redfish import fixture


def cli(*args, code=0):
    launcher = ["bmcmgr.cmd"] if os.name == "nt" else ["bash", "bin/bmcmgr"]
    proc = subprocess.run(launcher + ["-o", "json", *map(str,args)], cwd=root, env=env,
                          stdin=subprocess.DEVNULL, capture_output=True, timeout=40)
    assert proc.returncode == code, (args, proc.returncode, proc.stderr[:160])
    return json.loads(proc.stdout)["results"][0]["data"]


with tempfile.TemporaryDirectory() as tmp, fixture() as (a, ca), fixture() as (b, cb):
    home = Path(tmp) / "test data"
    env = dict(os.environ, LOCALAPPDATA=str(home), XDG_DATA_HOME=str(home))
    db = home / "bmcmgr"
    if os.name == "nt":
        db = db / "data"
    db = db / "devices.sqlite3"
    manifest = Path(tmp)/"test.json"
    nodes = [dict(host="127.0.0.1", port=s.server_port, ca=str(cert)) for s,cert in [(a,ca),(b,cb),(a,ca)]]
    manifest.write_text(json.dumps(nodes))
    candidates = cli("discover","--simulator",manifest)["candidates"]
    assert len(candidates)==2 and all(x["status"]=="online" for x in candidates)
    nodes[0]["host"]="192.0.2.1"
    manifest.write_text(json.dumps(nodes))
    cli("discover","--simulator",manifest,code=2)
    add = ["device","add","Alpha","--host","127.0.0.1","--port",a.server_port]
    cli(*add,"--dry-run")
    assert not db.exists()
    cli(*add,"--yes")
    cli(*add,"--yes",code=2)
    cli("device","add","dup","-H","127.0.0.1","--port",a.server_port,"--yes",code=2)
    before = cli("device","info","alpha")
    cli("device","edit","alpha","--alias","main","--yes")
    assert before["device_id"]==cli("device","info","main")["device_id"]
    assert cli("-d","main","--ca-file",ca,"redfish","root")["RedfishVersion"]
    assert cli("device","ping","main","--ca-file",ca)["Status"]=="ok"
    manifest.write_text(json.dumps({"schema_version":1,"devices":[
        {"alias":"other","host":"127.0.0.1","port":b.server_port},
        {"alias":"main","host":"localhost"}]}))
    cli("device","import",manifest,"--yes",code=2)
    assert len(cli("device","list")["devices"])==1
    for ext in ("json","csv"):
        output = home / ("export."+ext)
        cli("device","export",output)
        cli("device","remove","main","--yes")
        cli("device","import",output,"--yes")
        assert len(cli("device","list")["devices"])==1
    with sqlite3.connect(db) as con:
        assert con.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        con.execute("INSERT INTO credentials VALUES('demo','test','demo','demo','now')")
        con.execute("UPDATE devices SET credential_id='demo'")
    cli("credential","delete","demo","--dry-run",code=9)
    assert subprocess.run([sys.executable,"-I","helpers/devices.py","guard","demo"],cwd=root,env=env).returncode==9
    cli("device","edit","main","--clear-credential","--yes")
    assert subprocess.run([sys.executable,"-I","helpers/devices.py","guard","demo"],cwd=root,env=env).returncode==0
    con.execute("BEGIN EXCLUSIVE")
    cli("device","remove","main","--yes",code=1)
    con.rollback()
    assert len(cli("device","list")["devices"])==1
    if os.name != "nt":
        db.chmod(0o644)
        cli("device","list",code=2)
        db.chmod(0o600)
    manifest.write_text('{"schema_version":1,"devices":[{"alias":"x","host":"localhost","password":"sentinel"}]}')
    cli("device","import",manifest,"--yes",code=2)
    assert b"sentinel" not in db.read_bytes()
    con.execute("PRAGMA user_version=99")
    con.close()
    cli("device","list",code=2)
    db.write_bytes(b"invalid database")
    cli("device","list",code=1)
    assert db.read_bytes()==b"invalid database"
    print("Device database and multi-simulator checks passed")
