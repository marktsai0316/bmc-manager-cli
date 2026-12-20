"""每個模擬器獨立的記憶體狀態。僅修改測試資料。"""
from datetime import datetime, timezone
from threading import RLock
import time
import re

BASE = "/redfish/v1/"
SYSTEM = BASE + "Systems/Node"
BIOS = SYSTEM + "/Bios"
SETTINGS = BIOS + "/Settings"
REGISTRY = BASE + "Registries/DemoBios"
RESET = SYSTEM + "/Actions/ComputerSystem.Reset"
MANAGER = BASE + "Managers/Controller"
ETH = MANAGER + "/EthernetInterfaces"
NIC = ETH + "/eth0"
PROTO = MANAGER + "/NetworkProtocol"
SERVICE = MANAGER + "/LogServices/EventLog"
CLEAR = SERVICE + "/Actions/LogService.ClearLog"
SENSORS = BASE + "Chassis/RackUnit/Sensors/"
MODES = ["On", "ForceOff", "GracefulShutdown", "GracefulRestart", "PowerCycle", "ForceRestart"]


class Bios:
    # 每項第一個值是模擬器預設值，記憶體頻率只供查詢。
    choices = {
        "BootMode": ("UEFI", "Legacy"),
        "HyperThreading": ("Enabled", "Disabled"),
        "VirtualizationTechnology": ("Enabled", "Disabled"),
        "TurboMode": ("Enabled", "Disabled"),
        "SecureBoot": ("Disabled", "Enabled"),
        "PowerProfile": ("Balanced", "Performance", "PowerSaving"),
        "MemoryFrequency": ("4800",),
    }

    def __init__(self, docs):
        self.active = {name: values[0] for name, values in self.choices.items()}
        self.pending = {}
        docs[SYSTEM]["Bios"] = {"@odata.id": BIOS}
        docs[BIOS] = {"Id": "Bios", "Attributes": self.active, "AttributeRegistry": "DemoBios",
                      "@Redfish.Settings": {"SettingsObject": {"@odata.id": SETTINGS}}}
        docs[SETTINGS] = {"Attributes": self.pending}
        docs[BASE]["Registries"] = {"@odata.id": BASE + "Registries"}
        docs[BASE + "Registries"] = {"Members": [{"@odata.id": REGISTRY}]}
        docs[REGISTRY] = {"Id": "DemoBios", "Location": [{"Language": "en", "Uri": REGISTRY + "/en"}]}
        docs[REGISTRY + "/en"] = {"RegistryEntries": {"Attributes": [
            {"AttributeName": key, "Type": "Enumeration", "ReadOnly": len(values) == 1,
             "DefaultValue": values[0], "Value": [{"ValueName": v} for v in values]}
            for key, values in self.choices.items()]}}

    def stage(self, body):
        attrs = body.get("Attributes")
        if len(body) != 1 or not isinstance(attrs, dict) or not attrs:
            return False
        if any(len(self.choices.get(k, ())) < 2 or v not in self.choices[k] for k, v in attrs.items()):
            return False
        for key, value in attrs.items():
            if self.active[key] == value:
                self.pending.pop(key, None)
            else:
                self.pending[key] = value
        return True

    def apply(self):
        if not self.pending:
            return False
        self.active.update(self.pending)
        self.pending.clear()
        return True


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
        docs[MANAGER]["EthernetInterfaces"] = {"@odata.id": ETH}
        docs[MANAGER]["NetworkProtocol"] = {"@odata.id": PROTO}
        docs[ETH] = {"Members": [{"@odata.id": NIC}]}
        docs[NIC] = {"@odata.id": NIC, "Id": "eth0", "InterfaceEnabled": True,
                     "LinkStatus": "LinkUp", "SpeedMbps": 1000, "MACAddress": "02:00:00:00:00:01",
                     "HostName": "demo-bmc", "FQDN": "demo-bmc.example.test",
                     "IPv4Addresses": [{"Address": "192.0.2.10", "SubnetMask": "255.255.255.0"}],
                     "IPv6Addresses": [{"Address": "2001:db8::10", "PrefixLength": 64}],
                     "NameServers": ["192.0.2.53"], "StaticNameServers": [],
                     "DHCPv4": {"DHCPEnabled": True}, "DHCPv6": {"OperatingMode": "Disabled"},
                     "VLAN": {"VLANEnable": False, "VLANId": 1}}
        docs[PROTO] = {"NTP": {"ProtocolEnabled": True, "NTPServers": ["ntp.example.test"]}}
        self.versions = {NIC: 1, PROTO: 1}
        self.versions[SETTINGS] = 1
        self.bios = Bios(docs)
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

    def etag(self, path):
        prefix = "bios" if path == SETTINGS else "net"
        return f'"{prefix}-{self.versions[path]}"'

    def patch(self, path, body, match):
        if match != self.etag(path):
            return 412
        if path == SETTINGS:
            if not self.bios.stage(body):
                return 400
            self.versions[path] += 1
            self.event("OK", "BIOS settings staged")
            return 204
        if len(body) != 1:
            return 400
        key, value = next(iter(body.items()))
        doc = self.docs[path]
        if key not in doc:
            return 400
        if key == "HostName":
            if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?", value):
                return 400
            doc[key] = value
            doc["FQDN"] = value + ".example.test"
        elif isinstance(value, dict) and key in ("NTP", "DHCPv4", "VLAN"):
            flag = {"NTP": "ProtocolEnabled", "DHCPv4": "DHCPEnabled", "VLAN": "VLANEnable"}[key]
            if type(value.get(flag)) is not bool:
                return 400
            if key == "VLAN" and value[flag]:
                vid = value.get("VLANId")
                if type(vid) is not int or not 1 <= vid <= 4094 or len(value) != 2:
                    return 400
            elif len(value) != 1:
                return 400
            doc[key].update(value)
        else:
            return 400
        self.versions[path] += 1
        self.event("OK", "Network setting changed: " + key)
        return 204

    def post(self, path, body):
        if path == RESET:
            mode = body.get("ResetType")
            if mode not in self.docs[SYSTEM]["Actions"]["#ComputerSystem.Reset"]["ResetType@Redfish.AllowableValues"]:
                return 400
            if mode in ("GracefulRestart", "ForceRestart", "PowerCycle") or (
                    mode == "On" and self.docs[SYSTEM]["PowerState"] == "Off"):
                if self.bios.apply():
                    self.versions[SETTINGS] += 1
                    self.event("OK", "BIOS settings applied")
            self.docs[SYSTEM]["PowerState"] = "Off" if mode in ("ForceOff","GracefulShutdown") else "On"
            self.event("OK", "Power action " + mode)
            self.update()
        elif path == CLEAR:
            self.docs[SERVICE+"/Entries"]["Members"].clear()
        else:
            return 404
        return 204
