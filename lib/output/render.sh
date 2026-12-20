#!/usr/bin/env bash
bmcmgr_output_render() {
	local code=$1 message=$2 i data='{' sep='' status=ok error=null
	if ((code)); then
		bmcmgr_logger_error "$message"
		status=error
		error="\"$message\""
	fi
	if [[ $command_id == exported ]]; then return "$code"; fi
	if [[ $command_id != 'diag dependencies' && ($command_id == redfish\ * || $command_id == 'diag redfish' || $command_id == device\ * || $command_id == discover || $command_id =~ ^(inventory|system|sensor|bmc|health|power|log|network|bios|boot|storage|user|firmware|task|media|diag)\ ) ]]; then
		if ((code)) && [[ ! $task_result ]]; then rf_data=null; fi
		if [[ ($command_id == 'inventory export' || $command_id == 'log export') && $code == 0 ]]; then
			printf '%s\n' "$rf_data"
			return 0
		fi
		if [[ $output == json ]]; then
			printf '{"schema_version":1,"command":"%s","results":[{"device_id":null,"host":"%s","status":"%s","data":%s,"error":%s}],"summary":{"total":1,"success":%d,"failed":%d}}\n' "$command_id" "$host" "$status" "${rf_data:-null}" "$error" "$((code == 0))" "$((code != 0))"
		elif ((code == 0)) || [[ $task_result ]]; then
			if [[ $command_id =~ ^(inventory|system|sensor|bmc|health|power|log|network|bios|boot|storage|user|firmware|task|media|diag)\  || $command_id == discover ]]; then
				printf '%s' "$rf_data" | jq -r 'to_entries[] | .key as $name | .value | if type=="array" then $name, (if length==0 then "(empty)" else (.[0]|keys_unsorted|@tsv), (.[] | map(if .==null then "-" else tostring end)|@tsv) end) else ([$name,tostring]|@tsv) end'
				return "$code"
			fi
			printf '%s' "$rf_data" | jq -r 'if .devices|type=="array" then (["Alias","Host","Port","Protocol","Credential"],(.devices[]|[.alias,.host,.port,.protocol,.credential_id]))|@tsv elif .candidates|type=="array" then (["Host","Port","Status"],(.candidates[]|[.host,.port,.status]))|@tsv else to_entries[] | [.key, (.value | tostring)] | @tsv end'
		fi
		return "$code"
	fi
	if [[ $output == json ]]; then
		# 僅接受固定鍵名、枚舉、版本號及已驗證的數字。
		for ((i = 0; i < ${#rows[@]}; i += 2)); do
			data+="$sep\"${rows[i]}\":\"${rows[i + 1]}\""
			sep=,
		done
		data+='}'
		((code)) && data=null
		printf '{"schema_version":1,"command":"%s","results":[{"device_id":null,"host":null,"status":"%s","data":%s,"error":%s}],"summary":{"total":1,"success":%d,"failed":%d}}\n' "$command_id" "$status" "$data" "$error" "$((code == 0))" "$((code != 0))"
	elif ((code == 0)); then
		case $command_id in
		version | help) printf '%s\n' "${rows[1]}" ;;
		'config get') printf '%s\n' "${rows[1]}" ;;
		*) printf '%-16s %s\n' "${rows[@]}" ;;
		esac
	fi
	return "$code"
}
