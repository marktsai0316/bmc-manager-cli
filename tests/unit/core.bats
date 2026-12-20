#!/usr/bin/env bats
setup() {
	bats_require_minimum_version 1.5.0
	export XDG_CONFIG_HOME="$BATS_TEST_TMPDIR/繁中 path"
	mkdir -p "$XDG_CONFIG_HOME/bmcmgr"
	file="$XDG_CONFIG_HOME/bmcmgr/config.json"
	cli="$BATS_TEST_DIRNAME/../../bin/bmcmgr"
}
@test "T01 version and help" {
	run bash "$cli" --version
	[ "$status" = 0 ]
	[ "$output" = "$(cat "$BATS_TEST_DIRNAME/../../VERSION")" ]
	run bash "$cli" config get -h
	[ "$status" = 0 ]
	[[ $output == *timeout* ]]
}
@test "T01 defaults, file and overrides" {
	[ "$(bash "$cli" config get retry)" = 2 ]
	echo '{"timeout":7,"retry":0}' >"$file"
	[ "$(bash "$cli" config get timeout)" = 7 ]
	bash "$cli" -t 8 config list -o json | jq -e '.results[0].data | .timeout=="8" and .retry=="0"'
}
@test "T01 invalid options" {
	for arg in 0 -1 1.1 99999999999 '' abc; do
		run bash "$cli" config list -t "$arg"
		[ "$status" = 2 ]
	done
	run bash "$cli" -o json config list --output table
	[ "$status" = 2 ]
	run bash "$cli" config list -- -h
	[ "$status" = 2 ]
	run bash "$cli" --version extra
	[ "$status" = 2 ]
}
@test "T01 unsupported operation" {
	run bash "$cli" firmware info
	[ "$status" = 6 ]
	run bash "$cli" power on
	[ "$status" = 2 ]
}
@test "T01 JSON errors and redaction" {
	run --separate-stderr bash "$cli" -o json config get secret_test
	[ "$status" = 2 ]
	[[ $stderr != *secret_test* && $output != *secret_test* ]]
	jq -e '.summary.failed==1 and .results[0].data==null' <<<"$output"
}
@test "T01 reject malformed settings and secrets" {
	for input in '[]' '{"retry":-1}' '{"password":"secret_test"}' '{"timeout":null}' '{}{}' 'bad' ''; do
		echo "$input" >"$file"
		run bash "$cli" config list
		[ "$status" = 1 ]
		[[ $output != *secret_test* ]]
	done
}
@test "T01 portable isolated from local" {
	cp -r "$BATS_TEST_DIRNAME"/../../{bin,lib,VERSION} "$BATS_TEST_TMPDIR/"
	mkdir "$BATS_TEST_TMPDIR/configs"
	echo '{"timeout":15}' >"$BATS_TEST_TMPDIR/configs/config.json"
	[ "$(bash "$BATS_TEST_TMPDIR/bin/bmcmgr" --portable config get timeout)" = 15 ]
}
@test "T01 dependency availability" {
	bash "$cli" diag dependencies -o json | jq -e '.results[0].data.jq=="available"'
}

@test "T08 network syntax and simulator boundary" {
	run bash "$cli" network --help
	[ "$status" = 0 ]
	[[ $output == *hostname* ]]
	run bash "$cli" -H 127.0.0.1 network set vlan 4095 --dry-run
	[ "$status" = 2 ]
	run bash "$cli" -H example.invalid network set dhcp off --dry-run
	[ "$status" = 6 ]
}

@test "T08 BIOS arguments and simulator boundary" {
	run bash "$cli" bios --help
	[ "$status" = 0 ]
	[[ $output == *reset-default* ]]
	run bash "$cli" -H 127.0.0.1 bios set BootMode
	[ "$status" = 2 ]
	run bash "$cli" -H example.invalid bios reset-default --dry-run
	[ "$status" = 6 ]
}

@test "T08 Boot syntax and simulator boundary" {
	run bash "$cli" boot --help
	[ "$status" = 0 ]
	[[ $output == *continuous* ]]
	run bash "$cli" -H 127.0.0.1 boot override none continuous
	[ "$status" = 2 ]
	run bash "$cli" -H example.invalid boot override pxe --dry-run
	[ "$status" = 6 ]
}

@test "T08 Storage read-only syntax" {
	run bash "$cli" storage --help
	[ "$status" = 0 ]
	[[ $output == *controller* ]]
	run bash "$cli" storage raid delete
	[ "$status" = 2 ]
	run bash "$cli" storage drive ../Drive1
	[ "$status" = 2 ]
	run bash "$cli" storage volume --dry-run
	[ "$status" = 2 ]
}

@test "T08 AccountService syntax and write boundary" {
	run bash "$cli" user --help
	[ "$status" = 0 ]
	[[ $output == *password* ]]
	run bash "$cli" -H 127.0.0.1 user password demo extra
	[ "$status" = 2 ]
	run bash "$cli" -H example.invalid user add demo Operator --dry-run
	[ "$status" = 6 ]
}

@test "T09 firmware requires explicit mode and local target" {
	run bash "$cli" firmware --help
	[ "$status" = 0 ]
	[[ $output == *--dry-run* ]]
	run bash "$cli" -H 127.0.0.1 firmware update --target bmc --file demo.bin
	[ "$status" = 2 ]
	run bash "$cli" -H example.invalid firmware update --target bios --file demo.bin --dry-run
	[ "$status" = 6 ]
	run bash "$cli" config list --file demo.bin
	[ "$status" = 2 ]
}

@test "T09 Task arguments and simulator boundary" {
	run bash "$cli" task --help
	[ "$status" = 0 ]
	[[ $output == *--wait-timeout* ]]
	run bash "$cli" task wait 1 --wait-timeout 0
	[ "$status" = 2 ]
	run bash "$cli" task list --wait-timeout 1
	[ "$status" = 2 ]
	run bash "$cli" task status ../1
	[ "$status" = 2 ]
	run bash "$cli" -H example.invalid task cancel 1 --dry-run
	[ "$status" = 6 ]
}

@test "T09 firmware simulation requires an explicit mode and loopback" {
	run bash "$cli" -H example.invalid firmware update --target bmc --file demo.bin --wait
	[ "$status" = 6 ]
	run bash "$cli" -H 127.0.0.1 firmware update --target bios --file demo.bin --dry-run --wait
	[ "$status" = 2 ]
	run bash "$cli" task list --wait
	[ "$status" = 2 ]
}

@test "T09 media syntax and simulator boundary" {
	run bash "$cli" -H example.invalid media eject --dry-run
	[ "$status" = 6 ]
	run bash "$cli" -H 127.0.0.1 media status --url https://example.test/os.iso
	[ "$status" = 2 ]
	run bash "$cli" -H 127.0.0.1 media insert --dry-run
	[ "$status" = 2 ]
}
