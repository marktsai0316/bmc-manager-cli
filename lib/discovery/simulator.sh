#!/usr/bin/env bash
bmcmgr_discovery_local() {
	local manifest=$1 records line results='' state code
	[[ -f $manifest && -r $manifest ]] || return 2
	type -P jq >/dev/null && type -P curl >/dev/null || return 6
	records=$(jq -ces 'select(length==1)|.[0] | select(type=="array" and length>0 and length<=32 and all(.[];
 .host=="127.0.0.1" and (.port|type=="number" and floor==. and .>=1 and .<=65535) and
 (.ca|type=="string" and length>0 and (test("[[:cntrl:]]")|not)))) | unique_by(.port)' <"$manifest" 2>/dev/null) || return 2
	host=127.0.0.1
	retry=0
	while IFS= read -r line; do
		port=$(printf '%s' "$line" | jq -r .port) || return 2
		ca=$(printf '%s' "$line" | jq -r .ca) || return 2
		[[ -f $ca && -r $ca ]] || return 2
		code=0
		bmcmgr_rf_route diag redfish || code=$?
		case $code in
		0) state=online ;;
		3) state=offline ;;
		7) state=timeout ;;
		10) state=untrusted ;;
		12) return 12 ;;
		*) state=unknown ;;
		esac
		results+="{\"host\":\"127.0.0.1\",\"port\":$port,\"status\":\"$state\"}"$'\n'
	done < <(printf '%s' "$records" | jq -c '.[]')
	command_id=discover
	rf_data=$(printf '%s' "$results" | jq -cs '{candidates:.}') || return 1
	if [[ $save ]]; then
		rf_data=$(printf '%s\n%s' "$records" "$rf_data" | jq -ces '(.[1].candidates | map(select(.status=="online").port)) as $ports | .[0] | map(select(.port as $p | $ports|index($p)!=null)) | select(length>0)') || return 11
		local proposal answer
		code=0
		proposal=$(printf '{"nodes":%s}' "$rf_data" | bmcmgr_db_run save-sim) || code=$?
		if [[ $code == 12 ]]; then
			printf 'Manual devices need new CA paths. Existing aliases will be kept.\n' >&2
			printf '%s' "$proposal" | jq -er '.approved[] | [.alias, "127.0.0.1", .port, (.previous // "(none)"), "->", .ca] | @tsv' >&2 || return 12
			if [[ ! -t 0 || ! -t 2 ]]; then
				printf 'Run interactively to approve the CA changes. Nothing saved.\n' >&2
				return 12
			fi
			printf 'Type yes to save this batch, or press Enter to cancel: ' >&2
			IFS= read -r answer && [[ $answer == yes ]] || return 12
			proposal=$(printf '%s' "$proposal" | bmcmgr_db_run save-sim) || return $?
		elif ((code)); then
			return "$code"
		fi
		rf_data=$proposal
	fi
}
