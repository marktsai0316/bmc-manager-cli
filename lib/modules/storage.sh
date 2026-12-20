#!/usr/bin/env bash
# 控制器可能是集合或內嵌陣列。硬碟通常是連結陣列，磁碟區則是集合。
bmcmgr_storage_read() {
	local systems=$1 hw_rows links link units unit id section node records='' keys
	case $hw_action in
	controller) keys=Controllers ;;
	drive) keys=Drives ;;
	volume | raid) keys=Volumes ;;
	*) keys='Controllers Drives Volumes' ;;
	esac
	links=$(printf '%s' "$systems" | jq -ec 'map(.Storage["@odata.id"] // null) | select(length<=32)') || return 11
	while IFS= read -r link; do
		if [[ $link == null ]]; then
			if [[ $hw_module == health ]]; then records+='{"Units":[{}]}'$'\n'; fi
			continue
		fi
		link=$(printf '%s' "$link" | jq -er strings) || return 11
		bmcmgr_hw_members "$link" || return $?
		units=$hw_rows
		records+="{\"Units\":$units}"$'\n'
		while IFS= read -r unit; do
			id=$(printf '%s' "$unit" | jq -er '.Id|strings') || return 11
			for section in $keys; do
				node=$(printf '%s' "$unit" | jq -c --arg k "$section" 'if $k=="Controllers" then .Controllers // .StorageControllers else .[$k] end') || return 11
				case $node in
				null) continue ;;
				\[*)
					printf '%s' "$node" | jq -e 'length<=256 and all(.[];type=="object")' >/dev/null || return 11
					bmcmgr_hw_resolve "$node" || return $?
					;;
				*)
					link=$(printf '%s' "$node" | jq -er '.["@odata.id"]|strings') || return 11
					bmcmgr_hw_members "$link" || return $?
					;;
				esac
				records+=$(printf '%s' "$hw_rows" | jq -c --arg k "$section" --arg parent "$id" '{($k):map(.+{StorageId:$parent})}')$'\n' || return 11
				((${#records} <= 4194304)) || return 11
			done
		done < <(printf '%s' "$units" | jq -c '.[]')
	done < <(printf '%s' "$links" | jq -c '.[]')
	[[ $records || $hw_module == health ]] || return 6
	response=$(printf '%s' "$records" | jq -esc --arg action "$hw_action" --arg drive "${drive_id:-}" -f "$root/lib/modules/storage.jq") || return 6
}
