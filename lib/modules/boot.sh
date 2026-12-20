#!/usr/bin/env bash
bmcmgr_boot_route() {
	local boot_target='' boot_mode=Once rc=0
	[[ ! $data_file$interval$count$severity$since ]] || return 2
	case $hw_action in
	status | order | options) [[ $# == 2 && ! $preview ]] || return 2 ;;
	override)
		[[ ! $stdin_password && ($# == 3 || $# == 4) ]] || return 2
		case $3 in
		pxe) boot_target=Pxe ;;
		hdd) boot_target=Hdd ;;
		usb) boot_target=Usb ;;
		cd) boot_target=Cd ;;
		bios) boot_target=BiosSetup ;;
		none)
			[[ $# == 3 ]] || return 2
			boot_target=None
			boot_mode=Disabled
			;;
		*) return 2 ;;
		esac
		if [[ $# == 4 ]]; then
			case $4 in
			once) boot_mode=Once ;;
			continuous) boot_mode=Continuous ;;
			*) return 2 ;;
			esac
		fi
		[[ $host == 127.0.0.1 ]] || return 6
		;;
	*) return 2 ;;
	esac
	bmcmgr_rf_route redfish root || rc=$?
	command_id="boot $hw_action"
	if [[ $boot_target ]]; then
		printf 'time=%(%FT%T%z)T actor=%s correlation=%s command=boot.override target=127.0.0.1:%s device=%s mode=%s preview=%s exit=%s\n' -1 "$UID" "$BASHPID-$RANDOM" "${port:-443}" "$boot_target" "$boot_mode" "${preview:-0}" "$rc" >&2
	fi
	return "$rc"
}

# 以取得 If-Match 的同一份資源檢查能力，兩次確認期間的變動交由 ETag 偵測。
bmcmgr_boot_validate() {
	local answer
	printf '%s' "$response" | jq -e --arg target "$boot_target" --arg mode "$boot_mode" '
		.Boot | (."BootSourceOverrideTarget@Redfish.AllowableValues"|arrays|index($target)!=null)
		and (."BootSourceOverrideEnabled@Redfish.AllowableValues"|arrays|index($mode)!=null)' >/dev/null || return 6
	if [[ ! $preview ]]; then
		[[ -t 0 && -t 3 ]] || return 9
		printf 'Boot override %s (%s) on %s%s. Type override: ' "$boot_target" "$boot_mode" "$origin" "$uri" >&3
		IFS= read -r answer && [[ $answer == override ]] || return 12
	fi
}

bmcmgr_boot_read() {
	local link hw_rows system uri method=PATCH payload state=accepted
	if [[ $boot_target ]]; then
		printf '%s' "$response" | jq -e '.Oem.Bmcmgr.Simulator==true and .RedfishVersion=="1.16.0"' >/dev/null || return 6
	fi
	link=$(printf '%s' "$response" | jq -er '.Systems["@odata.id"]|strings') || return 6
	bmcmgr_hw_members "$link" || return $?
	system=$(printf '%s' "$hw_rows" | jq -ec 'select(length==1)|.[0]|select(.Boot|type=="object")') || return 6
	case $hw_action in
	status)
		response=$(printf '%s' "$system" | jq -ec '{Target:.Boot.BootSourceOverrideTarget,Mode:.Boot.BootSourceOverrideEnabled,LastBoot:.Oem.Bmcmgr.LastBoot}') || return 11
		;;
	order)
		response=$(printf '%s' "$system" | jq -ec '.Boot.BootOrder|arrays|{Order:to_entries|map({Position:(.key+1),BootOptionReference:.value})}') || return 6
		;;
	options)
		link=$(printf '%s' "$system" | jq -er '.Boot.BootOptions["@odata.id"]|strings') || return 6
		bmcmgr_hw_members "$link" || return $?
		response=$(printf '%s' "$hw_rows" | jq -c '{Options:map({BootOptionReference,DisplayName,BootOptionEnabled})}') || return 11
		;;
	override)
		uri=$(printf '%s' "$system" | jq -er '.["@odata.id"]|strings') || return 6
		[[ $uri == /redfish/v1/Systems/Node ]] || return 6
		payload=$(jq -nc --arg target "$boot_target" --arg mode "$boot_mode" '{Boot:{BootSourceOverrideTarget:$target,BootSourceOverrideEnabled:$mode}}') || return 11
		bmcmgr_rf_write || return $?
		if [[ $preview ]]; then state=preview; fi
		response=$(jq -nc --arg target "$boot_target" --arg mode "$boot_mode" --arg state "$state" '{Status:$state,Target:$target,Mode:$mode}') || return 11
		;;
	esac
}
