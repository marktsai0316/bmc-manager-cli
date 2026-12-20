#!/usr/bin/env bash
bmcmgr_credential_backend() {
	local op=$1 id=$2
	case $provider in
	dpapi)
		local ps=/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe
		[[ -x $ps ]] || return 9
		"$ps" -NoLogo -NoProfile -NonInteractive -File "$root/helpers/dpapi.ps1" "$op" "${id:-unused}" 2>/dev/null
		;;
	secret-service)
		/usr/bin/python3 -I "$root/helpers/secret_service.py" "$op" "${id:-unused}" 2>/dev/null
		;;
	*) return 9 ;;
	esac
}

bmcmgr_credential_write() {
	local answer account
	# 在子程序讀取密碼，僅以匿名管線傳給平台 helper。
	[[ -t 0 && -t 2 ]] || return 9
	printf 'Confirm %s %s (%s) by typing the ID: ' "$op" "$id" "$provider" >&2
	IFS= read -r answer && [[ $answer == "$id" ]] || return 12
	if [[ $op == delete ]]; then
		bmcmgr_credential_backend delete "$id" </dev/null || return 9
		return 0
	fi
	printf 'Username: ' >&2
	IFS= read -r account && [[ -n $account ]] || return 9
	(
		set +a
		unset bmcmgr_pass
		printf 'Password: ' >&2
		IFS= read -rs bmcmgr_pass || exit 9
		printf '\n' >&2
		[[ -n $bmcmgr_pass ]] || exit 9
		builtin printf '%s\n%s\n' "$account" "$bmcmgr_pass"
	) | bmcmgr_credential_backend "$op" "$id" || return 9
}

bmcmgr_credential_route() {
	local LC_ALL=C provider op=$1 id=$2 result line count=0 code=0
	local pattern='^[a-z0-9][a-z0-9_-]{0,63}$'
	case $OSTYPE in
	msys* | cygwin*) provider=dpapi ;;
	linux*) provider=secret-service ;;
	*) return 6 ;;
	esac
	if [[ $mode == portable ]]; then provider=vault; fi
	case $op in
	provider)
		[[ $# == 2 && $id == list && ! $preview ]] || return 2
		command_id='credential provider list'
		rows=(provider "$provider")
		return 0
		;;
	list | status) [[ $# == 1 && ! $preview ]] || return 2 ;;
	add | edit | delete | test)
		[[ $# == 2 && $id =~ $pattern ]] || return 2
		[[ $op != test || ! $preview ]] || return 2
		;;
	*) return 2 ;;
	esac
	command_id="credential $op"
	if [[ $op == edit || $op == delete ]]; then bmcmgr_db_run guard "$id" || return $?; fi
	if [[ $mode == portable ]]; then
		bmcmgr_vault_route "$@"
		return
	fi
	rows=(provider "$provider")
	case $op in
	add | edit | delete)
		if ! bmcmgr_credential_backend "check-$op" "$id" </dev/null; then
			code=9
		elif [[ $preview ]]; then
			rows+=(credential_id "$id" status preview)
		else
			bmcmgr_credential_write || code=$?
			rows+=(credential_id "$id" status ok)
		fi
		printf 'time=%(%FT%T%z)T actor=%s correlation=%s target=%s command=%s preview=%s exit=%s\n' -1 "$UID" "$BASHPID-$RANDOM" "$id" "$op" "${preview:-0}" "$code" >&2
		return "$code"
		;;
	list)
		result=$(bmcmgr_credential_backend list '' </dev/null) || return 9
		while IFS= read -r line; do
			line=${line%$'\r'}
			[[ -n $line ]] || continue
			[[ $line =~ $pattern ]] || return 9
			count=$((count + 1))
			rows+=("id_$count" "$line")
		done <<<"$result"
		rows+=(count "$count")
		;;
	status | test)
		bmcmgr_credential_backend "$op" "$id" </dev/null || return 9
		rows+=(status ok)
		;;
	esac
}
