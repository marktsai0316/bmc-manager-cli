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
	[[ ! $preview || (($1 == credential || $1 == vault) && ! $action) ]] || return 2
	if [[ $action == version ]]; then
		(($# == 0)) || return 2
		command_id=version
		bmcmgr_common_version
		return
	fi
	if [[ $action == help ]]; then
		(($# <= 2)) || return 2
		case "$1:$2" in
		:) usage='bmcmgr [--portable] [-o table|json] [-t SECONDS] [--retry N] {--help|--version|diag dependencies|config list|config get KEY|credential --help|vault --help}' ;;
		vault: | vault:init | vault:status | vault:backup | vault:restore)
			usage='bmcmgr vault {init|status|backup [NAME]|restore [NAME]} [--dry-run for changes]'
			;;
		credential: | credential:list | credential:status | credential:provider | credential:test | credential:add | credential:edit | credential:delete)
			usage='bmcmgr credential {provider list|status|list|test ID|add ID|edit ID|delete ID} [--dry-run for changes]'
			;;
		config:) usage='bmcmgr config {list|get KEY}' ;;
		config:list) usage='bmcmgr config list' ;;
		config:get) usage='bmcmgr config get {mode|output|timeout|retry}' ;;
		diag: | diag:dependencies) usage='bmcmgr diag dependencies' ;;
		*) return 2 ;;
		esac
		command_id=help
		rows=(usage "$usage")
		return 0
	fi
	case $1 in
	vault)
		shift
		bmcmgr_vault_route "$@"
		;;
	credential)
		shift
		bmcmgr_credential_route "$@"
		;;
	diag)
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
	health | system | power | device | sensor | discovery | bmc | inventory | firmware | network | bios | boot | storage | user | batch | shell | run | group | rack | redfish) return 6 ;;
	*) return 2 ;;
	esac
}

bmcmgr_cli_main() {
	local preview=''
	local mode=local action='' output='' timeout='' retry='' command_id=unknown config_file='' code=0 message=''
	local -a args=() rows=()
	bmcmgr_cli_parse "$@" && bmcmgr_cli_route "${args[@]}" || code=$?
	case $code in
	0) ;;
	2) message='Invalid arguments. See bmcmgr --help' ;;
	6) message='Unsupported feature or missing dependency. Check jq or the Vault helper.' ;;
	9) message='Credential unavailable. Check provider, ID, permissions and interactive terminal.' ;;
	12) message='Cancelled' ;;
	*) message='Cannot read version or invalid configuration' ;;
	esac
	bmcmgr_output_render "$code" "$message"
}
