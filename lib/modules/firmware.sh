#!/usr/bin/env bash
bmcmgr_firmware_route() {
	local rc=0 fw_python=python outcome=Rejected fw_correlation="$BASHPID-$RANDOM"
	[[ $# == 2 && ! $data_file$count$severity$since && (! $interval || $fw_wait) ]] || return 2
	case $hw_action in
	info) return 6 ;;
	inventory | bmc | bios | status) [[ ! $preview ]] || return 2 ;;
	update)
		[[ $fw_target && $fw_file && ! $stdin_password ]] || return 2
		[[ ($preview && ! $fw_wait$username$auth) || ($fw_wait && ! $preview) ]] || return 2
		[[ $host == 127.0.0.1 ]] || return 6
		if [[ $OSTYPE == linux* ]]; then fw_python=python3; fi
		type -P "$fw_python" >/dev/null || return 6
		;;
	*) return 2 ;;
	esac
	bmcmgr_rf_route redfish root || rc=$?
	[[ $command_id == 'redfish root' ]] || return "$rc"
	command_id="firmware $hw_action"
	if [[ $hw_action == update ]]; then
		if [[ $rc == 0 ]]; then
			outcome=$(printf '%s' "$rf_data" | jq -er '.Status') || return 11
			if [[ $fw_wait ]]; then
				task_result=1
				case $outcome in
				Verified) ;;
				Unknown) rc=$(printf '%s' "$rf_data" | jq -er '.ExitCode') || return 11 ;;
				*) rc=11 ;;
				esac
			fi
		fi
		printf 'time=%(%FT%T%z)T actor=%s correlation=%s command=firmware.update target=127.0.0.1:%s component=%s preview=%s result=%s exit=%s\n' -1 "$UID" "$fw_correlation" "$port" "$fw_target" "${preview:-0}" "$outcome" "$rc" >&2
	fi
	return "$rc"
}

bmcmgr_firmware_simulator() {
	printf '%s' "$response" | jq -e '.Oem.Bmcmgr.Simulator==true and .RedfishVersion=="1.16.0" and .UpdateService["@odata.id"]=="/redfish/v1/UpdateService" and .TaskService["@odata.id"]=="/redfish/v1/TaskService"' >/dev/null
}

bmcmgr_firmware_read() {
	local service link hw_rows inventory source=$response
	if [[ $hw_action == update ]]; then bmcmgr_firmware_simulator || return 6; fi
	link=$(printf '%s' "$source" | jq -er '.UpdateService["@odata.id"]|strings') || return 6
	bmcmgr_rf_get "$link" || return $?
	service=$(printf '%s' "$response" | jq -ec objects) || return 11
	if [[ $hw_action == status ]]; then
		response=$(printf '%s' "$service" | jq -ec '{ServiceEnabled,State:.Status.State,Health:.Status.Health,MaxImageSizeBytes,PreflightOnly:.Oem.Bmcmgr.PreflightOnly,ActiveTask:.Oem.Bmcmgr.ActiveTask,Targets:(.Oem.Bmcmgr.Targets // [] | join(","))}') || return 11
		return 0
	fi
	link=$(printf '%s' "$service" | jq -er '.FirmwareInventory["@odata.id"]|strings') || return 6
	bmcmgr_hw_members "$link" || return $?
	inventory=$hw_rows
	if [[ $hw_action == update ]]; then
		link=$(printf '%s' "$source" | jq -er '.Systems["@odata.id"]|strings') || return 6
		bmcmgr_hw_members "$link" || return $?
		response=$(printf '%s\n%s\n%s\n' "$service" "$inventory" "$hw_rows" |
			"$fw_python" -I "$root/helpers/firmware.py" "${fw_target^^}" "$fw_file" 2>&3) || return $?
		if [[ $fw_wait ]]; then bmcmgr_firmware_update || return $?; fi
		return 0
	fi
	response=$(printf '%s' "$inventory" | jq -ec --arg action "$hw_action" '
		map(select($action=="inventory" or (.Id|ascii_downcase)==$action)|
		    {Id,Name,Manufacturer,Version,Updateable,State:.Status.State,Health:.Status.Health}) |
		select($action=="inventory" or length==1) | {Firmware:.}') || return 6
}

# POST 僅帶已核對的模擬版本與指紋，不傳檔案、路徑或外部 URL。
bmcmgr_firmware_update() {
	local plan=$response action=/redfish/v1/UpdateService/Actions/Oem/Bmcmgr.SimulateUpdate
	local payload answer uri task_id='' task version='' result=Failed code
	# Git Bash 會轉換原生程式的絕對路徑參數，改從 JSON 讀回後在 Bash 比對。
	local advertised
	advertised=$(printf '%s' "$service" | jq -er '
		select(.FirmwareInventory["@odata.id"]=="/redfish/v1/UpdateService/FirmwareInventory") |
		.Oem.Bmcmgr | select(.PreflightOnly==false and .ActiveTask==null) | .SimulateUpdate | strings') || return 6
	[[ $advertised == "$action" ]] || return 6
	bmcmgr_rf_get /redfish/v1/TaskService || return $?
	printf '%s' "$response" | jq -e '.ServiceEnabled==true and .Tasks["@odata.id"]=="/redfish/v1/TaskService/Tasks"' >/dev/null || return 6
	[[ -t 0 && -t 3 ]] || return 9
	payload=$(printf '%s' "$plan" | jq -ec '{Target,CurrentVersion,NewVersion,SHA256}') || return 11
	printf 'Simulate firmware update on %s: %s\nType %s: ' "$origin" "$payload" "$fw_target" >&3
	IFS= read -r answer && [[ $answer == "$fw_target" ]] || return 12
	printf 'Confirm by typing %s: ' "$host" >&3
	IFS= read -r answer && [[ $answer == "$host" ]] || return 12
	printf 'time=%(%FT%T%z)T actor=%s correlation=%s command=firmware.update target=127.0.0.1:%s component=%s result=Submitting\n' -1 "$UID" "$fw_correlation" "$port" "$fw_target" >&3
	bmcmgr_rf_request POST "$action" "$payload" '' || {
		code=$?
		case $status in
		401 | 403 | 409 | 412 | 400) return "$code" ;;
		esac
		bmcmgr_firmware_unknown "$code"
		return
	}
	if [[ $status != 202 ]] || ! uri=$(printf '%s' "$headers" | jq -er '.location|select(length==1)|.[0]|strings') ||
		[[ ! $uri =~ ^/redfish/v1/TaskService/Tasks/([1-9][0-9]{0,8})$ ]]; then
		bmcmgr_firmware_unknown 11
		return
	fi
	task_id=${uri##*/}
	printf 'Firmware task %s accepted. Use task status %s to check progress. correlation=%s\n' "$task_id" "$task_id" "$fw_correlation" >&3
	bmcmgr_task_poll || {
		bmcmgr_firmware_unknown "$?"
		return
	}
	task=$response
	if printf '%s' "$task" | jq -e '.TaskState=="Completed"' >/dev/null; then
		bmcmgr_rf_get "/redfish/v1/UpdateService/FirmwareInventory/${fw_target^^}" || {
			bmcmgr_firmware_unknown "$?"
			return
		}
		version=$(printf '%s' "$response" | jq -er --arg id "${fw_target^^}" 'select(.Id==$id)|.Version|strings|select(test("^[0-9]{1,5}[.][0-9]{1,5}$"))') || {
			bmcmgr_firmware_unknown 11
			return
		}
		result=Mismatch
		if printf '%s' "$plan" | jq -e --arg v "$version" '.NewVersion==$v' >/dev/null; then result=Verified; fi
	elif ! printf '%s' "$task" | jq -e '.TaskState=="Exception" or .TaskState=="Cancelled" or .TaskState=="Killed"' >/dev/null; then
		bmcmgr_firmware_unknown 11
		return
	fi
	response=$(printf '%s\n%s\n' "$plan" "$task" | jq -ecs --arg result "$result" --arg v "$version" '
		.[0] + {Status:$result,TaskId:.[1].Id,TaskState:.[1].TaskState,Message:.[1].Message,
		PercentComplete:.[1].PercentComplete,ObservedVersion:(if $v=="" then null else $v end)}') || return 11
}

bmcmgr_firmware_unknown() {
	printf 'Update outcome unknown. Check task list and firmware inventory before any further action.\n' >&3
	response=$(printf '%s' "$plan" | jq -ec --arg id "$task_id" --argjson code "$1" '
		. + {Status:"Unknown",ExitCode:$code,TaskId:(if $id=="" then null else $id end),TaskState:"Unknown"}') || return 11
}
