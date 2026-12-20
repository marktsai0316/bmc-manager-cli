def task:
  if (.Id|type)!="string" or (.TaskState|type)!="string"
     or (.TaskState|test("^[A-Za-z]{1,32}$")|not)
     or (.PercentComplete!=null and (.PercentComplete |
         type!="number" or .<0 or .>100 or floor!=.))
  then error("Invalid task")
  else {Id,Name,TaskState,TaskStatus,PercentComplete,
        Message:([.Messages[]?.Message | strings] | join(" ")),
        Cancellable:.Oem.Bmcmgr.Cancellable} end;
if $id=="" then {Tasks:map(task)} else select(.Id==$id) | task end
