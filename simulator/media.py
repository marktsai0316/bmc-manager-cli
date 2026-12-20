"""虛擬光碟機只記錄檔名，不連線或下載映像。"""
import re
import sys

MANAGER = "/redfish/v1/Managers/Controller"
COLLECTION = MANAGER + "/VirtualMedia"
DRIVE = COLLECTION + "/CD1"
INSERT = DRIVE + "/Actions/VirtualMedia.InsertMedia"
EJECT = DRIVE + "/Actions/VirtualMedia.EjectMedia"


def valid(url):
    if not isinstance(url, str) or len(url) > 2048:
        return False
    match = re.fullmatch(r"https://([A-Za-z0-9.-]{1,253})(?::([1-9][0-9]{0,4}))?"
                         r"(?:/[A-Za-z0-9_-][A-Za-z0-9._-]*)+\.iso", url, re.I | re.ASCII)
    return bool(match and int(match[2] or 443) <= 65535 and all(
        re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", label)
        for label in match[1].split(".")))


class Media:
    actions = (INSERT, EJECT)

    def __init__(self, ops, scenario):
        self.ops, self.scenario, self.version = ops, scenario, 0
        ops.docs[MANAGER]["VirtualMedia"] = {"@odata.id": COLLECTION}
        ops.docs[COLLECTION] = {"Members": [{"@odata.id": DRIVE}], "Members@odata.count": 1}
        self.drive = ops.docs[DRIVE] = {
            "@odata.id": DRIVE, "Id": "CD1", "MediaTypes": ["CD", "DVD"],
            "Inserted": False, "ImageName": None, "ConnectedVia": "NotConnected",
            "WriteProtected": True, "Status": {"Health": "OK"},
            "Actions": {"#VirtualMedia.InsertMedia": {"target": INSERT},
                        "#VirtualMedia.EjectMedia": {"target": EJECT}}}

    @property
    def etag(self):
        return f'"media-{self.version}"'

    def post(self, path, body, match):
        if self.scenario == "denied":
            return 403
        if match != self.etag:
            return 412
        insert = path == INSERT
        if insert:
            if (not isinstance(body, dict) or set(body) != {"Image", "Inserted", "WriteProtected"}
                    or body["Inserted"] is not True or body["WriteProtected"] is not True
                    or not valid(body["Image"])):
                return 400
        elif path != EJECT or body != {}:
            return 400
        if self.drive["Inserted"] == insert:
            return 409
        self.version += 1
        if self.scenario == "failure":
            self.drive["Status"]["Health"] = "Warning"
            self.ops.event("Warning", "Virtual media action failed")
            return 500
        self.drive.update(Inserted=insert, ImageName=body["Image"].split("/")[-1] if insert else None,
                          ConnectedVia="URI" if insert else "NotConnected", Status={"Health": "OK"})
        self.ops.event("OK", "Virtual media inserted" if insert else "Virtual media ejected")
        return 204


if __name__ == "__main__":
    sys.exit(0 if valid(sys.stdin.read(2049)) else 2)
