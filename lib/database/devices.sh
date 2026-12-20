#!/usr/bin/env bash
bmcmgr_db_run() {
	local -a flags=()
	if [[ $mode == portable || $1 == guard-all ]]; then flags+=(--portable); fi
	if type -P python3 >/dev/null && [[ $OSTYPE == linux* ]]; then
		python3 -I "$root/helpers/devices.py" "$@" "${flags[@]}"
	elif type -P python >/dev/null; then
		python -I "$root/helpers/devices.py" "$@" "${flags[@]}"
	else return 6; fi
}

bmcmgr_device_resolve() {
	local record
	[[ ! $host$port && $1 =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$ ]] || return 2
	record=$(bmcmgr_db_run resolve "$1") || return $?
	host=$(printf '%s' "$record" | jq -er .host) || return 1
	port=$(printf '%s' "$record" | jq -er .port) || return 1
	device_id=$(printf '%s' "$record" | jq -er .device_id) || return 1
	if [[ ! $ca ]]; then ca=$(printf '%s' "$record" | jq -r '.ca_file // empty') || return 1; fi
}

bmcmgr_device_check_ref() {
	local preview='' command_id=unknown
	local -a rows=()
	bmcmgr_credential_route test "$ref"
}

bmcmgr_device_route() {
	local op=$1
	local -a params=()
	type -P jq >/dev/null || return 6
	case $op in
	ping)
		[[ $# == 2 && ! $preview$dev_opts ]] || return 2
		bmcmgr_device_resolve "$2" || return $?
		bmcmgr_rf_route diag redfish
		return
		;;
	list | info | export | remove | import) [[ ! $host$port$ca$ref$new_alias$clear_ref ]] || return 2 ;;
	add | edit)
		if [[ $ca ]]; then params+=(--ca-file "$ca"); fi
		if [[ $host ]]; then params+=(--host "$host"); fi
		if [[ $port ]]; then params+=(--port "$port"); fi
		if [[ $new_alias ]]; then params+=(--alias "$new_alias"); fi
		if [[ $clear_ref ]]; then params+=(--clear-credential); fi
		if [[ $ref ]]; then
			[[ ! $clear_ref ]] || return 2
			bmcmgr_device_check_ref || return $?
			params+=(--credential "$ref")
		fi
		;;
	*) return 2 ;;
	esac
	[[ $# -le 2 && $2 != -* ]] || return 2
	if [[ $preview ]]; then params+=(--dry-run); fi
	if [[ $confirmed ]]; then params+=(--yes); fi
	command_id="device $op"
	host=''
	rf_data=$(bmcmgr_db_run "$@" "${params[@]}") || return $?
	if [[ $op == export && $# == 1 && $output != json ]]; then
		printf '%s\n' "$rf_data"
		command_id=exported
	fi
}
