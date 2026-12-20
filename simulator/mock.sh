#!/usr/bin/env bash
# 離線唯讀路由，不啟動網路服務。
[[ $# == 2 && $1 == GET && $2 == /redfish/v1/ ]] || exit 6
cat -- "$(dirname -- "$0")/fixtures/root.json"
