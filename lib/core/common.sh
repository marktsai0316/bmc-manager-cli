#!/usr/bin/env bash
bmcmgr_common_version() {
	local version
	read -r version <"$root/VERSION" && [[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+(-dev\.[0-9]+)?$ ]] || return 1
	rows=(version "$version")
}
