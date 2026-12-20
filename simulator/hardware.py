"""可重現的 Redfish 硬體測試資料，不使用實機資訊。"""


def resources(number=1):
    base = "/redfish/v1/"
    docs = {}

    def link(path):
        return {"@odata.id": base + path}

    def collection(path, members):
        refs = []
        for item in members:
            child = path + "/" + item["Id"]
            refs.append(link(child))
            docs[base + child] = {**link(child), **item}
        docs[base + path] = {"Members": refs, "Members@odata.count": len(refs)}
        return link(path)

    sys = "Systems/Node"
    status = {"Health": "OK", "State": "Enabled"}
    processors = [{"Id": f"CPU{i}", "Model": "Demo 32-Core", "TotalCores": 32,
                   "TotalThreads": 64, "MaxSpeedMHz": 3600, "Status": status} for i in (1, 2)]
    dimms = [{"Id": f"DIMM{i}", "DeviceLocator": f"Slot {i}", "MemoryDeviceType": "DDR5",
              "CapacityMiB": 65536, "OperatingSpeedMhz": 4800, "Status": status} for i in range(1, 9)]
    pci = [{"Id": "GPU1", "Name": "Demo GPU", "DeviceType": "SingleFunction", "Status": status},
           {"Id": "NIC1", "Name": "Demo Ethernet Adapter", "Status": status}]
    system = {"Id": "Node", "Manufacturer": "Demo Server", "Model": "RS-2000",
              "SerialNumber": f"SIM-{number:04d}", "BiosVersion": "1.20", "PowerState": "On",
              "Status": status, "ProcessorSummary": {"Count": 2},
              "MemorySummary": {"TotalSystemMemoryGiB": 512},
              "Processors": collection(sys+"/Processors", processors),
              "Memory": collection(sys+"/Memory", dimms),
              "PCIeDevices": collection(sys+"/PCIeDevices", pci)}
    manager = {"Id": "Controller", "Model": "Demo BMC", "FirmwareVersion": "2.10",
               "Status": status, "DateTime": "2026-12-20T00:00:00Z", "ManagerType": "BMC"}
    readings = [("CPU1", "Temperature", 45, "Cel"), ("CPU2", "Temperature", 47, "Cel"),
                ("Fan1", "Rotational", 8200, "RPM"), ("Fan2", "Rotational", 8100, "RPM"),
                ("PSU1", "Power", 350, "W"), ("Rail12V", "Voltage", 12100, "mV"),
                ("RailCurrent", "Current", 0, "A")]
    sensors = [{"Id": key, "ReadingType": kind, "Reading": value, "ReadingUnits": unit,
                "Status": status} for key, kind, value, unit in readings]
    sensors[0]["Thresholds"] = {"UpperCritical": {"Reading": 90}}
    chassis = {"Id": "RackUnit", "Model": "Demo 2U", "SerialNumber": system["SerialNumber"],
               "Sensors": collection("Chassis/RackUnit/Sensors", sensors)}
    # SAS 與 SATA 連到 RAID 控制器，兩台 PCIe NVMe 直接連接主機。
    storage = sys + "/Storage"
    raid = storage + "/RAID"
    refs = []
    for number, (media, protocol, size) in enumerate(
            [("HDD", "SAS", 4000)] * 4 + [("SSD", "SATA", 960)] * 2 +
            [("SSD", "NVMe", 1920)] * 2, 1):
        drive_id = f"Drive{number}"
        path = (raid if number <= 6 else storage + "/Direct") + "/Drives/" + drive_id
        refs.append(link(path))
        docs[base + path] = {**link(path), "Id": drive_id, "Model": f"Demo {protocol} {size}GB",
                             "SerialNumber": f"DISK-{number:04d}", "Revision": "1.01",
                             "MediaType": media, "Protocol": protocol, "CapacityBytes": size * 10**9,
                             "Status": status.copy()}
    volumes = [
        {"Id": "Volume1", "Name": "Data", "RAIDType": "RAID5", "CapacityBytes": 12 * 10**12,
         "Links": {"Drives": refs[:4]}, "Status": status.copy()},
        {"Id": "Volume2", "Name": "System", "RAIDType": "RAID1", "CapacityBytes": 960 * 10**9,
         "Links": {"Drives": refs[4:6]}, "Status": status.copy()}]
    controller = {"Id": "Controller1", "Model": "Demo SAS RAID", "SerialNumber": "CTRL-0001",
                  "FirmwareVersion": "2.10", "SupportedDeviceProtocols": ["SAS", "SATA"], "Status": status}
    system["Storage"] = collection(storage, [
        {"Id": "RAID", "Controllers": collection(raid + "/Controllers", [controller]),
         "Drives": refs[:6], "Volumes": collection(raid + "/Volumes", volumes), "Status": status.copy()},
        {"Id": "Direct", "Drives": refs[6:], "Status": status}])
    firmware = [
        {"Id": component, "Name": name, "Version": version, "Manufacturer": system["Manufacturer"],
         "Updateable": component in ("BMC", "BIOS"), "Status": status.copy()}
        for component, name, version in (
            ("BMC", "BMC", manager["FirmwareVersion"]), ("BIOS", "BIOS", system["BiosVersion"]),
            ("CPLD", "CPLD", "1.05"), ("RAID", "RAID Controller", controller["FirmwareVersion"]),
            ("NIC", "Ethernet Adapter", "3.20"), ("PSU", "Power Supply", "1.08"))]
    docs[base+"UpdateService"] = {
        "Id": "UpdateService", "ServiceEnabled": True, "Status": status.copy(),
        "FirmwareInventory": collection("UpdateService/FirmwareInventory", firmware),
        "MaxImageSizeBytes": 1048576,
        "Oem": {"Bmcmgr": {"PreflightOnly": True, "Targets": ["BMC", "BIOS"]}}}
    docs[base] = {"UpdateService": link("UpdateService"),"RedfishVersion": "1.16.0", "Systems": collection("Systems", [system]),
                  "Managers": collection("Managers", [manager]), "Chassis": collection("Chassis", [chassis]),
                  "SessionService": link("Local")}
    return docs
