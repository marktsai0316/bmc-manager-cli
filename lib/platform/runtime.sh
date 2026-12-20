#!/usr/bin/env bash
bmcmgr_platform_config() {
	if [[ $mode == portable ]]; then
		config_file=$root/configs/config.json
	elif [[ $OSTYPE == msys* || $OSTYPE == cygwin* ]]; then
		[[ -n $LOCALAPPDATA ]] || return 1
		config_file=$LOCALAPPDATA/bmcmgr/config.json
	else
		config_file=${XDG_CONFIG_HOME:-$HOME/.config}/bmcmgr/config.json
		[[ $config_file == /* ]] || return 1
	fi
}

bmcmgr_platform_check() {
	local tool
	for tool in bash curl jq sqlite3 dirname ipmitool ssh; do
		if type -P "$tool" >/dev/null; then
			rows+=("$tool" available)
		else
			rows+=("$tool" missing)
		fi
	done
}
