"""在獨立的 D-Bus 與暫存使用者目錄內驗證 Secret Service。"""
import os
import pathlib
import secrets
import subprocess
import sys
import tempfile
import time


def check():
    import secretstorage
    from secretstorage.collection import get_collection_by_alias

    subprocess.run(["gnome-keyring-daemon", "--unlock", "--components=secrets"],
                   input=secrets.token_hex().encode(), check=True, stdout=subprocess.DEVNULL)
    bus = secretstorage.dbus_init()
    for attempt in range(50):
        try:
            store = get_collection_by_alias(bus, "default")
            break
        except secretstorage.exceptions.SecretStorageException:
            if attempt == 49:
                raise
            time.sleep(0.1)
    helper = pathlib.Path(__file__).resolve().parents[1] / "helpers" / "secret_service.py"

    def run(op, code=0, expected=b""):
        marker = secrets.token_hex().encode()
        data = b"user\n" + marker + b"\n" if op in ("add", "edit") else b""
        result = subprocess.run([sys.executable, helper, op, "demo"], input=data,
                                capture_output=True, timeout=10)
        if result.returncode != code or result.stdout != expected or result.stderr:
            raise RuntimeError((op, result.returncode, len(result.stdout), len(result.stderr)))
        if data and not code:
            items = list(store.search_items({"application": "bmcmgr"}))
            assert len(items) == 1 and marker in items[0].get_secret()

    run("status")
    run("add")
    run("add", 9)
    run("list", expected=b"demo\n")
    run("edit")
    run("test")
    run("delete")
    run("test", 9)
    store.lock()
    run("status", 9)
    run("add", 9)
    bus.close()
    print("Secret Service checks passed")


if __name__ == "__main__":
    # 僅透過新建的工作階段執行測試。
    with tempfile.TemporaryDirectory() as home:
        env = {k: os.environ[k] for k in ("PATH", "PYTHONPATH", "LD_LIBRARY_PATH") if k in os.environ}
        env.update(HOME=home, XDG_RUNTIME_DIR=home)
        subprocess.run(["dbus-run-session", "--", sys.executable, "-c",
                        "from secret_service import check; check()"],
                       cwd=pathlib.Path(__file__).resolve().parent,
                       env=dict(env, PYTHONDONTWRITEBYTECODE="1"), check=True, timeout=30)
