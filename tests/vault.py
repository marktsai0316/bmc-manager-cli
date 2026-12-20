"""Linux 互動測試；WSL 可另加 --windows 進行雙向移轉。"""
import os
from pathlib import Path
import pty
import secrets
import select
import shutil
import subprocess
import sys
import tempfile
import termios

root = Path(__file__).resolve().parents[1]
master = secrets.token_hex(20).encode()
secret = secrets.token_hex(20).encode()


def cli(directory, argv, replies, expected):
    fd, slave = pty.openpty()
    env = dict(os.environ, BMCMGR_VAULT_DIR=str(directory))
    proc = subprocess.Popen(["bash", "bin/bmcmgr", *argv.split()], cwd=root,
                            stdin=slave, stdout=slave, stderr=slave, env=env)
    transcript = bytearray()
    try:
        for prompt, value in replies:
            while prompt not in transcript:
                if not select.select([fd], [], [], 15)[0]:
                    raise RuntimeError(argv)
                transcript.extend(os.read(fd, 4096))
            if value in (master, secret):
                for _ in range(100):
                    if not termios.tcgetattr(slave)[3] & termios.ECHO:
                        break
                    select.select([], [], [], .01)
                else:
                    raise RuntimeError("echo")
            os.write(fd, value + b"\n")
        if proc.wait(timeout=30) != 0:
            raise RuntimeError(argv)
        while select.select([fd], [], [], 0)[0]:
            transcript.extend(os.read(fd, 4096))
        if master in transcript or secret in transcript or expected not in transcript:
            raise RuntimeError(argv)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        os.close(fd)
        os.close(slave)


def windows_roundtrip(source):
    with tempfile.TemporaryDirectory(dir=root / "helpers") as tmp:
        win = Path(tmp) / "private"
        env = dict(os.environ, BMCMGR_VAULT_DIR=str(win), WSLENV="BMCMGR_VAULT_DIR/p")

        def run(op, data):
            result = subprocess.run([root / "helpers/bmcmgr-vault.exe", op, "demo", "0"],
                                    input=data, env=env, capture_output=True, timeout=30)
            if result.returncode or result.stderr or master in result.stdout:
                raise RuntimeError(op)

        run("init", master + b"\n" + master + b"\n")
        backup = win / "backup-demo.age"
        shutil.copyfile(source / "backup-demo.age", backup)
        run("restore", master + b"\n" + master + b"\n")
        run("test", master + b"\n")
        run("edit", master + b"\nuser\n" + secret + b"\n")
        backup.unlink()
        run("backup", master + b"\n")
        shutil.copyfile(backup, source / "backup-demo.age")


with tempfile.TemporaryDirectory() as tmp:
    store = Path(tmp) / "vault"
    default = (b"typing default:", b"default")
    demo = (b"typing demo:", b"demo")
    password = (b"Master password:", master)
    cli(store, "vault init", [default, password, (b"Repeat master password:", master)], b"ok")
    cli(store, "--portable credential add demo",
        [demo, password, (b"Username:", b"user"), (b"Password:", secret)], b"ok")
    cli(store, "vault backup demo", [demo, password], b"backed-up")
    if "--windows" in sys.argv:
        windows_roundtrip(store)
    cli(store, "--portable credential delete demo", [demo, password], b"ok")
    cli(store, "vault restore demo", [demo, password, (b"Backup master password:", master)], b"restored")
    cli(store, "--portable credential list -o json", [password], b'"id_1":"demo"')
    print("Vault CLI checks passed")
