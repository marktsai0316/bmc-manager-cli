"""T08：只連到本機 HTTPS 模擬器。"""
import http.client
import os
from pathlib import Path
import ssl
import sys
import time

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
sys.dont_write_bytecode = True
from simulator.redfish import fixture
from simulator.operations import BASE, NIC, PROTO


from fixture_cli import invoke


def run(args, *options, **kwargs):
    return invoke(server, ca, "network " + args, *options, **kwargs)


with fixture(hardware=1) as (server, ca):
    for action, key in (("info", "IPv4Addresses"), ("interface", "LinkStatus"), ("ipv4", "IPv4Addresses"),
                        ("ipv6", "IPv6Addresses"), ("mac", "MACAddress"), ("dns", "NameServers"),
                        ("dhcp", "DHCPv4"), ("vlan", "VLAN"), ("hostname", "HostName")):
        assert run(action)["Interfaces"][0][key]
    assert run("ntp")["NTP"]["ProtocolEnabled"]
    assert b"demo-bmc" in run("hostname", table=True)
    for bad in ("set vlan 4095", "set vlan 0", "set dhcp yes", "set hostname a.b", "info --dry-run"):
        run(bad, 2)
    for setting in ("hostname lab-1", "dhcp off", "ntp off", "vlan 4094", "vlan off"):
        assert run("set " + setting + " --dry-run")["Status"] == "preview"
    run("set hostname lab-1", 9)
    server.hardware[BASE]["Oem"]["Bmcmgr"]["Simulator"] = False
    run("set dhcp off --dry-run", 6)
    server.hardware[BASE]["Oem"]["Bmcmgr"]["Simulator"] = True
    assert not any(method == "PATCH" for method, _ in server.requests)

    def send(tag):
        conn = http.client.HTTPSConnection("127.0.0.1", server.server_port,
                                           context=ssl.create_default_context(cafile=str(ca)), timeout=5)
        try:
            conn.request("PATCH", NIC, '{"HostName":"lab-1"}', {"If-Match":tag})
            return conn.getresponse().status
        finally:
            conn.close()

    tag = server.ops.etag(NIC)
    assert send(tag) == 204 and send(tag) == 412
    assert run("hostname")["Interfaces"][0]["HostName"] == "lab-1"
    original = server.ops.patch
    server.ops.patch = lambda *args: 403
    assert send(server.ops.etag(NIC)) == 403
    server.ops.patch = original
    if os.name != "nt":
        yes = "set\n127.0.0.1\n"
        before = server.requests.count(("PATCH", NIC))
        run("set dhcp off", 12, "cancel\n")
        run("set dhcp off", 12, "set\ncancel\n")
        assert server.requests.count(("PATCH", NIC)) == before
        for setting in ("dhcp off", "vlan 42", "ntp off", "hostname lab-2"):
            assert run("set " + setting, answer=yes)["Status"] == "accepted"
        assert server.hardware[NIC]["VLAN"]["VLANId"] == 42
        assert not server.hardware[NIC]["DHCPv4"]["DHCPEnabled"]
        assert not server.hardware[PROTO]["NTP"]["ProtocolEnabled"]
        for status, code in ((403, 5), (412, 11)):
            server.ops.patch = lambda *args: status
            run("set vlan off", code, yes)

        def disconnect(*args):
            original(*args)
            raise ConnectionResetError

        server.ops.patch = disconnect
        before = server.requests.count(("PATCH", NIC))
        run("set hostname lost-reply", 3, yes)
        assert server.requests.count(("PATCH", NIC)) == before + 1
        assert server.hardware[NIC]["HostName"] == "lost-reply"

        def slow(*args):
            result = original(*args)
            time.sleep(2)
            return result

        server.ops.patch = slow
        before = server.requests.count(("PATCH", NIC))
        run("set dhcp on -t 1", 7, yes)
        time.sleep(1.3)
        assert server.requests.count(("PATCH", NIC)) == before + 1
print("T08 network checks passed", "(POSIX terminal checks skipped)" if os.name == "nt" else "")
