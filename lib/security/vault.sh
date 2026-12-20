#!/usr/bin/env bash
# 密碼只在子程序讀取並經匿名管線傳給 helper。
bmcmgr_vault_input() (
	set +a
	unset master extra account password
	[[ $op != status ]] || exit 0
	[[ $op != init || ! $preview ]] || exit 0
	if [[ $op != restore || $state == locked ]]; then
		printf 'Master password: ' >&2
		IFS= read -rs master || exit 9
		printf '\n' >&2
		[[ -n $master ]] || exit 9
	fi
	if [[ $op == restore || $op == init ]]; then
		if [[ $op == restore ]]; then
			printf 'Backup master password: ' >&2
		else
			printf 'Repeat master password: ' >&2
		fi
		IFS= read -rs extra || exit 9
		printf '\n' >&2
		[[ -n $extra ]] || exit 9
	elif [[ ! $preview && ($op == add || $op == edit) ]]; then
		printf 'Username: ' >&2
		IFS= read -r account && [[ -n $account ]] || exit 9
		printf 'Password: ' >&2
		IFS= read -rs password || exit 9
		printf '\n' >&2
		[[ -n $password ]] || exit 9
	fi
	if [[ -n $master ]]; then builtin printf '%s\n' "$master"; fi
	if [[ -n $extra ]]; then builtin printf '%s\n' "$extra"; fi
	if [[ -n $account ]]; then builtin printf '%s\n%s\n' "$account" "$password"; fi
)

bmcmgr_vault_run() {
	local helper="$root/helpers/bmcmgr-vault" state result answer line count=0
	case $OSTYPE in
	msys* | cygwin*) helper+=.exe ;;
	linux*) ;;
	*) return 6 ;;
	esac
	[[ -x $helper ]] || return 6
	state=$("$helper" status default 0 </dev/null) || return 9
	state=${state%$'\r'}
	[[ $state == missing || $state == locked ]] || return 9
	rows=(provider vault)
	if [[ $op == status ]]; then
		rows+=(status "$state")
		return 0
	fi
	if [[ $op == init ]]; then
		[[ $state == missing ]] || return 9
	elif [[ $op != restore && $state != locked ]]; then
		return 9
	fi
	if [[ $op != init || ! $preview ]]; then
		[[ -t 0 && -t 2 ]] || return 9
	fi
	if [[ ! $preview && $op != list && $op != test ]]; then
		if [[ $op == restore && $state == locked ]]; then
			printf 'Restore replaces all current vault entries.\n' >&2
		fi
		printf 'Confirm vault %s (%s) by typing %s: ' "$op" "$id" "$id" >&2
		IFS= read -r answer && [[ $answer == "$id" ]] || return 12
	fi
	result=$(bmcmgr_vault_input | "$helper" "$op" "$id" "${preview:-0}") || return 9
	if [[ $op == list ]]; then
		while IFS= read -r line; do
			line=${line%$'\r'}
			[[ -n $line ]] || continue
			[[ $line =~ ^[a-z0-9][a-z0-9_-]{0,63}$ ]] || return 9
			count=$((count + 1))
			rows+=("id_$count" "$line")
		done <<<"$result"
		rows+=(count "$count")
	else
		result=${result%$'\r'}
		case $result in
		restored | backed-up | ok | preview) rows+=(status "$result") ;;
		*) return 9 ;;
		esac
	fi
}

bmcmgr_vault_route() {
	local LC_ALL=C op=$1 id=${2-default} code=0
	case $op in
	init) [[ $# == 1 ]] || return 2 ;;
	status) [[ $# == 1 && ! $preview ]] || return 2 ;;
	backup | restore) [[ $# -le 2 && $id =~ ^[a-z0-9][a-z0-9_-]{0,63}$ ]] || return 2 ;;
	add | edit | delete | test | list) [[ $command_id == "credential $op" ]] || return 2 ;;
	unlock | lock | change-password) return 6 ;;
	*) return 2 ;;
	esac
	if [[ $command_id == unknown ]]; then command_id="vault $op"; fi
	if [[ $op == restore ]]; then
		bmcmgr_db_run guard-all || return $?
	fi
	bmcmgr_vault_run || code=$?
	case $op in
	status | list | test) ;;
	*) printf 'time=%(%FT%T%z)T actor=%s correlation=%s target=vault/%s command=%s preview=%s exit=%s\n' -1 "$UID" "$BASHPID-$RANDOM" "$id" "$op" "${preview:-0}" "$code" >&2 ;;
	esac
	return "$code"
}
