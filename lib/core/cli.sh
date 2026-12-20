#!/usr/bin/env bash
bmcmgr_cli_parse() {
	local options=1
	while (($#)); do
		if ((options == 0)); then
			args+=("$1")
			shift
			continue
		fi
		case $1 in
		--interval | --count | --severity | --since)
			case $1 in
			--interval)
				[[ ! $interval && $2 =~ ^[1-9][0-9]{0,3}$ ]] || return 2
				interval=$2
				;;
			--count)
				[[ ! $count && $2 =~ ^[1-9][0-9]{0,4}$ ]] || return 2
				count=$2
				;;
			--severity)
				[[ ! $severity && $2 =~ ^(OK|Warning|Critical)$ ]] || return 2
				severity=$2
				;;
			--since)
				[[ ! $since && $2 =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || return 2
				since=$2
				;;
			esac
			shift
			;;
		--url)
			[[ ! $media_url && $2 == https://* ]] || return 2
			media_url=$2
			shift
			;;
		--wait)
			[[ ! $fw_wait ]] || return 2
			fw_wait=1
			;;
		--wait-timeout)
			[[ ! $wait_limit && $2 =~ ^[1-9][0-9]{0,4}$ ]] && (($2 <= 86400)) || return 2
			wait_limit=$2
			shift
			;;
		--target | --file)
			[[ $2 && $2 != -* ]] || return 2
			if [[ $1 == --target ]]; then
				[[ ! $fw_target && ($2 == bmc || $2 == bios) ]] || return 2
				fw_target=$2
			else
				[[ ! $fw_file ]] || return 2
				fw_file=$2
			fi
			shift
			;;
		--save)
			[[ ! $save ]] || return 2
			save=1
			;;
		--yes)
			[[ ! $confirmed ]] || return 2
			confirmed=1
			;;
		--clear-credential)
			[[ ! $clear_ref ]] || return 2
			clear_ref=1
			;;
		-d | --device | -c | --credential | --alias | --simulator)
			[[ $2 && $2 != -* ]] || return 2
			case $1 in
			-d | --device)
				[[ ! $device ]] || return 2
				device=$2
				;;
			-c | --credential)
				[[ ! $ref ]] || return 2
				ref=$2
				;;
			--alias)
				[[ ! $new_alias ]] || return 2
				new_alias=$2
				;;
			--simulator)
				[[ ! $manifest_file ]] || return 2
				manifest_file=$2
				;;
			esac
			shift
			;;
		-H | --host | -u | --user | --port | --ca-file | --auth | --data)
			[[ $2 && $2 != -* ]] || return 2
			case $1 in
			-H | --host)
				[[ ! $host ]] || return 2
				host=$2
				;;
			-u | --user)
				[[ ! $username ]] || return 2
				username=$2
				;;
			--port)
				[[ ! $port ]] || return 2
				port=$2
				;;
			--ca-file)
				[[ ! $ca ]] || return 2
				ca=$2
				;;
			--auth)
				[[ ! $auth ]] || return 2
				auth=$2
				;;
			--data)
				[[ ! $data_file ]] || return 2
				data_file=$2
				;;
			esac
			shift
			;;
		--password-stdin)
			[[ ! $stdin_password ]] || return 2
			stdin_password=1
			;;
		--) options=0 ;;
		-h | --help)
			[[ -z $action ]] || return 2
			action=help
			;;
		--version)
			[[ -z $action ]] || return 2
			action=version
			;;
		--dry-run)
			[[ ! $preview ]] || return 2
			preview=1
			;;
		--portable)
			[[ $mode == local ]] || return 2
			mode=portable
			;;
		-o | --output)
			[[ -z $output && -n $2 ]] || return 2
			case $2 in
			json | table) output=$2 ;;
			csv | yaml | xml | raw) return 6 ;;
			*) return 2 ;;
			esac
			shift
			;;
		-t | --timeout | --retry)
			[[ $2 =~ ^(0|[1-9][0-9]{0,9})$ ]] && (($2 <= 2147483647)) || return 2
			if [[ $1 == --retry ]]; then
				[[ -z $retry ]] || return 2
				retry=$2
			else
				[[ -z $timeout && $2 != 0 ]] || return 2
				timeout=$2
			fi
			shift
			;;
		-*) return 2 ;;
		*) args+=("$1") ;;
		esac
		shift
	done
}

bmcmgr_cli_route() {
	local usage
	[[ ! $media_url || ($1 == media && $2 == insert && ! $action) ]] || return 2
	[[ ! $wait_limit || $fw_wait || ($1 == task && $2 == wait && ! $action) ]] || return 2
	[[ ! $fw_file$fw_target$fw_wait || ($1 == firmware && $2 == update && ! $action) ]] || return 2
	local dev_opts=$ref$new_alias$clear_ref$confirmed
	local hardware='' operations=''
	case $1 in
	power | health | log | network | bios | boot | user | firmware | task | media) operations=1 ;;
	diag) [[ $2 == dependencies || $2 == redfish ]] || operations=1 ;;
	sensor) if [[ $2 == watch ]]; then operations=1; fi ;;
	esac
	[[ ! $count$interval$severity$since || $operations ]] || return 2
	case $1 in system | bmc | sensor | inventory | storage) hardware=1 ;; esac
	if [[ $operations ]]; then hardware=1; fi
	[[ ! $save || $1 == discover ]] || return 2
	[[ ! $dev_opts || $1 == device ]] || return 2
	[[ ! $manifest_file || $1 == discover ]] || return 2
	[[ ! $device || $hardware || $1 == redfish || ($1 == diag && $2 == redfish) ]] || return 2
	[[ ! $preview || (($1 == device || $1 == credential || $1 == vault || $1 == redfish || $operations) && ! $action) ]] || return 2
	if [[ $1 == device ]]; then
		[[ ! $username$auth$data_file$stdin_password ]] || return 2
	elif [[ $host$port$ca$username$auth$data_file$stdin_password ]]; then
		[[ $hardware || $1 == redfish || ($1 == diag && $2 == redfish) ]] || return 2
	fi
	if [[ $action == version ]]; then
		(($# == 0)) || return 2
		command_id=version
		bmcmgr_common_version
		return
	fi
	if [[ $action == help ]]; then
		(($# <= 2)) || return 2
		case "$1:$2" in
		device:*) usage='bmcmgr device {list|add ALIAS -H HOST|info ALIAS|edit ALIAS|remove ALIAS|ping ALIAS|import FILE|export [FILE]} [--dry-run|--yes]' ;;
		discover:) usage='bmcmgr discover --simulator FILE [--save]' ;;
		system:*) usage='bmcmgr -d ALIAS system {info|cpu|memory|pcie|inventory}' ;;
		bmc:*) usage='bmcmgr -d ALIAS bmc {info|version|status|time}' ;;
		sensor:*) usage='bmcmgr -d ALIAS sensor {list|temperature|fan|power|voltage|current|threshold}' ;;
		inventory:*) usage='bmcmgr -d ALIAS inventory {list|refresh|export} [-o json]' ;;
		:) usage='bmcmgr [-d ALIAS | -H HOST] [--portable] [-o table|json] [-t SECONDS] [--retry N] {--help|--version|diag|config|credential|vault|redfish|device|discover|system|bmc|inventory|sensor|power|health|log|network|bios|boot|storage|user|firmware|task|media} [--help]' ;;
		redfish:* | diag:redfish) usage='bmcmgr -H HOST [--port N] [--ca-file FILE] [-u USER --auth session|basic] redfish {root|get URI|post URI|patch URI|put URI|delete URI} [--data FILE] [--dry-run]' ;;
		vault: | vault:init | vault:status | vault:backup | vault:restore)
			usage='bmcmgr vault {init|status|backup [NAME]|restore [NAME]} [--dry-run for changes]'
			;;
		credential: | credential:list | credential:status | credential:provider | credential:test | credential:add | credential:edit | credential:delete)
			usage='bmcmgr credential {provider list|status|list|test ID|add ID|edit ID|delete ID} [--dry-run for changes]'
			;;
		config:) usage='bmcmgr config {list|get KEY}' ;;
		config:list) usage='bmcmgr config list' ;;
		config:get) usage='bmcmgr config get {mode|output|timeout|retry}' ;;
		diag: | diag:dependencies | diag:network | diag:tls) usage='bmcmgr [-d ALIAS] diag [dependencies|network|tls|redfish]' ;;
		storage:*) usage='bmcmgr -d ALIAS storage {list|controller|drive [ID]|volume|raid}' ;;
		media:*) usage='bmcmgr -d ALIAS media {list|status|insert --url HTTPS_ISO|eject} [--dry-run]' ;;
		task:*) usage='bmcmgr -d ALIAS task {list|status ID|wait ID [--interval SEC] [--wait-timeout SEC]|cancel ID [--dry-run]}' ;;
		firmware:*) usage='bmcmgr -d ALIAS firmware {inventory|bmc|bios|status|update --target {bmc|bios} --file FILE {--dry-run|--wait [--interval SEC] [--wait-timeout SEC]}}' ;;
		user:*) usage='bmcmgr -d ALIAS [-u ADMIN] user {list|add NAME ROLE|delete NAME|enable NAME|disable NAME|password NAME|role NAME ROLE} [--dry-run]' ;;
		boot:*) usage='bmcmgr -d ALIAS boot {status|order|options|override {pxe|hdd|usb|cd|bios} [once|continuous]|override none} [--dry-run]' ;;
		bios:*) usage='bmcmgr -d ALIAS bios {info|attributes|registry|pending|get NAME|set NAME VALUE|reset-default} [--dry-run]' ;;
		network:*) usage='bmcmgr -d ALIAS network {info|interface|ipv4|ipv6|mac|dns|vlan|dhcp|hostname|ntp|set {hostname NAME|dhcp on/off|vlan 1-4094/off|ntp on/off} [--dry-run]}' ;;
		power:*) usage='bmcmgr -d ALIAS power {status|consumption|supply|watch|on|off|graceful-shutdown|restart|cycle|reset} [--dry-run]' ;;
		health:*) usage='bmcmgr -d ALIAS health [system|bmc|sensor|power|storage|media|watch] [--interval SEC] [--count N]' ;;
		log:*) usage='bmcmgr -d ALIAS log {list|critical|export|clear|watch} [--severity OK|Warning|Critical] [--since YYYY-MM-DD]' ;;
		*) return 2 ;;
		esac
		command_id=help
		rows=(usage "$usage")
		return 0
	fi
	if [[ $device ]]; then bmcmgr_device_resolve "$device" || return $?; fi
	if [[ $operations ]]; then
		bmcmgr_ops_route "$@"
		return
	fi
	if [[ $hardware ]]; then
		bmcmgr_hw_route "$@"
		return
	fi
	case $1 in
	device)
		shift
		bmcmgr_device_route "$@"
		;;
	discover)
		[[ $# == 1 && $manifest_file ]] || return 2
		bmcmgr_discovery_local "$manifest_file"
		;;
	redfish) bmcmgr_rf_route "$@" ;;
	vault)
		shift
		bmcmgr_vault_route "$@"
		;;
	credential)
		shift
		bmcmgr_credential_route "$@"
		;;
	diag)
		if [[ $2 == redfish ]]; then
			bmcmgr_rf_route "$@"
			return
		fi
		[[ $# == 2 && $2 == dependencies ]] || return 2
		command_id='diag dependencies'
		bmcmgr_platform_check
		;;
	config)
		case $2 in
		list)
			(($# == 2)) || return 2
			command_id='config list'
			;;
		get)
			[[ $# == 3 && -n $3 ]] || return 2
			command_id='config get'
			;;
		set | reset) return 6 ;;
		*) return 2 ;;
		esac
		bmcmgr_config_load || return $?
		bmcmgr_config_show "$3"
		;;
	health | system | power | sensor | discovery | bmc | inventory | batch | shell | run | group | rack) return 6 ;;
	*) return 2 ;;
	esac
}

bmcmgr_cli_main() {
	local count='' interval='' severity='' since='' wait_limit='' task_result=''
	local save='' hw_module='' device_id=''
	local device='' ref='' clear_ref='' confirmed='' new_alias='' manifest_file=''
	local host='' port='' username='' ca='' auth='' data_file='' stdin_password='' rf_data=''
	local preview='' fw_target='' fw_file='' fw_wait='' media_url=''
	local mode=local action='' output='' timeout='' retry='' command_id=unknown config_file='' code=0 message=''
	local -a args=() rows=()
	bmcmgr_cli_parse "$@" && bmcmgr_cli_route "${args[@]}" || code=$?
	case $code in
	0) ;;
	2) message='Invalid arguments. See bmcmgr --help' ;;
	3) message='Connection failed' ;;
	4) message='Authentication failed' ;;
	5) message='Permission denied' ;;
	7) message='Timeout. Check remote state before retrying any write.' ;;
	10) message='TLS connection or certificate verification failed' ;;
	11) message='Redfish request failed or unsafe response' ;;
	6) message='Unsupported feature or missing dependency. Check jq or the Vault helper.' ;;
	9) message='Credential unavailable. Check provider, ID, permissions and interactive terminal.' ;;
	12) message='Cancelled' ;;
	*) message='Cannot access configuration, file or device database' ;;
	esac
	if [[ $task_result && $code == 11 ]]; then message='Task did not complete successfully. Check task status.'; fi
	if [[ $fw_wait && $task_result && $code == 11 ]]; then message='Firmware result unverified. Check task status and inventory.'; fi
	bmcmgr_output_render "$code" "$message"
}
