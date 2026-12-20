#!/usr/bin/env bash
bmcmgr_user_route() {
	local account=$3 role=$4 rc=0 LC_ALL=C
	[[ ! $data_file$interval$count$severity$since ]] || return 2
	case $hw_action in
	list) [[ $# == 2 && ! $preview ]] || return 2 ;;
	add | role) [[ $# == 4 && ($role == Administrator || $role == Operator || $role == ReadOnly) ]] || return 2 ;;
	delete | disable | enable | password) [[ $# == 3 ]] || return 2 ;;
	*) return 2 ;;
	esac
	if [[ $hw_action != list ]]; then
		[[ $account =~ ^[A-Za-z][A-Za-z0-9_-]{0,31}$ && ! $stdin_password ]] || return 2
		[[ ! $username || $username =~ ^[A-Za-z][A-Za-z0-9_-]{0,31}$ ]] || return 2
		[[ $host == 127.0.0.1 ]] || return 6
		if [[ ! $preview && ! $username ]]; then
			printf 'bmcmgr: use --admin-prompt on the simulator and -u ADMIN for account changes.\n' >&2
			rc=4
		fi
	fi
	if ((rc == 0)); then bmcmgr_rf_route redfish root || rc=$?; fi
	command_id="user $hw_action"
	if [[ $hw_action != list ]]; then
		printf 'time=%(%FT%T%z)T actor=%s correlation=%s command=user.%s target=127.0.0.1:%s account=%s role=%s preview=%s exit=%s\n' -1 "${username:-anonymous}" "$BASHPID-$RANDOM" "$hw_action" "${port:-443}" "$account" "${role:--}" "${preview:-0}" "$rc" >&2
	fi
	return "$rc"
}

bmcmgr_user_simulator() {
	printf '%s' "$response" | jq -e '.RedfishVersion=="1.16.0" and .Oem.Bmcmgr.Simulator==true and .AccountService["@odata.id"]=="/redfish/v1/AccountService"' >/dev/null
}

bmcmgr_user_read() {
	local link collection service hw_rows
	if [[ $hw_action != list ]]; then bmcmgr_user_simulator || return 6; fi
	link=$(printf '%s' "$response" | jq -er '.AccountService["@odata.id"]|strings') || return 6
	bmcmgr_rf_get "$link" || return $?
	service=$response
	collection=$(printf '%s' "$service" | jq -er '.Accounts["@odata.id"]|strings') || return 6
	if [[ $hw_action != list ]]; then
		[[ $collection == /redfish/v1/AccountService/Accounts ]] || return 6
		printf '%s' "$service" | jq -e --arg role "$role" '.ServiceEnabled==true and ($role=="" or (.Oem.Bmcmgr.Roles|arrays|index($role)!=null))' >/dev/null || return 6
	fi
	bmcmgr_hw_members "$collection" || return $?
	if [[ $hw_action == list ]]; then
		response=$(printf '%s' "$hw_rows" | jq -c '{Accounts:map({Id,UserName,RoleId,Enabled})}') || return 11
		return 0
	fi
	bmcmgr_user_change
}

bmcmgr_user_change() {
	local uri=$collection verb=PATCH tag answer state=preview user_payload='' target
	if [[ $username ]]; then
		printf '%s' "$hw_rows" | jq -e --arg u "$username" 'any(.[]; .UserName==$u and .Enabled==true and .RoleId=="Administrator")' >/dev/null || return 5
	fi
	target=$(printf '%s' "$hw_rows" | jq -ec --arg u "$account" 'map(select(.UserName==$u))|select(length<=1)|.[0] // {}') || return 11
	if [[ $hw_action == add ]]; then
		[[ $target == '{}' ]] || return 2
		verb=POST
	else
		uri=$(printf '%s' "$target" | jq -er '.["@odata.id"]|strings') || return 2
		[[ $uri =~ ^/redfish/v1/AccountService/Accounts/[1-9][0-9]*$ ]] || return 11
		if [[ $hw_action == delete || $hw_action == disable || ($hw_action == role && $role != Administrator) ]]; then
			[[ $account != "$username" ]] || return 5
			printf '%s' "$hw_rows" | jq -e --arg u "$account" 'any(.[]; .UserName!=$u and .Enabled==true and .RoleId=="Administrator")' >/dev/null || return 5
		fi
		case $hw_action in
		delete) verb=DELETE ;;
		disable) user_payload='{"Enabled":false}' ;;
		enable) user_payload='{"Enabled":true}' ;;
		role) user_payload="{\"RoleId\":\"$role\"}" ;;
		esac
	fi
	bmcmgr_rf_get "$uri" || return $?
	if [[ $verb != POST ]]; then
		printf '%s' "$response" | jq -e --arg u "$account" '.UserName==$u' >/dev/null || return 11
	fi
	tag=$(printf '%s' "$headers" | jq -er --arg v "$verb" 'select(.allow|join(",")|split(",")|map(gsub(" ";""))|index($v)!=null)|.etag[0]|strings') || return 6
	[[ $tag =~ ^\"accounts-[0-9]+\"$ ]] || return 11
	if [[ ! $preview ]]; then
		[[ -t 0 && -t 3 ]] || return 9
		printf 'Confirm %s account %s role %s on %s. Type %s: ' "$hw_action" "$account" "${role:--}" "$origin" "$account" >&3
		IFS= read -r answer && [[ $answer == "$account" ]] || return 12
		printf 'Confirm by typing %s: ' "$host" >&3
		IFS= read -r answer && [[ $answer == "$host" ]] || return 12
		if [[ $hw_action == add || $hw_action == password ]]; then
			bmcmgr_user_secret || return $?
		fi
		bmcmgr_rf_request "$verb" "$uri" "$user_payload" "$tag" || {
			local failure=$?
			if [[ $failure == 3 || $failure == 7 ]]; then
				printf 'Account change outcome unknown. Verify state before retrying.\n' >&3
			fi
			return "$failure"
		}
		[[ $status == 204 || ($verb == POST && $status == 201) ]] || return 11
		state=accepted
	fi
	response=$(jq -nc --arg action "$hw_action" --arg name "$account" --arg role "$role" --arg state "$state" '{Status:$state,Action:$action,UserName:$name} + (if $role=="" then {} else {RoleId:$role} end)') || return 11
}

bmcmgr_user_secret() {
	local new_secret repeat_secret
	printf 'New test password (12-128 printable ASCII): ' >&3
	IFS= read -rs new_secret || return 12
	printf '\nRepeat new password: ' >&3
	IFS= read -rs repeat_secret || return 12
	printf '\n' >&3
	[[ $new_secret == "$repeat_secret" && $new_secret =~ ^[[:print:]]{12,128}$ && $new_secret == *[![:space:]]* ]] || return 2
	user_payload=$(builtin printf '%s' "$new_secret" | jq -Rsc --arg op "$hw_action" --arg u "$account" --arg r "$role" '
		{Password:.} + (if $op=="add" then {UserName:$u,RoleId:$r} else {} end)') || return 11
}
