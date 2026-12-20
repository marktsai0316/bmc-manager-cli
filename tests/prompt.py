"""以虛擬終端檢查隱藏輸入及取消。測試後端只接收匿名管線。"""
import os
import pathlib
import pty
import secrets
import select
import subprocess
import termios


def exercise(cancel):
    master, slave = pty.openpty()
    marker = secrets.token_hex(24).encode()
    proc = subprocess.Popen(["bash", "-c", """
        set -o pipefail
        source lib/security/credential.sh
        bmcmgr_credential_backend() {
            IFS= read -r name && IFS= read -r value &&
            [[ $name == user && ${#value} == 48 ]]
        }
        op=add id=demo provider=mock
        bmcmgr_credential_write
    """], stdin=slave, stdout=slave, stderr=slave,
        cwd=pathlib.Path(__file__).resolve().parents[1])
    transcript = bytearray()

    def receive(prompt):
        while prompt not in transcript:
            if not select.select([master], [], [], 5)[0]:
                raise RuntimeError("Missing prompt")
            transcript.extend(os.read(master, 4096))

    try:
        receive(b"typing the ID:")
        os.write(master, b"wrong\n" if cancel else b"demo\n")
        if not cancel:
            receive(b"Username:")
            os.write(master, b"user\n")
            receive(b"Password:")
            for _ in range(100):
                if not termios.tcgetattr(slave)[3] & termios.ECHO:
                    break
                select.select([], [], [], .01)
            else:
                raise RuntimeError("Echo enabled")
            os.write(master, marker + b"\n")
        assert proc.wait(timeout=5) == (12 if cancel else 0)
        while select.select([master], [], [], 0)[0]:
            transcript.extend(os.read(master, 4096))
        assert marker not in transcript
        assert termios.tcgetattr(slave)[3] & termios.ECHO
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        os.close(master)
        os.close(slave)


exercise(False)
exercise(True)
print("TTY checks passed")
