#!/usr/bin/env bash
set -eo pipefail
cd "$(dirname -- "$0")/.."
for file in bin/bmcmgr lib/*/*.sh simulator/mock.sh tests/check.sh; do
	bash -n "$file"
done
shellcheck -ax bin/bmcmgr simulator/mock.sh tests/check.sh
shfmt -d bin/bmcmgr lib/*/*.sh simulator/mock.sh tests/check.sh
bash simulator/mock.sh GET /redfish/v1/ | jq -e '.Id=="RootService"'
bats tests/unit
