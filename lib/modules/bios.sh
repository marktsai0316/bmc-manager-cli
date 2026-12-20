#!/usr/bin/env bash
bmcmgr_bios_route() {
	local attr=$3 setting=$4 write='' rc=0 LC_ALL=C
	[[ ! $data_file$interval$count$severity$since ]] || return 2
	case $hw_action in
	info | attributes | registry | pending) [[ $# == 2 ]] || return 2 ;;
	get) [[ $# == 3 && $attr ]] || return 2 ;;
	set)
		[[ $# == 4 && $attr && $setting =~ ^[A-Za-z0-9_-]{1,64}$ ]] || return 2
		write=1
		;;
	reset-default)
		[[ $# == 2 ]] || return 2
		write=1
		;;
	*) return 2 ;;
	esac
	[[ ! $attr || $attr =~ ^[A-Za-z][A-Za-z0-9_]{0,63}$ ]] || return 2
	[[ ! $preview || $write ]] || return 2
	if [[ $write ]]; then
		[[ ! $stdin_password ]] || return 2
		[[ $host == 127.0.0.1 ]] || return 6
	fi
	bmcmgr_rf_route redfish root || rc=$?
	command_id="bios $hw_action"
	if [[ $write ]]; then
		printf 'time=%(%FT%T%z)T actor=%s correlation=%s command=bios.%s target=127.0.0.1:%s preview=%s exit=%s\n' -1 "$UID" "$BASHPID-$RANDOM" "$hw_action" "${port:-443}" "${preview:-0}" "$rc" >&2
	fi
	return "$rc"
}

bmcmgr_bios_read() {
	local service=$response hw_rows link system bios registry uri
	if [[ $write ]]; then
		printf '%s' "$service" | jq -e '.Oem.Bmcmgr.Simulator==true and .RedfishVersion=="1.16.0"' >/dev/null || return 6
	fi
	link=$(printf '%s' "$service" | jq -er '.Systems["@odata.id"]|strings') || return 6
	bmcmgr_hw_members "$link" || return $?
	system=$(printf '%s' "$hw_rows" | jq -ec 'select(length==1)|.[0]') || return 6
	link=$(printf '%s' "$system" | jq -er '.Bios["@odata.id"]|strings') || return 6
	bmcmgr_rf_get "$link" || return $?
	bios=$response
	case $hw_action in
	info)
		response=$(printf '%s\n%s\n' "$system" "$bios" | jq -cs '{System:.[0].Id,BiosVersion:.[0].BiosVersion,AttributeRegistry:.[1].AttributeRegistry}') || return 11
		return 0
		;;
	attributes | get)
		response=$(printf '%s' "$bios" | jq -ec --arg name "$attr" '.Attributes|objects|if $name=="" then {Attributes:.} else select(has($name))|{Name:$name,Value:.[$name]} end') || return 6
		return 0
		;;
	esac
	if [[ $hw_action != registry ]]; then
		uri=$(printf '%s' "$bios" | jq -er '."@Redfish.Settings".SettingsObject["@odata.id"]|strings') || return 6
		if [[ $hw_action == pending ]]; then
			bmcmgr_rf_get "$uri" || return $?
			response=$(printf '%s' "$response" | jq -ec '.Attributes|objects|{Pending:.}') || return 11
			return 0
		fi
		[[ $uri == /redfish/v1/Systems/Node/Bios/Settings ]] || return 6
	fi
	registry=$(printf '%s' "$bios" | jq -er '.AttributeRegistry|strings') || return 6
	link=$(printf '%s' "$service" | jq -er '.Registries["@odata.id"]|strings') || return 6
	bmcmgr_hw_members "$link" || return $?
	link=$(printf '%s' "$hw_rows" | jq -er --arg id "$registry" 'map(select(.Id==$id))|select(length==1)|.[0].Location|map(select(.Uri))[0].Uri|strings') || return 6
	bmcmgr_rf_get "$link" || return $?
	response=$(printf '%s' "$response" | jq -ec '.RegistryEntries.Attributes|arrays|select(length>0)|{Registry:map({Name:.AttributeName,ReadOnly,Default:.DefaultValue,Allowed:[.Value[]?.ValueName]})}') || return 11
	if [[ $write ]]; then bmcmgr_bios_stage || return $?; fi
}

bmcmgr_bios_stage() {
	local method=PATCH payload answer result=accepted
	payload=$(printf '%s' "$response" | jq -ec --arg name "$attr" --arg value "$setting" '
		.Registry | map(select(.ReadOnly==false and (.Name|type=="string"))) |
		if $name=="" then
			select(length>0 and all(.[]; .Default as $d | (.Allowed|index($d))!=null)) |
			map({key:.Name,value:.Default})|from_entries
		else
			map(select(.Name==$name and (.Allowed|index($value))!=null)) |
			select(length==1)|{($name):$value}
		end | {Attributes:.}') || return 2
	if [[ $preview ]]; then
		result=preview
	else
		[[ -t 0 && -t 3 ]] || return 9
		printf 'BIOS change %s on %s%s. Type %s: ' "$payload" "$origin" "$uri" "$hw_action" >&3
		IFS= read -r answer && [[ $answer == "$hw_action" ]] || return 12
	fi
	bmcmgr_rf_write || return $?
	response=$(jq -nc --arg state "$result" --argjson patch "$payload" '{Status:$state,Change:$patch.Attributes,ApplyTime:"OnReset"}') || return 11
}
