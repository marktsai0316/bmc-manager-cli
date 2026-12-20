def health: .Status.HealthRollup // .Status.Health // "Unknown";
def volume:
  {StorageId,Id,Name,RAIDType,CapacityBytes,State:.Status.State,Health:health,
   Drives:[.Links.Drives[]? | .["@odata.id"] | strings | split("/") | last]};
[.[] | .Units[]?] as $units |
[.[] | .Controllers[]?] as $controllers |
[.[] | .Drives[]?] as $drives |
[.[] | .Volumes[]?] as $volumes |
if $action=="overall" or $action=="storage" then
  {Storage: (($units+$controllers+$drives+$volumes) | map({Status}))}
elif $action=="list" then
  {Storage:($units | map(.Id as $id | {
    Id,Controllers:([$controllers[]|select(.StorageId==$id)]|length),
    Drives:([$drives[]|select(.StorageId==$id)]|length),
    Volumes:([$volumes[]|select(.StorageId==$id)]|length),Health:health}))}
elif $action=="controller" then
  {Controllers:($controllers|map({StorageId,Id:(.Id // .MemberId),Model,SerialNumber,
    FirmwareVersion,SupportedDeviceProtocols,Health:health}))}
elif $action=="drive" then
  {Drives:($drives|map(select($drive=="" or .Id==$drive)|
    {StorageId,Id,MediaType,Protocol,Model,SerialNumber,CapacityBytes,
     FirmwareVersion:(.Revision // .FirmwareVersion),State:.Status.State,Health:health}))}
  | select($drive=="" or (.Drives|length)==1)
elif $action=="volume" then {Volumes:($volumes|map(volume))}
elif $action=="raid" then
  {RAID:($volumes|map(select(.RAIDType!=null and .RAIDType!="None") | volume | del(.Name)))}
else empty end
