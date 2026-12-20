"""建立本機測試 ZIP。明確列入可發行檔案，排除使用者資料。"""
import hashlib
import os
from pathlib import Path
import re
import sys
import tempfile
import zipfile

root = Path(__file__).resolve().parents[1]
git = Path(os.environ["ProgramFiles"]) / "Git"
py = Path(sys.base_prefix)
out = root / "dist"
out.mkdir(exist_ok=True)
archive = out / ("bmcmgr-windows-x64-" + (root/"VERSION").read_text().strip() + ".zip")
runtime = "runtime/python/"
if sys.version_info[:2] != (3, 12) or sys.maxsize < 2**32:
    raise SystemExit("Build with Windows x64 Python 3.12")


def dlls(z, folder, names, target=runtime):
    seen = set()
    while names:
        name = names.pop().lower()
        path = folder / name
        if name in seen:
            continue
        seen.add(name)
        z.write(path, target + name)
        for dll in re.findall(rb"[\w.+-]+\.dll\x00", path.read_bytes(), re.I):
            dep = dll[:-1].decode().lower()
            if (folder / dep).is_file():
                names.append(dep)


def build(z):
    for file in ["README.md","VERSION","CHANGELOG.md","bmcmgr.cmd","bin/bmcmgr",
                 "helpers/firmware.py","simulator/firmware/bmc.bin","simulator/firmware/bios.bin",
                 "helpers/devices.py","helpers/dpapi.ps1","helpers/bmcmgr-vault.exe",
                 "helpers/windows/jq.exe","simulator/redfish.py","simulator/hardware.py",
                 "simulator/operations.py","simulator/accounts.py","simulator/media.py","simulator/tasks.py"]:
        z.write(root/file,file)
    for glob in ("lib/*/*.sh","lib/*/*.jq","database/migrations/*.sql","docs/*.md"):
        for path in (root).glob(glob):
            z.write(path,path.relative_to(root))
    z.writestr("runtime/tmp/.keep", "")
    dlls(z, git/"usr/bin", ["bash.exe","dirname.exe","head.exe","sleep.exe","cat.exe","cygpath.exe"], "runtime/usr/bin/")
    toolkit = next(p for p in (git/"ucrt64",git/"mingw64") if (p/"bin/openssl.exe").exists())
    dlls(z,toolkit/"bin",["openssl.exe"])
    z.write(git/"LICENSE.txt","licenses/git-for-windows.txt")
    z.write(py/"LICENSE.txt","licenses/python.txt")
    for parent in (git/"usr",toolkit):
        for item in (parent/"share/licenses").glob("*/*"):
            if item.is_file():
                z.write(item,"licenses/"+item.relative_to(git).as_posix())
    for name in ["python.exe","python312.dll","python3.dll","vcruntime140.dll","vcruntime140_1.dll"]:
        z.write(py/name,runtime+name)
    for item in (py/"DLLs").iterdir():
        if item.suffix.lower() in (".pyd",".dll") and not item.name.startswith(("_test","_tk","tk","tcl")):
            z.write(item,runtime+item.name)
    z.writestr(runtime+"python312._pth","Lib\n.\n")
    for item in (py/"Lib").rglob("*.py"):
        rel = item.relative_to(py)
        if not set(rel.parts).intersection({"site-packages","test","tests","idlelib","tkinter","ensurepip"}):
            z.write(item,runtime+rel.as_posix())
    z.writestr("LOCAL-TEST.txt","Local development build only. Not reviewed for redistribution.\n"
               "Use bmcmgr.cmd --version. Requires Windows system curl and PowerShell.\n"
               "Simulator: runtime\\python\\python.exe simulator\\redfish.py --count 2 --port 8443\n")


with tempfile.TemporaryDirectory(dir=out) as work:
    tmp = Path(work)/"dev.zip"
    with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED) as z:
        build(z)
    with zipfile.ZipFile(tmp) as z:
        if z.testzip():
            raise RuntimeError("archive verification failed")
    tmp.replace(archive)
archive.with_suffix(".sha256").write_text(hashlib.sha256(archive.read_bytes()).hexdigest()+"  "+archive.name+"\n")
print(archive)
