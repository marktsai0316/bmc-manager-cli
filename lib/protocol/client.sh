#!/usr/bin/env bash
bmcmgr_rf_collect() {
	local url=$1 next='' collected='' visited=$'\n' count=0
	while :; do
		bmcmgr_rf_uri "$url" || return 11
		url=$safe_uri
		[[ $visited != *$'\n'"$url"$'\n'* ]] && ((count < 32)) || return 11
		visited+="$url"$'\n'
		count=$((count + 1))
		bmcmgr_rf_get "$url" || return $?
		response=$(printf '%s\n%s\n' "$response" "$headers" | jq -cs '.[0] + (if .[1].etag[0] then {"@odata.etag":.[1].etag[0]} else {} end)') || return 11
		if [[ $collected ]]; then
			collected=$(printf '%s\n%s\n' "$collected" "$response" | jq -ecs 'select(all(.[]; .Members|type=="array"))|.[0]+{Members:(.[0].Members+.[1].Members)}') || return 11
		else collected=$response; fi
		((${#collected} <= 4194304)) || return 11
		next=$(printf '%s' "$response" | jq -er 'if has("Members@odata.nextLink") then .["Members@odata.nextLink"]|strings else "" end') || return 11
		[[ $next ]] || break
		url=$next
	done
	response=$(printf '%s' "$collected" | jq -c 'del(.["Members@odata.nextLink"])') || return 11
}

bmcmgr_rf_write() {
	local current='' allow='' tag='' answer monitor step=0
	if [[ $method != POST ]]; then
		bmcmgr_rf_get "$uri" || return $?
		tag=$(printf '%s\n%s\n' "$headers" "$response" | jq -rs '.[0].etag[0] // .[1]["@odata.etag"] // ""') || return 11
		[[ $tag =~ ^(W/)?\"[0-9A-Za-z._:-]+\"$ ]] || return 11
		if [[ $hw_module == network || $hw_module == bios || $hw_module == boot ]]; then
			printf '%s' "$headers" | jq -e '.allow|join(",")|split(",")|map(gsub(" ";""))|index("PATCH")!=null' >/dev/null || return 6
		fi
		if [[ $hw_module == task ]]; then
			bmcmgr_task_validate || return $?
		fi
		if [[ $hw_module == boot ]]; then
			bmcmgr_boot_validate || return $?
		fi
		if [[ $hw_module == network ]]; then
			printf '%s\n%s\n' "$response" "$payload" | jq -es '.[0] as $doc | .[1] | all(paths(scalars); . as $p | ($doc|getpath($p))!=null)' >/dev/null || return 6
		fi
		if [[ $method == PUT ]]; then
			allow=$(printf '%s' "$headers" | jq -er '.allow|join(",")|split(",")|map(gsub(" ";""))|index("PUT")') || return 6
			[[ $allow ]] || return 6
		fi
	fi
	printf 'Target %s %s%s (%d bytes)\n' "$method" "$origin" "${uri%%\?*}" "${#payload}" >&3
	if [[ $preview ]]; then
		response='{"Status":"preview"}'
		return 0
	fi
	printf 'Confirm by typing %s: ' "$host" >&3
	IFS= read -r answer && [[ $answer == "$host" ]] || return 12
	bmcmgr_rf_request "$method" "$uri" "$payload" "$tag" || return $?
	if [[ $status == 202 ]]; then
		monitor=$(printf '%s' "$headers" | jq -er '.location[0] | strings') || return 11
		bmcmgr_rf_uri "$monitor" || return 11
		while ((step < 10)); do
			current=$(printf '%s' "$headers" | jq -r '.["retry-after"][0] // "2"')
			[[ $current =~ ^[0-9]{1,2}$ ]] && ((10#$current <= 30)) || return 7
			sleep "$((10#$current))" || return 12
			bmcmgr_rf_get "$monitor" || return $?
			[[ $status == 202 ]] || break
			step=$((step + 1))
		done
		[[ $status != 202 ]] || return 7
	fi
}

bmcmgr_rf_execute() (
	set +a
	unset new_secret repeat_secret user_payload rf_password auth_header session_path headers response body login combined token basic
	unset SSLKEYLOGFILE
	local safe_uri='' status='' renewed='' basic=''
	trap 'trap - INT TERM; bmcmgr_rf_logout' EXIT
	trap 'exit 12' INT TERM
	if [[ $hw_module == media && ($hw_action == insert || $hw_action == eject) && $username ]]; then
		bmcmgr_rf_get /redfish/v1/ || exit $?
		bmcmgr_media_simulator || exit 6
	fi
	if [[ $fw_wait && $username ]]; then
		bmcmgr_rf_get /redfish/v1/ || exit $?
		bmcmgr_firmware_simulator || exit 6
	fi
	if [[ $hw_module == user && $hw_action != list ]]; then
		bmcmgr_rf_get /redfish/v1/ || exit $?
		bmcmgr_user_simulator || exit 6
		if [[ $username ]]; then
			bmcmgr_rf_get /redfish/v1/AccountService || exit $?
			if ! printf '%s' "$response" | jq -e '.Oem.Bmcmgr.Managed==true' >/dev/null; then
				printf 'bmcmgr: start the simulator with --admin-prompt.\n' >&3
				exit 6
			fi
		fi
	fi
	if [[ $username ]]; then
		if [[ $stdin_password ]]; then
			[[ ! -t 0 ]] || exit 9
			IFS= read -r rf_password || [[ $rf_password ]] || exit 9
		else
			[[ -t 0 && -t 3 ]] || exit 9
			printf 'Password: ' >&3
			IFS= read -rs rf_password || exit 9
			printf '\n' >&3
		fi
		[[ $rf_password && $rf_password != *$'\r'* ]] || exit 9
		if [[ $auth == basic ]]; then
			basic=$(builtin printf '%s:%s' "$username" "$rf_password" | jq -Rrs '@base64') || exit 9
			auth_header="Authorization: Basic $basic"
		else
			bmcmgr_rf_login || exit $?
		fi
	fi
	if [[ $method == GET ]]; then
		bmcmgr_rf_collect "$uri" || exit $?
	else
		bmcmgr_rf_write || exit $?
	fi
	if [[ $hw_module ]]; then
		bmcmgr_hw_read || exit $?
	elif [[ $command_id == 'diag redfish' ]]; then
		response=$(printf '%s' "$response" | jq -ec 'select(.RedfishVersion|type=="string") | {RedfishVersion,Status:"ok"}') || exit 11
	fi
	# 使用管線傳遞比對值，絕不讓密碼或 HTTP 認證標頭進入 argv。
	builtin printf '%s\n%s\n%s\n%s\n' "$rf_password" "${auth_header#*: }" "${auth_header##* }" "$response" |
		jq -Rsc 'split("\n") as $lines | ($lines[0:3]|map(select(length>0))) as $secrets |
    ($lines[3:]|join("\n")|fromjson) |
    walk(if type=="object" then with_entries(select(.key as $k | (($k|test("password|passphrase|secret|token|authorization|cookie|privatekey|credential";"i")) or any($secrets[]; . as $s | $k|contains($s))) | not)) else . end) |
    walk(if type=="string" then . as $v | if any($secrets[]; . as $s | $v|contains($s)) then "[redacted]" else . end else . end)' || exit 11
)

bmcmgr_rf_route() {
	local LC_ALL=C method uri=/redfish/v1/ origin payload='' rc=0 safe_uri=''
	local label='^[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?$' part
	local -a parts
	[[ $host && ${#host} -le 253 && $host != *. && $host != *..* && $host != *[[:space:]]* ]] || return 2
	if [[ $host == *:* ]]; then
		[[ $host =~ ^[0-9a-fA-F:]+$ ]] || return 2
		host="[$host]"
	else
		IFS=. read -ra parts <<<"$host"
		for part in "${parts[@]}"; do [[ $part =~ $label ]] || return 2; done
	fi
	port=${port:-443}
	timeout=${timeout:-30}
	retry=${retry:-2}
	[[ $port =~ ^[1-9][0-9]{0,4}$ ]] && ((port <= 65535 && retry <= 5)) || return 2
	[[ ! $ca || (-f $ca && -r $ca) ]] || return 2
	[[ ! $auth || $auth == basic || $auth == session ]] || return 2
	[[ $username || (! $auth && ! $stdin_password) ]] || return 2
	[[ $username != *:* && $username != *[[:cntrl:]]* ]] || return 2
	origin="https://$host:$port"
	case "$1 $2" in
	'redfish root' | 'diag redfish')
		[[ $# == 2 ]] || return 2
		method=GET
		;;
	'redfish get' | 'redfish post' | 'redfish patch' | 'redfish put' | 'redfish delete')
		[[ $# == 3 && $3 == /redfish/v1/* ]] || return 2
		uri=$3 method=${2^^}
		bmcmgr_rf_uri "$uri" || return 2
		;;
	*) return 2 ;;
	esac
	command_id="$1 $2"
	if [[ $method == GET ]]; then
		[[ (! $preview || $hw_module == power || $hw_module == log || $hw_module == network || $hw_module == bios || $hw_module == boot || $hw_module == user || $hw_module == firmware || $hw_module == task || $hw_module == media) && ! $data_file ]] || return 2
	else
		[[ $username && ! $stdin_password ]] || return 2
		[[ $method != DELETE || ! $data_file ]] || return 2
		[[ $preview || (-t 0 && -t 2) ]] || return 9
	fi
	type -P curl >/dev/null && type -P jq >/dev/null || return 6
	if [[ $method == POST || $method == PUT || $method == PATCH ]]; then
		[[ -f $data_file && -r $data_file ]] || return 2
		payload=$(head -c 1048577 <"$data_file") || return 2
		((${#payload} <= 1048576)) || return 2
		payload=$(printf '%s' "$payload" | jq -ces 'select(length==1 and (.[0]|type=="object"))|.[0]' 2>/dev/null) || return 2
	fi
	rf_data=$(bmcmgr_rf_execute 3>&2 2>/dev/null) || rc=$?
	if [[ $method != GET ]]; then
		printf 'time=%(%FT%T%z)T actor=%s correlation=%s target=%s command=%s preview=%s exit=%s\n' -1 "$UID" "$BASHPID-$RANDOM" "$origin" "$method" "${preview:-0}" "$rc" >&2
	fi
	return "$rc"
}
