#!/usr/bin/env bash
bmcmgr_config_load() {
	local values file_output file_timeout file_retry
	bmcmgr_platform_config || return 1
	if [[ -e $config_file || -L $config_file ]]; then
		[[ -f $config_file && -r $config_file ]] || return 1
		type -P jq >/dev/null || return 6
		values=$(jq -ers -f "$root/lib/core/config.jq" <"$config_file" 2>/dev/null) || return 1
		read -r file_output file_timeout file_retry <<<"$values"
	fi
	output=${output:-${file_output:-table}}
	timeout=${timeout:-${file_timeout:-30}}
	retry=${retry:-${file_retry:-2}}
}

bmcmgr_config_show() {
	local key
	rows=()
	for key in mode output timeout retry; do
		if [[ -z $1 || $1 == "$key" ]]; then
			rows+=("$key" "${!key}")
		fi
	done
	((${#rows[@]})) || return 2
}
