#!/usr/bin/env bash
# 所有遠端 URI 均須留在目前的 Redfish 來源，拒絕編碼後的路徑分隔符號。
bmcmgr_rf_uri() {
	local link=$1 pattern='^/redfish/v1/([a-zA-Z0-9._~:@+-]+/)*[a-zA-Z0-9._~:@+-]*(\?[a-zA-Z0-9_.$=&%+~-]+)?$'
	if [[ $link == "$origin/"* ]]; then link=${link#"$origin"}; fi
	if [[ $port == 443 && $link == "https://$host/"* ]]; then link=${link#"https://$host"}; fi
	[[ $link =~ $pattern && ! $link =~ /\.\.?(/|\?|$) ]] || return 11
	safe_uri=$link
}

bmcmgr_rf_curl_input() {
	if [[ $auth_header ]]; then
		printf 'header = "%s"\n' "$auth_header"
	fi
	if [[ $match ]]; then
		printf 'header = "If-Match: %s"\n' "${match//\"/\\\"}"
	fi
	if [[ $body ]]; then
		builtin printf '%s' "$body" | jq -Rrs '"data-raw = " + @json' || return 11
	fi
	# 避免工作階段路徑和查詢參數出現在程序列表。
	builtin printf 'url = "%s%s"\n' "$origin" "$safe_uri"
}

bmcmgr_rf_request() {
	local method=$1 path=$2 body=$3 match=$4 combined meta rc attempt=0 delay
	local -a opts=()
	bmcmgr_rf_uri "$path" || return 11
	[[ ! $ca ]] || opts+=(--cacert "$ca")
	[[ ! $body ]] || opts+=(-H 'Content-Type: application/json' -H 'Expect:')
	while :; do
		combined=$(bmcmgr_rf_curl_input | curl -q -s --proto '=https' --noproxy '*' --globoff --http1.1 --connect-timeout 5 --max-time "$timeout" --max-filesize 4194304 -H 'Accept: application/json' "${opts[@]}" -X "$method" --config - --write-out $'\nRF-META:%{http_code}%{header_json}' | head -c 4456448)
		rc=$?
		case $rc in
		0) ;;
		28) return 7 ;;
		35 | 51 | 53 | 54 | 58 | 59 | 60 | 64 | 66 | 77 | 80 | 82 | 83 | 90 | 91 | 98) return 10 ;;
		63 | 23) return 11 ;;
		*) return 3 ;;
		esac
		meta=${combined##*$'\nRF-META:'}
		status=${meta:0:3}
		headers=${meta:3}
		response=${combined%$'\nRF-META:'*}
		[[ $status =~ ^[0-9]{3}$ ]] && printf '%s' "$headers" | jq -e 'type=="object"' >/dev/null || return 11
		if [[ $method == GET && ($status == 429 || $status == 503) ]] && ((attempt < retry)); then
			delay=$(printf '%s' "$headers" | jq -r '.["retry-after"][0] // empty')
			[[ $delay =~ ^[0-9]{1,3}$ ]] || delay=$((2 << attempt))
			((10#$delay <= 30)) || return 11
			sleep "$((10#$delay))" || return 12
			attempt=$((attempt + 1))
			continue
		fi
		case $status in
		2??)
			if [[ $status == 204 || -z $response ]]; then
				[[ $method != GET ]] || return 11
				response='{}'
			fi
			printf '%s' "$response" | jq -es 'length==1 and (.[0]|type=="object" and (has("error")|not))' >/dev/null || return 11
			return 0
			;;
		401) return 4 ;;
		403) return 5 ;;
		*) return 11 ;;
		esac
	done
}

bmcmgr_rf_logout() {
	if [[ $session_path && $auth_header ]]; then
		bmcmgr_rf_request DELETE "$session_path" '' '' || printf 'bmcmgr: session cleanup failed\n' >&3
	fi
	auth_header='' session_path=''
}

bmcmgr_rf_login() {
	local service sessions location login token
	auth_header=''
	bmcmgr_rf_request GET /redfish/v1/ '' '' || return $?
	service=$(printf '%s' "$response" | jq -er '.SessionService["@odata.id"] | strings') || return 6
	bmcmgr_rf_request GET "$service" '' '' || return $?
	sessions=$(printf '%s' "$response" | jq -er '.Sessions["@odata.id"] | strings') || return 6
	bmcmgr_rf_uri "$sessions" || return 11
	sessions=${safe_uri%/}
	[[ $sessions == */Sessions ]] || return 11
	login=$(builtin printf '%s' "$rf_password" | jq -Rcs --arg user "$username" '{UserName:$user,Password:.}') || return 9
	bmcmgr_rf_request POST "$sessions" "$login" '' || return $?
	[[ $status == 201 ]] || return 11
	location=$(printf '%s' "$headers" | jq -er '.location|select(length==1)|.[0]') || return 11
	token=$(printf '%s' "$headers" | jq -er '.["x-auth-token"]|select(length==1)|.[0]') || return 11
	bmcmgr_rf_uri "$location" || return 11
	[[ $safe_uri == "$sessions/"* && ${safe_uri#"$sessions/"} =~ ^[a-zA-Z0-9._~-]+$ && $token =~ ^[A-Za-z0-9._~+/=-]+$ ]] || return 11
	session_path=$safe_uri
	auth_header="X-Auth-Token: $token"
}

bmcmgr_rf_get() {
	local rc
	bmcmgr_rf_request GET "$1" '' '' && return 0
	rc=$?
	if [[ $rc == 4 && $session_path && ! $renewed ]]; then
		renewed=1
		bmcmgr_rf_logout
		bmcmgr_rf_login || return $?
		bmcmgr_rf_request GET "$1" '' ''
		return
	fi
	return "$rc"
}
