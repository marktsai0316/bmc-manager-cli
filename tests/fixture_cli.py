"""以隔離的 HTTPS 模擬器驗證 CLI、稽核輸出與互動確認。"""
import json
import os
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]


def invoke(server, ca, args, code=0, answer=None, table=False):
    cmd = ["bmcmgr.cmd"] if os.name == "nt" else ["bash", "bin/bmcmgr"]
    cmd += ["-H", "127.0.0.1", "--port", str(server.server_port), "--ca-file", str(ca),
            "-o", "table" if table else "json", *args.split()]
    if answer is None:
        p = subprocess.run(cmd, cwd=root, stdin=subprocess.DEVNULL, capture_output=True, timeout=90)
        output, err = p.stdout, p.stderr
    else:
        import pty
        master, slave = pty.openpty()
        try:
            p = subprocess.Popen(cmd, cwd=root, stdin=slave, stderr=slave, stdout=subprocess.PIPE)
            os.write(master, answer.encode())
            output, _ = p.communicate(timeout=45)
            err = os.read(master, 4096)
        finally:
            os.close(master)
            os.close(slave)
    assert p.returncode == code, (args, p.returncode, err, output)
    if args.startswith(("media insert", "media eject")):
        assert b"media.example.test" not in output + err and b"secret" not in output + err
        if code != 2:
            assert b"command=media." in err and f"exit={code}".encode() in err, err
    if args.startswith(("boot override ", "network set ", "bios set ", "bios reset-default")) and code != 2:
        prefix = args.split()[0].encode()
        assert b"command=" + prefix + b"." in err and f"exit={code}".encode() in err, err
    if not code:
        return output if table else json.loads(output)["results"][0]["data"]
