"""每個模擬器獨立的記憶體狀態。僅修改測試資料。"""
from datetime import datetime, timezone
from threading import RLock
import time

BASE = "/redfish/v1/"
SYSTEM = BASE + "Systems/Node"
RESET = SYSTEM + "/Actions/ComputerSystem.Reset"
MANAGER = BASE + "Managers/Controller"
SERVICE = MANAGER + "/LogServices/EventLog"
CLEAR = SERVICE + "/Actions/LogService.ClearLog"
SENSORS = BASE + "Chassis/RackUnit/Sensors/"
MODES = ["On", "ForceOff", "GracefulShutdown", "GracefulRestart", "PowerCycle", "ForceRestart"]


class Operations:
    def __init__(self, docs, faults=()):
        self.lock = RLock()
        self.docs = docs
        self.faults = set(faults)
        self.seq = 0
        self.started = time.monotonic()
        docs[BASE]["Oem"] = {"Bmcmgr": {"Simulator": True}}
        docs[SYSTEM]["Actions"] = {"#ComputerSystem.Reset": {
            "target": RESET, "ResetType@Redfish.AllowableValues": MODES.copy()}}
        docs[MANAGER]["LogServices"] = {"@odata.id": MANAGER+"/LogServices"}
        docs[MANAGER+"/LogServices"] = {"Members": [{"@odata.id": SERVICE}]}
        docs[SERVICE] = {"Id": "EventLog", "Entries": {"@odata.id": SERVICE+"/Entries"},
                         "Actions": {"#LogService.ClearLog": {"target": CLEAR}}}
        docs[SERVICE+"/Entries"] = {"Members": []}
        self.event("OK", "Simulator started")
        for fault in sorted(self.faults):
            self.event("Critical", {"cpu":"CPU temperature high", "fan":"Fan failed",
                                    "psu":"Power supply failed"}[fault])
        self.update()

    def event(self, severity, message):
        self.seq += 1
        entries = self.docs[SERVICE+"/Entries"]["Members"]
        entries.insert(0, {"Id": str(self.seq), "Severity": severity, "Message": message,
                           "Created": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        del entries[256:]

    def update(self):
        system = self.docs[SYSTEM]
        on = system["PowerState"] == "On"
        tick = int(time.monotonic()-self.started) % 5
        for key, fault, value, failed in (("CPU1","cpu",45+tick,98), ("Fan1","fan",8200+20*tick,0),
                                           ("PSU1","psu",350+tick,0)):
            item = self.docs[SENSORS+key]
            bad = fault in self.faults
            item["Reading"] = (failed if bad else value) if on else 0
            item["Status"] = {"Health":"Critical" if bad else "OK","State":"Enabled" if on else "StandbyOffline"}
        if not on:
            self.docs[SENSORS+"Fan2"]["Reading"] = 0
        else:
            self.docs[SENSORS+"Fan2"]["Reading"] = 8100
        system["Status"] = {"Health":"Critical" if self.faults else "OK","State":"Enabled"}

    def post(self, path, body):
        if path == RESET:
            mode = body.get("ResetType")
            if mode not in self.docs[SYSTEM]["Actions"]["#ComputerSystem.Reset"]["ResetType@Redfish.AllowableValues"]:
                return 400
            self.docs[SYSTEM]["PowerState"] = "Off" if mode in ("ForceOff","GracefulShutdown") else "On"
            self.event("OK", "Power action " + mode)
            self.update()
        elif path == CLEAR:
            self.docs[SERVICE+"/Entries"]["Members"].clear()
        else:
            return 404
        return 204
