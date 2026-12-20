#!/usr/bin/env bats
@test "V07 reject paths, unexpected options and unsupported operations" {
	run bash "$cli" vault backup ../bad
	[ "$status" = 2 ]
	run bash "$cli" vault status --dry-run
	[ "$status" = 2 ]
	run bash "$cli" vault unlock
	[ "$status" = 6 ]
	run bash "$cli" vault init extra
	[ "$status" = 2 ]
}
setup() {
	cli="$BATS_TEST_DIRNAME/../../bin/bmcmgr"
	unset DBUS_SESSION_BUS_ADDRESS
}
@test "T04 Linux provider and status without D-Bus" {
	bash "$cli" credential provider list -o json | jq -e '.results[0].data.provider=="secret-service"'
	run bash "$cli" credential status
	[ "$status" = 9 ]
}
@test "T04 no fallback, portable storage or noninteractive change" {
	for op in add edit delete test; do
		run bash "$cli" credential "$op" demo </dev/null
		[ "$status" = 9 ]
	done
	run bash "$cli" credential --portable provider list
	[ "$output" = 'provider         vault' ]
	run bash "$cli" credential delete demo --dry-run
	[ "$status" = 9 ]
}
@test "T17 reject unsafe ID and extra input without echo" {
	for id in '' ../demo 'a b' 'a"b' 'a&b' '$(id)' 'demo.bin' '非ASCII'; do
		run bash "$cli" credential delete "$id"
		[ "$status" = 2 ]
	done
	run bash "$cli" credential add demo sentinel_test
	[ "$status" = 2 ]
	[[ $output != *sentinel_test* ]]
	run bash "$cli" credential list --dry-run
	[ "$status" = 2 ]
}
