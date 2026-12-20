"""本機設備目錄。只接受資產欄位，不處理帳密。"""
import argparse
import csv
import getpass
import datetime
import hashlib
import io
import ipaddress
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("alias", "host", "port", "protocol", "credential_id")
MIGRATION = ROOT / "database/migrations/001.sql"


def require(ok):
    if not ok:
        raise ValueError()


def name(value):
    require(isinstance(value, str) and re.fullmatch("[a-z0-9][a-z0-9_-]{0,63}", value.lower(), re.ASCII))
    return value.lower()


def normalize(item):
    require(isinstance(item, dict) and set(item) <= set(FIELDS))
    alias = name(item["alias"])
    host = item["host"]
    require(isinstance(host, str) and 0 < len(host) <= 253)
    try:
        host = str(ipaddress.ip_address(host))
        require("%" not in host)
    except ValueError:
        require(not re.fullmatch("[0-9.]+", host))
        require(all(re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", x) for x in host.split(".")))
        host = host.lower()
    port = item.get("port", 443)
    require(type(port) is int and 1 <= port <= 65535)
    require(item.get("protocol", "redfish") == "redfish")
    ref = item.get("credential_id")
    if ref is not None:
        require(name(ref) == ref)
    return dict(zip(FIELDS, (alias, host, port, "redfish", ref)))


def unique(pairs):
    require(len(pairs) == len(dict(pairs)))
    return dict(pairs)


def read_items(path):
    require(path.is_file())
    with path.open("rb") as stream:
        raw = stream.read(4194305)
    require(len(raw) <= 4194304)
    text = raw.decode("utf-8-sig")
    if path.suffix.lower() == ".csv":
        reader = csv.DictReader(io.StringIO(text))
        require(reader.fieldnames == list(FIELDS))
        rows = list(reader)
        for row in rows:
            require(row["port"].isascii() and row["port"].isdigit())
            row["port"] = int(row["port"])
            row["credential_id"] = row["credential_id"] or None
    else:
        data = json.loads(text, object_pairs_hook=unique)
        require(set(data) == {"schema_version", "devices"} and type(data["schema_version"]) is int and data["schema_version"] == 1)
        rows = data["devices"]
    require(isinstance(rows, list) and len(rows) <= 10000)
    return [normalize(row) for row in rows]


def directory(portable):
    if portable:
        return ROOT / "data"
    if os.name == "nt":
        return Path(os.environ["LOCALAPPDATA"]) / "bmcmgr/data"
    return Path(os.getenv("XDG_DATA_HOME") or Path.home()/".local/share") / "bmcmgr"


def connect(folder, preview):
    require(folder.is_absolute() and not folder.is_symlink() and not getattr(folder, "is_junction", lambda: False)())
    file = folder / "devices.sqlite3"
    require(not file.is_symlink())
    if folder.exists() and os.name != "nt":
        require(folder.stat().st_uid == os.getuid() and not folder.stat().st_mode & 0o077)
    if file.exists():
        require(file.is_file())
        if os.name != "nt":
            require(file.stat().st_uid == os.getuid() and not file.stat().st_mode & 0o077)
    if preview:
        db = sqlite3.connect(":memory:")
        if file.exists():
            src = sqlite3.connect(file.as_uri()+"?mode=ro", uri=True)
            try:
                deadline = time.monotonic() + 5
                def progress(status, remaining, total):
                    if time.monotonic() > deadline:
                        raise TimeoutError()
                src.backup(db, pages=128, progress=progress)
            finally:
                src.close()
    else:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        db = sqlite3.connect(file, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("BEGIN IMMEDIATE")
    sql = MIGRATION.read_text(encoding="utf8")
    checksum = hashlib.sha256(sql.encode()).hexdigest()
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version == 0:
        require(not db.execute("SELECT 1 FROM sqlite_master").fetchone())
        for stmt in sql.split(";"):
            if stmt.strip():
                db.execute(stmt)
        db.execute("INSERT INTO schema_version VALUES(1,?,?)", (now(), checksum))
        db.execute("PRAGMA user_version=1")
    else:
        require(version in (1, 2) and db.execute("SELECT migration_checksum FROM schema_version WHERE version=1").fetchone()[0] == checksum)
    sql = MIGRATION.with_name("002.sql").read_text(encoding="utf8")
    checksum = hashlib.sha256(sql.encode()).hexdigest()
    if version < 2:
        if version == 1 and not preview:
            backup = folder / ("devices-v1-" + uuid.uuid4().hex + ".sqlite3")
            source = sqlite3.connect(file.as_uri()+"?mode=ro", uri=True)
            dest = sqlite3.connect(backup)
            try:
                source.backup(dest)
                require(dest.execute("PRAGMA integrity_check").fetchone()[0] == "ok")
            finally:
                dest.close()
                source.close()
        for stmt in sql.split(";"):
            if stmt.strip():
                db.execute(stmt)
        db.execute("INSERT INTO schema_version VALUES(2,?,?)", (now(), checksum))
        db.execute("PRAGMA user_version=2")
    else:
        require(db.execute("SELECT migration_checksum FROM schema_version WHERE version=2").fetchone()[0] == checksum)
    require(db.execute("PRAGMA quick_check").fetchone()[0] == "ok")
    return db


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def ca_path(path):
    value = Path(path).resolve(strict=True)
    require(value.is_file() and not any(ord(c)<32 for c in str(value)))
    return str(value)


def save_simulators(db):
    request = json.load(sys.stdin)
    nodes = request["nodes"]
    require(isinstance(nodes,list) and 0 < len(nodes) <= 32)
    result = []
    pending = []
    for node in nodes:
        port = node["port"]
        require(node["host"] == "127.0.0.1" and type(port) is int and 1 <= port <= 65535)
        ca = ca_path(node["ca"])
        current = db.execute("SELECT * FROM devices WHERE host='127.0.0.1' AND port=?", (port,)).fetchone()
        if current:
            alias = current["alias"]
            action = "unchanged"
            if ca != current["ca_file"]:
                if not current["simulator"]:
                    pending.append(dict(alias=alias, port=port, device_id=current["device_id"],
                                        previous=current["ca_file"], ca=ca))
                action = "updated"
                db.execute("DELETE FROM inventory WHERE device_id=?", (current["device_id"],))
                db.execute("UPDATE devices SET ca_file=?, updated_at=? WHERE alias=?", (ca,now(),alias))
        else:
            action = "added"
            index = 1
            while db.execute("SELECT 1 FROM devices WHERE alias=?", (f"bmc{index:02d}",)).fetchone():
                index += 1
            alias = f"bmc{index:02d}"
            db.execute("INSERT INTO devices(device_id,alias,host,port,protocol,created_at,updated_at,ca_file,simulator) VALUES(?,?,'127.0.0.1',?,'redfish',?,?,?,1)",
                       (str(uuid.uuid4()), alias, port, now(),now(),ca))
        result.append(dict(alias=alias, host=node["host"],port=port,status="online",action=action))
    # 確認前回滾整批並釋放鎖。重試時比對設備識別、端點及新舊 CA。
    if request.get("approved", []) != pending:
        db.rollback()
        if "approved" in request:
            print("Device or CA changed during confirmation. Run discovery again.", file=sys.stderr)
            sys.exit(12)
        print(json.dumps(dict(nodes=nodes, approved=pending)))
        sys.exit(12)
    db.execute("INSERT INTO audit_logs VALUES(?,?,?,?,?,?,?)",
               (str(uuid.uuid4()),getpass.getuser(),"discover-save",now(),"ok",0,str(uuid.uuid4())))
    return {"candidates":result}


def inventory(db, op, device_id):
    if op == "store":
        content = sys.stdin.read(4194305)
        require(len(content)<=4194304 and isinstance(json.loads(content),dict))
        db.execute("INSERT OR REPLACE INTO inventory VALUES(?,?,?)",(device_id,now(),content))
    row = db.execute("SELECT * FROM inventory WHERE device_id=?", (device_id,)).fetchone()
    if not row:
        return {}
    age = time.time()-datetime.datetime.fromisoformat(row["observed_at"]).timestamp()
    return dict(json.loads(row["value_json"]), observed_at=row["observed_at"],
                stale=not 0 <= age < 300, source="cache" if op=="cache" else "live")


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("operation")
    parser.add_argument("subject", nargs="?")
    parser.add_argument("--ca-file")
    for opt in ("host", "port", "credential", "alias"):
        parser.add_argument("--"+opt)
    for flag in ("portable", "dry-run", "clear-credential", "yes"):
        parser.add_argument("--"+flag, action="store_true")
    args = parser.parse_args()
    op = args.operation
    if op in ("save-sim", "cache", "store"):
        db = connect(directory(args.portable),False)
        try:
            result = save_simulators(db) if op=="save-sim" else inventory(db,op,args.subject)
            db.commit()
            print(json.dumps(result))
        finally:
            db.close()
        return
    require(op in ("add", "edit", "remove", "list", "info", "resolve", "import", "export", "guard", "guard-all"))
    require(bool(args.subject) == (op not in ("list", "guard-all")) or op == "export")
    changes = {}
    if args.host is not None:
        changes["host"] = args.host
    if args.port is not None:
        require(re.fullmatch("[0-9]{1,5}", args.port))
        changes["port"] = int(args.port)
    if args.alias is not None:
        require(op == "edit")
        changes["alias"] = name(args.alias)
    if args.credential is not None or args.clear_credential:
        require(not (args.credential and args.clear_credential))
        changes["credential_id"] = args.credential
    require(not changes or op in ("add", "edit"))
    write = op in ("add", "edit", "remove", "import")
    require(write or not (args.dry_run or args.yes))
    if op == "add":
        batch = [normalize(dict(changes, alias=args.subject))]
    elif op == "import":
        batch = read_items(Path(args.subject))
    else:
        batch = []
    if op in ("edit", "remove", "info", "resolve", "guard"):
        alias = name(args.subject)
    if op == "edit":
        require(changes or args.ca_file)
    folder = directory(args.portable)
    if op in ("guard", "guard-all") and not (folder/"devices.sqlite3").exists():
        return
    if write:
        print(f"{op} {len(batch) if batch else 1} device(s)", file=sys.stderr)
        if not args.dry_run and not args.yes:
            if not sys.stdin.isatty() or not sys.stderr.isatty():
                sys.exit(2)
            print("Confirm by typing "+op+": ", end="", file=sys.stderr, flush=True)
            if input() != op:
                sys.exit(12)
    db = connect(folder, args.dry_run)
    try:
        if op == "guard-all":
            if db.execute("SELECT 1 FROM devices WHERE credential_id IS NOT NULL").fetchone():
                sys.exit(9)
            return
        if op == "guard":
            if db.execute("SELECT 1 FROM devices WHERE credential_id=?", (alias,)).fetchone():
                sys.exit(9)
            return
        if op in ("edit", "info", "resolve", "remove"):
            current = db.execute("SELECT * FROM devices WHERE alias=?", (alias,)).fetchone()
            require(current is not None)
            if op == "edit":
                batch = [normalize({**{k: current[k] for k in FIELDS}, **changes})]
            if op == "remove":
                db.execute("DELETE FROM devices WHERE alias=?", (alias,))
        for item in batch:
            ref = item["credential_id"]
            if ref:
                if op == "import" and not db.execute("SELECT 1 FROM credentials WHERE credential_id=?", (ref,)).fetchone():
                    sys.exit(9)
                provider = "vault" if args.portable else ("dpapi" if os.name=="nt" else "secret-service")
                db.execute("INSERT OR IGNORE INTO credentials VALUES(?,?,?,?,?)", (ref,provider,ref,ref,now()))
            if op == "edit":
                db.execute("UPDATE devices SET alias=?, host=?, port=?, protocol=?, credential_id=?, updated_at=? WHERE alias=?",
                           (*item.values(), now(), alias))
            else:
                db.execute("INSERT INTO devices(device_id,alias,host,port,protocol,credential_id,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",
                           (str(uuid.uuid4()), *item.values(), now(), now()))
            if op == "edit" and (args.ca_file or args.host or args.port):
                db.execute("DELETE FROM inventory WHERE device_id=?", (current["device_id"],))
                db.execute("UPDATE devices SET ca_file=NULL,simulator=0 WHERE device_id=?", (current["device_id"],))
            if args.ca_file:
                db.execute("UPDATE devices SET ca_file=? WHERE alias=?", (ca_path(args.ca_file),item["alias"]))
        if write:
            ident = str(uuid.uuid4())
            db.execute("INSERT INTO audit_logs VALUES(?,?,?,?,?,?,?)", (ident,getpass.getuser(),op,now(),"ok",0,ident))
            db.execute("DELETE FROM credentials WHERE NOT EXISTS (SELECT 1 FROM devices WHERE devices.credential_id=credentials.credential_id)")
            result = {"status":"preview" if args.dry_run else "ok","count":len(batch) or int(op=="remove")}
        elif op in ("info","resolve"):
            result = dict(current)
            require(normalize({k: current[k] for k in FIELDS}) == {k: current[k] for k in FIELDS})
        else:
            devices = [normalize(dict(row)) for row in db.execute("SELECT alias,host,port,protocol,credential_id FROM devices ORDER BY alias")]
            result = {"schema_version":1,"devices":devices}
            if op=="export" and args.subject:
                path = Path(args.subject)
                with path.open("x",encoding="utf8",newline="") as stream:
                    if path.suffix.lower()==".csv":
                        writer = csv.DictWriter(stream,fieldnames=FIELDS)
                        writer.writeheader()
                        writer.writerows(devices)
                    else:
                        json.dump(result,stream,indent=2)
                result = {"status":"exported","count":len(devices)}
        db.commit()
        print(json.dumps(result,ensure_ascii=True))
    finally:
        db.close()


if __name__=="__main__":
    try:
        main()
    except (ValueError,TypeError,KeyError,AttributeError,EOFError,sqlite3.IntegrityError):
        sys.exit(2)
    except (OSError,sqlite3.Error,RecursionError):
        sys.exit(1)
