#!/usr/bin/env bash
bmcmgr_media_route() {
	local rc=0 media_python=python
	[[ $# == 2 && ! $data_file$count$severity$since$interval ]] || return 2
	case $hw_action in
	list | status) [[ ! $preview ]] || return 2 ;;
	insert | eject)
		[[ ! $stdin_password && (! $preview || ! $username$auth) ]] || return 2
		[[ $host == 127.0.0.1 ]] || return 6
		if [[ $hw_action == insert ]]; then
			if [[ $OSTYPE == linux* ]]; then media_python=python3; fi
			type -P "$media_python" >/dev/null || return 6
			builtin printf '%s' "$media_url" | "$media_python" -I "$root/simulator/media.py" || return 2
		fi
		;;
	*) return 2 ;;
	esac
	bmcmgr_rf_route redfish root || rc=$?
	[[ $command_id == 'redfish root' ]] || return "$rc"
	command_id="media $hw_action"
	if [[ $hw_action == insert || $hw_action == eject ]]; then
		printf 'time=%(%FT%T%z)T actor=%s correlation=%s command=media.%s target=127.0.0.1:%s preview=%s exit=%s\n' -1 "$UID" "$BASHPID-$RANDOM" "$hw_action" "$port" "${preview:-0}" "$rc" >&2
	fi
	return "$rc"
}

bmcmgr_media_simulator() {
	printf '%s' "$response" | jq -e '.Oem.Bmcmgr.Simulator==true and .RedfishVersion=="1.16.0"' >/dev/null
}

bmcmgr_media_read() {
	local link drive target tag answer payload='{}' expected=false rc=0
	if [[ $hw_action == insert || $hw_action == eject ]]; then bmcmgr_media_simulator || return 6; fi
	link=$(printf '%s' "$response" | jq -er '.Managers["@odata.id"]|strings') || return 6
	bmcmgr_hw_members "$link" || return $?
	link=$(printf '%s' "$hw_rows" | jq -er '[.[].VirtualMedia["@odata.id"]|strings]|select(length==1)|first') || return 6
	bmcmgr_hw_members "$link" || return $?
	if [[ $hw_action == list || $hw_action == status ]]; then
		response=$(printf '%s' "$hw_rows" | jq -c --arg op "$hw_action" '{Media:map({Id,MediaTypes,Inserted} + (if $op=="status" then {ImageName,WriteProtected,ConnectedVia,Health:.Status.Health} else {} end))}') || return 11
		return 0
	fi
	drive=$(printf '%s' "$hw_rows" | jq -er 'select(length==1)|.[0]["@odata.id"]|strings') || return 6
	[[ $drive == /redfish/v1/Managers/Controller/VirtualMedia/CD1 ]] || return 6
	bmcmgr_rf_get "$drive" || return $?
	if [[ $hw_action == insert ]]; then expected=true; fi
	printf '%s' "$response" | jq -e --argjson next "$expected" '.Inserted==($next|not)' >/dev/null || return 6
	target=$(printf '%s' "$response" | jq -er --arg key "#VirtualMedia.${hw_action^}Media" '.Actions[$key].target|strings') || return 6
	[[ $target == "$drive/Actions/VirtualMedia.${hw_action^}Media" ]] || return 6
	tag=$(printf '%s' "$headers" | jq -er '.etag[0]|strings') || return 6
	[[ $tag =~ ^\"media-[0-9]+\"$ ]] || return 6
	if [[ $preview ]]; then
		response=$(jq -nc --arg op "$hw_action" '{Status:"preview",Action:$op,Id:"CD1"}') || return 11
		return 0
	fi
	[[ -t 0 && -t 3 ]] || return 9
	printf 'Virtual CD1 on %s. Type %s: ' "$origin" "$hw_action" >&3
	IFS= read -r answer && [[ $answer == "$hw_action" ]] || return 12
	printf 'Confirm host 127.0.0.1: ' >&3
	IFS= read -r answer && [[ $answer == 127.0.0.1 ]] || return 12
	if [[ $media_url ]]; then
		payload=$(builtin printf '%s' "$media_url" | jq -Rsc '{Image:.,Inserted:true,WriteProtected:true}') || return 11
	fi
	bmcmgr_rf_request POST "$target" "$payload" "$tag" || rc=$?
	if ((rc)); then
		if [[ $rc == 3 || $rc == 7 ]]; then printf 'Outcome unknown. Check media status before retrying.\n' >&3; fi
		return "$rc"
	fi
	bmcmgr_rf_get "$drive" || return $?
	response=$(printf '%s' "$response" | jq -ec --argjson next "$expected" --arg name "${media_url##*/}" 'select(.Inserted==$next and (.ImageName//"")==$name)|{Id,Inserted,ImageName,WriteProtected}') || return 11
}
