#!/usr/bin/env bash
# 所有連結沿用 Redfish 來源、分頁與 Session 檢查。
bmcmgr_hw_members() {
	local link=$1 members
	bmcmgr_rf_collect "$link" || return $?
	members=$(printf '%s' "$response" | jq -ec '.Members|select(type=="array" and length<=256)') || return 11
	bmcmgr_hw_resolve "$members"
}

bmcmgr_hw_resolve() {
	local members=$1 rows_json='' item child
	while IFS= read -r item; do
		child=$(printf '%s' "$item" | jq -r '.["@odata.id"] // empty') || return 11
		if [[ $child ]]; then
			bmcmgr_rf_get "$child" || return $?
			item=$response
		fi
		rows_json+="$item"$'\n'
		((${#rows_json} <= 4194304)) || return 11
	done < <(printf '%s' "$members" | jq -c '.[]')
	hw_rows=$(printf '%s' "$rows_json" | jq -cs '.') || return 11
}

bmcmgr_hw_read() {
	local group section link parent parent_id child children sections='' source=$response hw_rows='' parents combined codes=''
	local -a groups
	case $hw_module in
	media)
		bmcmgr_media_read
		return
		;;
	task)
		bmcmgr_task_read
		return
		;;
	firmware)
		bmcmgr_firmware_read
		return
		;;
	user)
		bmcmgr_user_read
		return
		;;
	boot)
		bmcmgr_boot_read
		return
		;;
	bios)
		bmcmgr_bios_read
		return
		;;
	network)
		bmcmgr_network_read
		return
		;;
	storage) groups=(Systems) ;;
	health)
		groups=(Systems Managers Chassis)
		if [[ $hw_action == media ]]; then groups=(Managers); fi
		if [[ $hw_action == storage ]]; then groups=(Systems); fi
		;;
	power | log | diag)
		bmcmgr_ops_read
		return
		;;
	system) groups=(Systems) ;;
	bmc) groups=(Managers) ;;
	sensor) groups=(Chassis) ;;
	inventory) groups=(Systems Managers Chassis) ;;
	esac
	for group in "${groups[@]}"; do
		link=$(printf '%s' "$source" | jq -r --arg k "$group" '.[$k]["@odata.id"] // empty') || return 11
		if [[ ! $link ]]; then
			[[ $hw_module == inventory || $hw_module == health ]] && continue
			return 6
		fi
		bmcmgr_hw_members "$link" || return $?
		parents=$hw_rows
		if [[ $group == Systems && ($hw_module == storage || ($hw_module == health && ($hw_action == overall || $hw_action == storage))) ]]; then
			bmcmgr_storage_read "$parents" || return $?
			if [[ $hw_module == storage ]]; then return 0; fi
			sections+="$response"$'\n'
			if [[ $hw_action == storage ]]; then continue; fi
		fi
		sections+=$(printf '%s' "$parents" | jq -c --arg k "$group" '{($k):.}')$'\n' || return 11
		case "$group:$hw_module:$hw_action" in
		Systems:inventory:*) codes='Processors Memory PCIeDevices' ;;
		Managers:health:overall | Managers:health:media) codes=VirtualMedia ;;
		Systems:health:*) codes='Processors Memory' ;;
		Chassis:health:*) codes=Sensors ;;
		Systems:system:cpu) codes=Processors ;;
		Systems:system:memory) codes=Memory ;;
		Systems:system:pcie) codes=PCIeDevices ;;
		Chassis:sensor:*) codes=Sensors ;;
		*) continue ;;
		esac
		for section in $codes; do
			combined=''
			while IFS= read -r parent; do
				parent_id=$(printf '%s' "$parent" | jq -er '.Id|strings') || return 11
				link=$(printf '%s' "$parent" | jq -r --arg k "$section" '.[$k]|objects|.["@odata.id"] // empty') || return 11
				if [[ $link ]]; then
					bmcmgr_hw_members "$link" || return $?
				elif [[ $section == PCIeDevices ]]; then
					children=$(printf '%s' "$parent" | jq -c '(.PCIeDevices // .Links.PCIeDevices // [])|arrays|.[:256][]|.["@odata.id"]') || return 11
					[[ $children ]] || continue
					hw_rows='[]'
					while IFS= read -r child; do
						link=$(printf '%s' "$child" | jq -er strings) || return 11
						bmcmgr_rf_get "$link" || return $?
						hw_rows=$(printf '%s\n%s' "$hw_rows" "$response" | jq -cs '.[0]+[.[1]]') || return 11
					done <<<"$children"
				else continue; fi
				combined+=$(printf '%s' "$hw_rows" | jq -c --arg p "$parent_id" 'map(. + {Parent:$p})')$'\n' || return 11
				((${#combined} <= 4194304)) || return 11
			done < <(printf '%s' "$parents" | jq -c '.[]')
			if [[ ! $combined && $hw_action == media ]]; then return 6; fi
			if [[ ! $combined && $hw_module != inventory && $hw_module != health ]]; then return 6; fi
			sections+=$(printf '%s' "$combined" | jq -cs --arg k "$section" '{($k):(add // [])}')$'\n' || return 11
		done
	done
	[[ $sections ]] || return 6
	response=$(printf '%s' "$sections" | jq -ces --arg module "$hw_module" --arg action "$hw_action" -f "$root/lib/modules/hardware.jq") || return 11
}

bmcmgr_hw_route() {
	local hw_module=$1 hw_action=$2 drive_id=''
	if [[ $1 == storage && $2 == drive && $# == 3 ]]; then
		[[ $3 =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}$ && ! $data_file ]] || return 2
		drive_id=$3
	else
		[[ $# == 2 && ! $data_file ]] || return 2
	fi
	case "$1 $2" in
	'storage list' | 'storage controller' | 'storage drive' | 'storage volume' | 'storage raid') ;;
	'system inventory')
		hw_module=inventory
		hw_action=list
		;;
	'system info' | 'system cpu' | 'system memory' | 'system pcie' | 'bmc info' | 'bmc status' | 'bmc version' | 'bmc time' | 'inventory list' | 'inventory refresh' | 'inventory export' | 'sensor list' | 'sensor temperature' | 'sensor voltage' | 'sensor current' | 'sensor fan' | 'sensor power' | 'sensor threshold') ;;
	*) return 2 ;;
	esac
	if [[ $hw_module == inventory && $device && $hw_action != refresh && ! $username ]]; then
		rf_data=$(bmcmgr_db_run cache "$device_id") || return $?
		if printf '%s' "$rf_data" | jq -e '.stale==false' >/dev/null; then
			command_id="$1 $2"
			return 0
		fi
	fi
	bmcmgr_rf_route redfish root || return $?
	command_id="$1 $2"
	if [[ $hw_module == inventory && $device && ! $username ]]; then
		rf_data=$(printf '%s' "$rf_data" | bmcmgr_db_run store "$device_id") || return $?
	fi
}
