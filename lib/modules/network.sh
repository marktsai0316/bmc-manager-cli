#!/usr/bin/env bash
bmcmgr_network_route() {
	local field=$3 value=$4 rc=0 patch='' LC_ALL=C
	[[ ! $data_file$interval$count$severity$since ]] || return 2
	case $hw_action in
	info | interface | ipv4 | ipv6 | mac | dns | vlan | dhcp | hostname | ntp)
		[[ $# == 2 && ! $preview ]] || return 2
		;;
	set)
		[[ $# == 4 && ! $stdin_password ]] || return 2
		case "$field:$value" in
		hostname:*)
			[[ $value =~ ^[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?$ ]] || return 2
			patch="{\"HostName\":\"$value\"}"
			;;
		dhcp:on | dhcp:off | ntp:on | ntp:off)
			if [[ $value == on ]]; then value=true; else value=false; fi
			if [[ $field == dhcp ]]; then
				patch="{\"DHCPv4\":{\"DHCPEnabled\":$value}}"
			else
				patch="{\"NTP\":{\"ProtocolEnabled\":$value}}"
			fi
			;;
		vlan:off) patch='{"VLAN":{"VLANEnable":false}}' ;;
		vlan:*)
			[[ $value =~ ^[1-9][0-9]{0,3}$ ]] && ((value <= 4094)) || return 2
			patch="{\"VLAN\":{\"VLANEnable\":true,\"VLANId\":$value}}"
			;;
		*) return 2 ;;
		esac
		;;
	*) return 2 ;;
	esac
	if [[ $patch && $host != 127.0.0.1 ]]; then
		printf 'bmcmgr: network set requires the local simulator.\n' >&2
		return 6
	fi
	bmcmgr_rf_route redfish root || rc=$?
	command_id="network $hw_action"
	if [[ $patch ]]; then
		printf 'time=%(%FT%T%z)T actor=%s correlation=%s command=network.set.%s target=127.0.0.1:%s preview=%s exit=%s\n' -1 "$UID" "$BASHPID-$RANDOM" "$field" "${port:-443}" "${preview:-0}" "$rc" >&2
	fi
	return "$rc"
}

bmcmgr_network_read() {
	local link hw_rows manager protocol='' uri='' method=PATCH payload=$patch answer
	if [[ $patch ]]; then
		printf '%s' "$response" | jq -e '.Oem.Bmcmgr.Simulator==true and .RedfishVersion=="1.16.0"' >/dev/null || return 6
	fi
	link=$(printf '%s' "$response" | jq -er '.Managers["@odata.id"]|strings') || return 6
	bmcmgr_hw_members "$link" || return $?
	manager=$(printf '%s' "$hw_rows" | jq -ec 'select(length==1)|.[0]') || return 6
	if [[ $hw_action == ntp || $field == ntp || $hw_action == info ]]; then
		protocol=$(printf '%s' "$manager" | jq -r '.NetworkProtocol["@odata.id"] // empty') || return 11
		if [[ $field == ntp && ! $protocol ]]; then return 6; fi
		if [[ $protocol ]]; then
			bmcmgr_rf_get "$protocol" || return $?
			if [[ $patch ]]; then
				uri=$protocol
			else
				protocol=$(printf '%s' "$response" | jq -c '.NTP') || return 11
			fi
		fi
		if [[ $hw_action == ntp ]]; then
			[[ $protocol && $protocol != null ]] || return 6
			response="{\"NTP\":$protocol}"
			return 0
		fi
	fi
	if [[ ! $uri ]]; then
		link=$(printf '%s' "$manager" | jq -er '.EthernetInterfaces["@odata.id"]|strings') || return 6
		bmcmgr_hw_members "$link" || return $?
		if [[ ! $patch ]]; then
			response=$(printf '%s\n%s\n' "$hw_rows" "${protocol:-null}" | jq -esc --arg action "$hw_action" -f "$root/lib/modules/network.jq") || return 6
			return 0
		fi
		uri=$(printf '%s' "$hw_rows" | jq -er 'select(length==1)|.[0]["@odata.id"]|strings') || return 6
	fi
	if [[ $field == ntp ]]; then
		[[ $uri == /redfish/v1/Managers/Controller/NetworkProtocol ]] || return 6
	else
		[[ $uri == /redfish/v1/Managers/Controller/EthernetInterfaces/eth0 ]] || return 6
	fi
	if [[ ! $preview ]]; then
		[[ -t 0 && -t 3 ]] || return 9
		printf 'Network change %s on %s%s. Type set: ' "$patch" "$origin" "$uri" >&3
		IFS= read -r answer && [[ $answer == set ]] || return 12
	fi
	bmcmgr_rf_write || {
		local failure=$?
		if [[ $status == 412 ]]; then
			printf 'Network configuration changed. Read it again before applying changes.\n' >&3
		elif [[ ! $preview && ($failure == 3 || $failure == 7) ]]; then
			printf 'Network write outcome unknown. Check network info before retrying.\n' >&3
		fi
		return "$failure"
	}
	response=$(jq -nc --arg path "$uri" --argjson change "$patch" --arg dry "$preview" '{Target:$path,Change:$change,Status:(if $dry=="1" then "preview" else "accepted" end)}') || return 11
}
