"""T09 虛擬媒體、開機與錯誤情境。"""
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixture_cli import invoke
from simulator.redfish import fixture
from simulator.media import INSERT, EJECT


url = "https://media.example.test/os.iso"
insert = "media insert --url " + url
yes = "insert\n127.0.0.1\n"


def run(args, *options, **kwargs):
    return invoke(server, ca, args, *options, **kwargs)


with fixture(hardware=1) as (server, ca):
    media = server.media
    assert b"CD1" in run("media list", table=True)
    assert not run("media status")["Media"][0]["Inserted"]
    assert run("health media")["Media"] == "OK"
    for invalid in ("http://example.test/os.iso", "https://user:pass@example.test/os.iso",
                    url + "?token=secret", url + "#x", url + ".bin", "https://a/../a.iso"):
        run("media insert --url " + invalid + " --dry-run", 2)
    assert run(insert + " --dry-run")["Status"] == "preview"
    run("media eject --dry-run", 6)
    run(insert, 9)
    assert media.post(EJECT, {}, media.etag) == 409
    assert media.post(INSERT, {}, media.etag) == 400
    assert media.post(INSERT, {}, '"media-9"') == 412
    assert ("POST", INSERT) not in server.requests
    if os.name != "nt":
        run(insert, 12, "insert\nwrong\n")
        assert run(insert, answer=yes)["Inserted"]
        assert run("media status")["Media"][0]["ImageName"] == "os.iso"
        run(insert, 6, yes)
        assert server.requests.count(("POST", INSERT)) == 1
        for boot in ("Cd", "Hdd"):
            run("boot override cd", answer="override\n127.0.0.1\n")
            run("power restart", answer="restart\n127.0.0.1\n")
            assert run("boot status")["LastBoot"] == boot
            if boot == "Cd":
                assert run("media eject --dry-run")["Status"] == "preview"
                assert not run("media eject", answer="eject\n127.0.0.1\n")["Inserted"]
        log = str(run("log list"))
        assert "Virtual media inserted" in log and "Virtual media ejected" in log and url not in log
        for scenario, code in (("failure", 11), ("denied", 5), ("disconnect", 3)):
            media.scenario = scenario
            before = server.requests.count(("POST", INSERT))
            run(insert, code, yes)
            assert server.requests.count(("POST", INSERT)) == before + 1
            assert media.drive["Inserted"] == (scenario == "disconnect")
            if scenario == "failure":
                assert run("health")["Media"] == "Warning"
print("T09 Media passed", "(PTY skipped)" if os.name == "nt" else "")
