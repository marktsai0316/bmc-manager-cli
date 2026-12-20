def health: .Status.Health;
def system: {Id,Manufacturer,Model,SerialNumber,BiosVersion,PowerState,
  CPU:.ProcessorSummary.Count,MemoryGiB:.MemorySummary.TotalSystemMemoryGiB,Health:health};
def manager: {Id,Model,ManagerType,FirmwareVersion,DateTime,State:.Status.State,Health:health};
def cpu: {Parent,Id,Model,TotalCores,TotalThreads,MaxSpeedMHz,Health:health};
def dimm: {Parent,Id,DeviceLocator,MemoryDeviceType,CapacityMiB,OperatingSpeedMhz,Health:health};
def pci: {Parent,Id,Name,Manufacturer,Model,DeviceType,Health:health};
def sensor:
  (.ReadingUnits // "") as $u |
  ({"mV":["V",0.001],"mW":["W",0.001],"mA":["A",0.001],"Cel":["°C",1],"RPM":["RPM",1]}[$u] // [.ReadingUnits,1]) as $unit |
  {Parent,Id,Type:.ReadingType,Reading:(if (.Reading|type)=="number" then .Reading*$unit[1] else null end),
   Unit:$unit[0],Health:health, Thresholds:(.Thresholds | if type=="object" then
     with_entries(.value |= (if (.Reading|type)=="number" then .Reading*$unit[1] else null end)) else null end)};
add |
if $module=="inventory" then
 {Systems:((.Systems//[])|map(system)),Managers:((.Managers//[])|map(manager)),
 Chassis:((.Chassis//[])|map({Id,Model,SerialNumber})),Processors:((.Processors//[])|map(cpu)),
 Memory:((.Memory//[])|map(dimm)),PCIeDevices:((.PCIeDevices//[])|map(pci))}
elif $module=="sensor" then
 {Sensors:(.Sensors|map(sensor)|map(select($action=="list" or
 ($action=="threshold" and .Thresholds!=null) or
 ($action=="fan" and (.Type=="Rotational" or .Unit=="RPM")) or
 ((.Type//""|ascii_downcase)==$action))))}
elif $module=="bmc" then {Managers:(.Managers|map(manager |
 if $action=="version" then {Id,FirmwareVersion} elif $action=="time" then {Id,DateTime}
 elif $action=="status" then {Id,Health,State} else . end))}
elif $action=="cpu" then {Processors:(.Processors|map(cpu))}
elif $action=="memory" then {Memory:(.Memory|map(dimm))}
elif $action=="pcie" then {PCIeDevices:(.PCIeDevices|map(pci))}
else {Systems:(.Systems|map(system))} end
