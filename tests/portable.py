"""用隔離 PATH 與暫存資料目錄驗證解壓後的 Windows 版本。"""
import os
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile

project = Path(__file__).resolve().parents[1]
archive = project/"dist"/("bmcmgr-windows-x64-"+(project/"VERSION").read_text().strip()+".zip")
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)/"local test"
    with zipfile.ZipFile(archive) as z:
        assert not any(n.startswith(("data/",".bmcmgr-vault/","configs/")) for n in z.namelist())
        z.extractall(work)
    env = dict(os.environ,PATH=str(Path(os.environ["SystemRoot"])/"System32"),
               LOCALAPPDATA=str(Path(tmp)/"profile"),ProgramFiles=str(Path(tmp)/"empty"),
               PYTHONUTF8="1")

    def check(*args):
        cmd = ["bmcmgr.cmd","-o","json",*args]
        result = subprocess.run(cmd,cwd=work,env=env,timeout=90,capture_output=True)
        if result.returncode:
            raise RuntimeError((args,result.returncode,result.stderr[:300]))
        return json.loads(result.stdout)["results"][0]["data"]

    print(check("--version"),flush=True)
    print(check("device","list"),flush=True)
    proc = subprocess.Popen([str(work/"runtime/python/python.exe"),"simulator/redfish.py"],
                            cwd=work,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    try:
        assert proc.stdout.readline().startswith("-H ")
        manifest = proc.stdout.readline().split('"')[1]
        saved = check("discover","--simulator",manifest,"--save")
        alias = saved["candidates"][0]["alias"]
        assert check("-d",alias,"power","status")["Systems"][0]["PowerState"]=="On"
        assert check("-d",alias,"network","info")["Interfaces"][0]["Id"]=="eth0"
        assert check("-d",alias,"network","set","vlan","42","--dry-run")["Status"]=="preview"
        assert check("-d",alias,"bios","get","BootMode")["Value"]=="UEFI"
        assert check("-d",alias,"bios","set","BootMode","Legacy","--dry-run")["Status"]=="preview"
        assert check("-d",alias,"bios","pending")["Pending"]=={}
        assert check("-d",alias,"boot","override","pxe","--dry-run")["Mode"]=="Once"
        assert check("-d",alias,"boot","status")["Mode"]=="Disabled"
        assert check("-d",alias,"storage","drive","Drive1")["Drives"][0]["CapacityBytes"]==4000000000000
        assert check("-d",alias,"storage","raid")["RAID"][0]["RAIDType"]=="RAID5"
        assert check("-d",alias,"user","list")["Accounts"][0]["UserName"]=="tester"
        assert check("-d",alias,"user","add","demo","Operator","--dry-run")["Status"]=="preview"
        assert check("-d",alias,"firmware","status")["PreflightOnly"] is False
        assert len(check("-d",alias,"firmware","inventory")["Firmware"])==6
        preview = check("-d",alias,"firmware","update","--target","bmc","--file",
                        "simulator/firmware/bmc.bin","--dry-run")
        blocked = subprocess.run([str(work/"bmcmgr.cmd"),"-d",alias,"firmware","update","--target","bmc",
                                  "--file", "simulator/firmware/bmc.bin","--wait"], cwd=work,env=env,
                                 stdin=subprocess.DEVNULL,capture_output=True,timeout=90)
        assert blocked.returncode == 9, (blocked.returncode,blocked.stderr)
        assert preview["NewVersion"]=="2.11" and preview["Uploaded"] is False
        assert check("-d",alias,"task","wait","3")["TaskState"]=="Completed"
        assert check("-d",alias,"task","cancel","2","--dry-run")["Status"]=="preview"
        assert check("-d",alias,"task","status","2")["TaskState"]=="Running"
        assert check("-d",alias,"media","insert","--url","https://media.example.test/os.iso","--dry-run")["Status"]=="preview"
        assert not check("-d",alias,"media","status")["Media"][0]["Inserted"]
        assert check("-d",alias,"health")["Overall"]=="OK"
        assert check("-d",alias,"log","list")["Events"]
        assert check("-d",alias,"power","off","--dry-run")["Status"]=="preview"
    finally:
        proc.communicate("q\n",timeout=10)
    assert proc.returncode==0
    print("Windows ZIP smoke passed")
