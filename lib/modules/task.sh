#!/usr/bin/env bash
bmcmgr_task_route() {
	local task_id=$3 rc=0 LC_ALL=C
	[[ ! $data_file$count$severity$since && (! $interval || $hw_action == wait) ]] || return 2
	[[ ! $preview || $hw_action == cancel ]] || return 2
	case $hw_action in
	list) [[ $# == 2 ]] || return 2 ;;
	status | wait | cancel)
		[[ $# == 3 && $task_id =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$ ]] || return 2
		if [[ $hw_action == cancel ]]; then
			[[ ! $stdin_password ]] || return 2
			[[ $host == 127.0.0.1 ]] || return 6
		fi
		;;
	*) return 2 ;;
	esac
	bmcmgr_rf_route redfish root || rc=$?
	[[ $command_id == 'redfish root' ]] || return "$rc"
	command_id="task $hw_action"
	if [[ $hw_action == cancel ]]; then
		printf 'time=%(%FT%T%z)T actor=%s correlation=%s command=task.cancel target=127.0.0.1:%s task=%s preview=%s exit=%s\n' -1 "$UID" "$BASHPID-$RANDOM" "$port" "$task_id" "${preview:-0}" "$rc" >&2
	fi
	if [[ $hw_action == wait || $hw_action == cancel ]]; then
		if [[ $rc == 3 || $rc == 7 ]]; then
			rf_data=$(jq -nc --arg id "$task_id" '{Id:$id,TaskState:"Unknown",PercentComplete:null,Message:"Check task status before retrying."}') || return 11
			task_result=1
		elif [[ $rc == 0 && $hw_action == wait ]]; then
			task_result=1
			printf '%s' "$rf_data" | jq -e '.TaskState=="Completed"' >/dev/null || return 11
		fi
	fi
	return "$rc"
}

bmcmgr_task_validate() {
	local answer
	printf '%s' "$headers" | jq -e '.allow|join(",")|split(",")|map(gsub(" ";""))|index("DELETE")!=null' >/dev/null || return 6
	printf '%s' "$response" | jq -e --arg id "$task_id" '.Id==$id and .Oem.Bmcmgr.Cancellable==true and (.TaskState=="New" or .TaskState=="Running")' >/dev/null || return 6
	if [[ ! $preview ]]; then
		[[ -t 0 && -t 3 ]] || return 9
		printf 'Cancel task %s on %s. Type cancel: ' "$task_id" "$origin" >&3
		IFS= read -r answer && [[ $answer == cancel ]] || return 12
	fi
}

bmcmgr_task_read() {
	local link collection uri hw_rows method=DELETE payload=''
	if [[ $hw_action == cancel ]]; then
		printf '%s' "$response" | jq -e '.Oem.Bmcmgr.Simulator==true and .RedfishVersion=="1.16.0"' >/dev/null || return 6
	fi
	link=$(printf '%s' "$response" | jq -er '.TaskService["@odata.id"]|strings') || return 6
	bmcmgr_rf_get "$link" || return $?
	collection=$(printf '%s' "$response" | jq -er 'select(.ServiceEnabled!=false)|.Tasks["@odata.id"]|strings') || return 6
	if [[ $hw_action == list ]]; then
		bmcmgr_hw_members "$collection" || return $?
		response=$(printf '%s' "$hw_rows" | jq -ec --arg id '' -f "$root/lib/modules/task.jq") || return 11
		return 0
	fi
	bmcmgr_rf_collect "$collection" || return $?
	uri=$(printf '%s' "$response" | jq -er --arg id "$task_id" '.Members|arrays|map(.["@odata.id"]|strings|select(endswith("/"+$id)))|select(length==1)|.[0]') || return 11
	bmcmgr_rf_uri "$uri" || return 11
	uri=$safe_uri
	if [[ $hw_action == cancel ]]; then
		[[ $uri == "/redfish/v1/TaskService/Tasks/$task_id" ]] || return 6
		bmcmgr_rf_write || return $?
		if [[ $preview ]]; then
			response=$(jq -nc --arg id "$task_id" '{Id:$id,Action:"cancel",Status:"preview"}') || return 11
			return 0
		fi
	fi
	bmcmgr_task_poll
}

bmcmgr_task_poll() {
	local state percent bar delay remaining deadline='' request_limit=$timeout timeout=$timeout retry=$retry
	if [[ $hw_action == wait || $fw_wait ]]; then
		deadline=$((${EPOCHREALTIME//[.,]/} + ${wait_limit:-300} * 1000000))
		retry=0
	fi
	while :; do
		if [[ $deadline ]]; then
			remaining=$((deadline - ${EPOCHREALTIME//[.,]/}))
			((remaining > 0)) || return 7
			if ((remaining < request_limit * 1000000)); then
				printf -v timeout '%d.%06d' "$((remaining / 1000000))" "$((remaining % 1000000))"
			fi
		fi
		bmcmgr_rf_get "$uri" || return $?
		response=$(printf '%s' "$response" | jq -ec --arg id "$task_id" -f "$root/lib/modules/task.jq") || return 11
		if [[ $hw_action == cancel ]]; then
			printf '%s' "$response" | jq -e '.TaskState=="Cancelled"' >/dev/null || return 11
		fi
		[[ $deadline ]] || return 0
		state=$(printf '%s' "$response" | jq -er '.TaskState') || return 11
		percent=$(printf '%s' "$response" | jq -r '.PercentComplete // "?"') || return 11
		bar=''
		if [[ $percent != '?' ]]; then
			printf -v bar '%*s' "$((percent / 5))" ''
			printf -v bar '[%-20s] ' "${bar// /#}"
		fi
		printf 'Task %s %s %s%s%%\n' "$task_id" "$state" "$bar" "$percent" >&3
		case $state in
		New | Starting | Running | Pending | Suspended | Stopping | Cancelling | Service) ;;
		*) return 0 ;;
		esac
		delay=${interval:-2}
		remaining=$((deadline - ${EPOCHREALTIME//[.,]/}))
		((remaining > 0)) || return 7
		if ((delay * 1000000 >= remaining)); then
			printf -v delay '%d.%06d' "$((remaining / 1000000))" "$((remaining % 1000000))"
			sleep "$delay" || return 12
			return 7
		fi
		sleep "$delay" || return 12
	done
}
