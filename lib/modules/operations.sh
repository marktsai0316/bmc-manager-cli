#!/usr/bin/env bash
bmcmgr_ops_action() {
	local method=POST uri answer payload='{}' op=$hw_action
	if [[ $hw_module == power ]]; then
		case $op in
		on) op=On ;;
		off) op=ForceOff ;;
		graceful-shutdown) op=GracefulShutdown ;;
		restart) op=GracefulRestart ;;
		cycle) op=PowerCycle ;;
		reset) op=ForceRestart ;;
		*) return 2 ;;
		esac
		uri=$(printf '%s' "$hw_rows" | jq -er --arg mode "$op" 'select(length==1)|.[0].Actions["#ComputerSystem.Reset"]|select(.["ResetType@Redfish.AllowableValues"]|arrays|index($mode)!=null)|.target|strings') || return 6
		[[ $uri == */Actions/ComputerSystem.Reset ]] || return 11
		payload=$(jq -nc --arg mode "$op" '{ResetType:$mode}') || return 11
	else
		uri=$(printf '%s' "$hw_rows" | jq -er 'select(length==1)|.[0].Actions["#LogService.ClearLog"].target|strings') || return 6
		[[ $uri == */Actions/LogService.ClearLog ]] || return 11
	fi
	bmcmgr_rf_uri "$uri" || return 11
	uri=$safe_uri
	if [[ $preview ]]; then
		response=$(jq -nc --arg op "$op" --arg path "$uri" '{Status:"preview",Action:$op,Target:$path}')
		return
	fi
	[[ -t 0 && -t 3 ]] || return 9
	[[ $username || ($host == 127.0.0.1 && $sim == true) ]] || return 4
	printf 'Confirm %s on %s%s. Type %s: ' "$op" "$origin" "$uri" "$hw_action" >&3
	IFS= read -r answer && [[ $answer == "$hw_action" ]] || return 12
	bmcmgr_rf_write || return $?
	response=$(jq -nc --arg op "$op" '{Status:"accepted",Action:$op}')
}

bmcmgr_ops_read() {
	local hw_rows='' link sim
	sim=$(printf '%s' "$response" | jq -r '.Oem.Bmcmgr.Simulator // false')
	if [[ $hw_module == diag ]]; then
		response=$(printf '%s' "$response" | jq -ec --arg target "$origin" 'select(.RedfishVersion|type=="string")|{Target:$target,Connection:"OK",TLS:"verified",RedfishVersion,SessionService:(.SessionService!=null)}') || return 11
		return 0
	fi
	if [[ $hw_module == power ]]; then
		link=$(printf '%s' "$response" | jq -er '.Systems["@odata.id"]|strings') || return 6
		bmcmgr_hw_members "$link" || return $?
		if [[ $hw_action == status ]]; then
			response=$(printf '%s' "$hw_rows" | jq -c '{Systems:map({Id,PowerState,Health:.Status.Health})}') || return 11
			return 0
		fi
	else
		link=$(printf '%s' "$response" | jq -er '.Managers["@odata.id"]|strings') || return 6
		bmcmgr_hw_members "$link" || return $?
		link=$(printf '%s' "$hw_rows" | jq -er 'select(length==1)|.[0].LogServices["@odata.id"]|strings') || return 6
		bmcmgr_hw_members "$link" || return $?
		if [[ $hw_action != clear ]]; then
			link=$(printf '%s' "$hw_rows" | jq -er 'select(length==1)|.[0].Entries["@odata.id"]|strings') || return 6
			bmcmgr_hw_members "$link" || return $?
			response=$(printf '%s' "$hw_rows" | jq -c --arg level "$severity" --arg since "$since" '{Events:map(select(($level=="" or .Severity==$level) and ($since=="" or (.Created // "")[0:10]>=$since))|{Id,Created,Severity,Message})}') || return 11
			return 0
		fi
	fi
	bmcmgr_ops_action
}

bmcmgr_ops_route() {
	local hw_module=$1 hw_action=$2 change='' rc=0 n=0 watching=''
	if [[ $1 == media ]]; then
		bmcmgr_media_route "$@"
		return
	fi
	if [[ $1 == task ]]; then
		bmcmgr_task_route "$@"
		return
	fi
	if [[ $1 == firmware ]]; then
		bmcmgr_firmware_route "$@"
		return
	fi
	if [[ $1 == user ]]; then
		bmcmgr_user_route "$@"
		return
	fi
	if [[ $1 == boot ]]; then
		bmcmgr_boot_route "$@"
		return
	fi
	if [[ $1 == bios ]]; then
		bmcmgr_bios_route "$@"
		return
	fi
	if [[ $1 == network ]]; then
		bmcmgr_network_route "$@"
		return
	fi
	[[ $# -le 2 && ! $data_file ]] || return 2
	if [[ $hw_action == watch ]]; then
		[[ ! $stdin_password ]] || return 2
		watching=1
		case $1 in
		power) hw_action=status ;;
		sensor | log) hw_action=list ;;
		health) hw_action=overall ;;
		*) return 2 ;;
		esac
	elif [[ $interval$count ]]; then return 2; fi
	[[ ! $severity$since || $1 == log ]] || return 2
	case "$1 $hw_action" in
	'health ') hw_action=overall ;;
	'diag ' | 'diag network' | 'diag tls') hw_action=check ;;
	'power status' | 'health overall' | 'health storage' | 'health media' | 'health system' | 'health bmc' | 'health power' | 'health sensor' | 'log list' | 'log export' | 'sensor list') ;;
	'power consumption')
		hw_module=sensor
		hw_action=power
		;;
	'power supply')
		hw_module=sensor
		hw_action=power
		;;
	'log critical')
		[[ ! $severity || $severity == Critical ]] || return 2
		severity=Critical
		;;
	'log clear' | 'power on' | 'power off' | 'power graceful-shutdown' | 'power restart' | 'power cycle' | 'power reset')
		[[ ! $stdin_password$severity$since ]] || return 2
		change=1
		;;
	*) return 2 ;;
	esac
	[[ ! $preview || $change ]] || return 2
	if [[ $1 == diag && ! $host && $# == 1 ]]; then
		command_id='diag dependencies'
		bmcmgr_platform_check
		return
	fi
	while :; do
		bmcmgr_rf_route redfish root || rc=$?
		if [[ $command_id == 'redfish root' ]]; then command_id="$1 ${2:-$hw_action}"; fi
		if [[ $change ]]; then
			printf 'time=%(%FT%T%z)T actor=%s correlation=%s target=%s:%s command=%s preview=%s exit=%s\n' -1 "$UID" "$BASHPID-$RANDOM" "$host" "$port" "$hw_action" "${preview:-0}" "$rc" >&2
		fi
		n=$((n + 1))
		if [[ ! $watching || $rc != 0 || $n == "$count" ]]; then return "$rc"; fi
		bmcmgr_output_render 0 '' || return 1
		sleep "${interval:-5}" || return 12
	done
}
