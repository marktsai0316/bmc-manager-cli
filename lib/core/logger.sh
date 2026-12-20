#!/usr/bin/env bash
bmcmgr_logger_error() {
	# 僅記錄固定訊息，不回顯輸入。
	printf 'bmcmgr: %s\n' "$1" >&2
}
