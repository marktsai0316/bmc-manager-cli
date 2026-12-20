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
}
