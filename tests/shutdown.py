"""獨立主控台測試，避免 Ctrl+C 傳給使用者的 PowerShell。"""
import os
from pathlib import Path
import re
import signal
import subprocess
import sys

root = Path(__file__).resolve().parents[1]


def exercise(count, key):
    proc = subprocess.Popen([sys.executable, "simulator/redfish.py", "--count", str(count)],
                            cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        if count > 1:
            proc.stdout.readline()
        paths = [Path(re.search(r'--ca-file "([^"]+)"', proc.stdout.readline())[1])
                 for _ in range(count)]
        if key == "q":
            proc.stdin.write("q\n")
            proc.stdin.flush()
        elif os.name == "nt":
            import ctypes
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            if not ctypes.windll.kernel32.GenerateConsoleCtrlEvent(0, 0):
                raise RuntimeError("Ctrl+C unavailable")
        else:
            proc.send_signal(signal.SIGINT)
        assert proc.wait(timeout=5) == 0
        assert all(not p.parent.exists() for p in paths)
        print(count, key, "passed", flush=True)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


if __name__ == "__main__":
    if os.name == "nt" and "--isolated" not in sys.argv:
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        result = subprocess.run([sys.executable, __file__, "--isolated"], startupinfo=startup,
                                creationflags=subprocess.CREATE_NEW_CONSOLE, capture_output=True,
                                text=True, timeout=90)
        print(result.stdout, result.stderr)
        sys.exit(result.returncode)
    exercise(1, "Ctrl+C")
    exercise(3, "Ctrl+C")
    exercise(1, "q")
