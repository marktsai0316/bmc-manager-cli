"""只接受專案隨附的模擬檔。檔案內容及路徑不傳給 Redfish。"""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

TRUSTED = {
    "BMC": "abccc5104a75d51f4d3e16858edf2ab05a1c36479aaf72857d5b961ccc6e218c",
    "BIOS": "870b1645749082dececf624241a1ae37997ed2ab02587b2d62c0547242e1b180",
}
LIMIT = 1048576


def reject(message, code=6):
    print("bmcmgr: firmware preflight rejected - " + message, file=sys.stderr)
    raise SystemExit(code)


def image(path, target):
    if os.name == "nt" and (str(path).startswith("\\\\") or ":" in str(path)[2:]):
        reject("local files only", 2)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= LIMIT:
        reject("expected regular file of 1-1048576 bytes", 2)
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        opened = os.fstat(stream.fileno())
        if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(info, opened):
            reject("file changed", 2)
        data = stream.read(LIMIT + 1)
    digest = hashlib.sha256(data).hexdigest()
    if digest != TRUSTED[target]:
        reject("untrusted SHA256 or wrong target", 2)
    candidate = json.loads(data)
    if candidate["Format"] != "bmcmgr-demo-v1" or candidate["Target"] != target:
        reject("unexpected image format or target", 2)
    return candidate, digest, len(data)


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,5}\.[0-9]{1,5}", value):
        reject("unknown version format")
    return tuple(map(int, value.split(".")))


def check(path, target, service, inventory, systems):
    candidate, digest, size = image(path, target)
    caps = service["Oem"]["Bmcmgr"]
    if (service["ServiceEnabled"] is not True or service["Status"]["State"] != "Enabled"
            or service["Status"]["Health"] != "OK" or (caps["PreflightOnly"] is not True and not (caps["PreflightOnly"] is False
                and caps.get("SimulateUpdate") == "/redfish/v1/UpdateService/Actions/Oem/Bmcmgr.SimulateUpdate"))
            or not isinstance(caps["Targets"], list) or target not in caps["Targets"]):
        reject("UpdateService does not allow this preview")
    if type(service["MaxImageSizeBytes"]) is not int or size > service["MaxImageSizeBytes"]:
        reject("image exceeds service size limit")
    if len(systems) != 1:
        reject("expected one system")
    system = systems[0]
    if any(candidate[k] != system[k] for k in ("Manufacturer", "Model")):
        reject("incompatible manufacturer or model")
    matches = [row for row in inventory if row["Id"] == target]
    if len(matches) != 1:
        reject("missing or ambiguous component")
    item = matches[0]
    if (item["Updateable"] is not True or item["Manufacturer"] != candidate["Manufacturer"]
            or item["Status"]["State"] != "Enabled" or item["Status"]["Health"] != "OK"):
        reject("component not eligible")
    if version(candidate["Version"]) <= version(item["Version"]):
        reject("same version or downgrade")
    return {"Status":"preview", "Target":target, "Manufacturer":system["Manufacturer"],
            "Model":system["Model"], "CurrentVersion":item["Version"], "NewVersion":candidate["Version"],
            "SizeBytes":size, "SHA256":digest, "Uploaded":False}


if __name__ == "__main__":
    try:
        target, filename = sys.argv[1:]
        resources = [json.loads(line) for line in sys.stdin.buffer]
        print(json.dumps(check(Path(filename), target, *resources), separators=(",", ":")))
    except OSError:
        reject("file unavailable", 2)
    except (ValueError, KeyError, TypeError, IndexError, RecursionError):
        reject("missing or invalid service metadata", 11)
