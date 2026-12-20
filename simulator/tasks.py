"""TaskService 模擬資料，僅在現有模擬器的鎖內讀取和變更。"""
import time

SERVICE = "/redfish/v1/TaskService"
TASKS = SERVICE + "/Tasks"


UPDATE = "/redfish/v1/UpdateService"
SIMULATE = UPDATE + "/Actions/Oem/Bmcmgr.SimulateUpdate"
INVENTORY = UPDATE + "/FirmwareInventory/"
# 模擬器獨立核對固定的示範版本與指紋，不處理上傳內容。
IMAGES = {
    "BMC": ("2.10", "2.11", "abccc5104a75d51f4d3e16858edf2ab05a1c36479aaf72857d5b961ccc6e218c"),
    "BIOS": ("1.20", "1.21", "870b1645749082dececf624241a1ae37997ed2ab02587b2d62c0547242e1b180"),
}


class Tasks:
    def __init__(self, docs, scenario="success"):
        self.scenario = scenario
        self.update_duration = 120 if scenario == "timeout" else 12
        self.active = None
        caps = docs[UPDATE]["Oem"]["Bmcmgr"]
        caps.update(PreflightOnly=False, SimulateUpdate=SIMULATE, ActiveTask=None)
        self.started = None
        self.duration = 12
        self.docs = docs
        docs["/redfish/v1/"]["TaskService"] = {"@odata.id": SERVICE}
        docs[SERVICE] = {"ServiceEnabled": True, "Tasks": {"@odata.id": TASKS}}
        docs[TASKS] = {"Members": []}
        self.versions = {}
        for key, name, state, progress in [
                ("1", "Demo inventory refresh", "New", 0),
                ("2", "Demo long-running job", "Running", 40),
                ("3", "Demo completed job", "Completed", 100),
                ("4", "Demo failed job", "Exception", 65),
                ("5", "Demo cancelled job", "Cancelled", 20),
                ("6", "Demo non-cancellable job", "Running", 50),
                ("7", "Demo unknown outcome", "Unknown", None)]:
            uri = TASKS + "/" + key
            docs[TASKS]["Members"].append({"@odata.id": uri})
            self.versions[uri] = 1
            docs[uri] = {"@odata.id": uri, "Id": key, "Name": name, "TaskState": state,
                         "PercentComplete": progress, "Messages": [],
                         "Oem":{"Bmcmgr":{"Cancellable":key in ("1", "2")}}}
        docs[TASKS + "/4"]["Messages"] = [{"Message": "Simulated validation failure"}]

    def submit(self, body):
        self.advance()
        if self.active:
            return 409, None
        target = body.get("Target")
        if not isinstance(target, str) or target not in IMAGES or len(self.versions) >= 256:
            return 400, None
        current, new, digest = IMAGES[target]
        if body != {"Target":target, "CurrentVersion":current, "NewVersion":new, "SHA256":digest}:
            return 400, None
        service = self.docs[UPDATE]
        caps = service["Oem"]["Bmcmgr"]
        item = self.docs[INVENTORY + target]
        system = self.docs["/redfish/v1/Systems/Node"]
        if (not service["ServiceEnabled"] or not self.docs[SERVICE]["ServiceEnabled"]
                or caps["SimulateUpdate"] != SIMULATE or target not in caps["Targets"]
                or not item["Updateable"] or item["Version"] != current
                or system["Manufacturer"] != "Demo Server" or system["Model"] != "RS-2000"
                or item["Manufacturer"] != system["Manufacturer"]
                or any(d["Status"]["Health"] != "OK" or d["Status"]["State"] != "Enabled"
                       for d in (service, item))):
            return 409, None
        key = str(len(self.versions) + 1)
        uri = TASKS + "/" + key
        self.docs[TASKS]["Members"].append({"@odata.id":uri})
        self.versions[uri] = 1
        self.docs[uri] = {"@odata.id":uri, "Id":key, "Name":target + " simulated firmware update",
                          "TaskState":"Running", "PercentComplete":0, "Messages":[],
                          "Oem":{"Bmcmgr":{"Cancellable":False}}}
        caps["ActiveTask"] = key
        self.active = (uri, target, time.monotonic())
        return 202, uri

    def advance(self):
        # 依經過時間推進，CLI 中斷後下次查詢依然會看到完成結果。
        if not self.active:
            return
        uri, target, start = self.active
        row = self.docs[uri]
        percent = min(100, int(100 * (time.monotonic() - start) / self.update_duration))
        row["PercentComplete"] = percent
        if self.scenario == "failure" and percent >= 60:
            row.update(TaskState="Exception", PercentComplete=60,
                       Messages=[{"Message":"Simulated update failed. Version unchanged."}])
        elif percent == 100:
            version = IMAGES[target][1]
            self.docs[INVENTORY + target]["Version"] = version
            if target == "BMC":
                self.docs["/redfish/v1/Managers/Controller"]["FirmwareVersion"] = version
            else:
                self.docs["/redfish/v1/Systems/Node"]["BiosVersion"] = version
            row["TaskState"] = "Completed"
        else:
            return
        self.versions[uri] += 1
        self.active = None
        self.docs[UPDATE]["Oem"]["Bmcmgr"]["ActiveTask"] = None

    def refresh(self, path):
        row = self.docs[path]
        if row["Id"] != "1" or row["TaskState"] not in ("New", "Running"):
            return
        now = time.monotonic()
        if self.started is None:
            self.started = now
            return
        percent = min(100, int(100 * (now - self.started) / self.duration))
        row["PercentComplete"] = percent
        row["TaskState"] = "Running" if percent < 100 else "Completed"
        if percent == 100:
            row["Oem"]["Bmcmgr"]["Cancellable"] = False
            self.versions[path] += 1

    def headers(self, path):
        allowed = self.docs[path]["Oem"]["Bmcmgr"]["Cancellable"]
        return {"ETag": f'"task-{self.versions[path]}"', "Allow": "GET, DELETE" if allowed else "GET"}

    def cancel(self, path, match):
        self.refresh(path)
        headers = self.headers(path)
        if headers["ETag"] != match:
            return 412
        if "DELETE" not in headers["Allow"]:
            return 405
        row = self.docs[path]
        row["TaskState"] = "Cancelled"
        row["Oem"]["Bmcmgr"]["Cancellable"] = False
        self.versions[path] += 1
        return 204
