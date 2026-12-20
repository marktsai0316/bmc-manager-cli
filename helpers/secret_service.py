"""僅使用已解鎖的預設 collection。標籤與屬性不包含帳密。"""
import json
import os
import re
import sys


def require(condition):
    if not condition:
        raise ValueError("unavailable")


def main(action, key):
    require(os.environ.get("DBUS_SESSION_BUS_ADDRESS"))
    import secretstorage
    from secretstorage.collection import get_collection_by_alias

    require(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", key))
    bus = secretstorage.dbus_init()
    try:
        store = get_collection_by_alias(bus, "default")
        require(not store.is_locked())
        if action == "status":
            return
        attrs = {"application": "bmcmgr", "schema": "1",
                 "xdg:schema": "org.bmcmgr.Credential"}
        if action == "list":
            ids = [item.get_attributes()["credential_id"]
                   for item in store.search_items(attrs)]
            for name in sorted(ids):
                require(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", name))
                print(name)
            return
        attrs["credential_id"] = key
        items = list(store.search_items(attrs))
        op = action.removeprefix("check-")
        require(op in ("add", "edit", "test", "delete"))
        require(len(items) == (0 if op == "add" else 1))
        if items:
            item = items[0]
            require(not item.is_locked() and item.get_attributes() == attrs)
        if action.startswith("check-"):
            return
        if op == "test":
            record = json.loads(item.get_secret())
            require(record["id"] == key and record["user"] and record["password"])
        elif op == "delete":
            item.delete()
        else:
            raw = sys.stdin.buffer.read(16385)
            require(len(raw) <= 16384 and raw.endswith(b"\n") and b"\r" not in raw)
            user, password = raw[:-1].decode("utf-8").split("\n")
            require(user and password)
            payload = json.dumps(dict(id=key, user=user, password=password)).encode()
            if op == "add":
                store.create_item("bmcmgr " + key, attrs, payload, replace=False)
            else:
                item.set_secret(payload)
    finally:
        bus.close()


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except Exception:
        sys.exit(9)
