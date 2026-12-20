.[1] as $ntp | .[0] | select(length>0) |
{Interfaces: map(
    if $action=="interface" then {Id,InterfaceEnabled,LinkStatus,SpeedMbps}
    elif $action=="ipv4" then {Id,IPv4Addresses}
    elif $action=="ipv6" then {Id,IPv6Addresses}
    elif $action=="mac" then {Id,MACAddress}
    elif $action=="dns" then {Id,NameServers,StaticNameServers}
    elif $action=="vlan" then {Id,VLAN}
    elif $action=="dhcp" then {Id,DHCPv4,DHCPv6}
    elif $action=="hostname" then {Id,HostName,FQDN}
    else {Id,InterfaceEnabled,LinkStatus,SpeedMbps,MACAddress,HostName,FQDN,
          IPv4Addresses,IPv6Addresses,NameServers,StaticNameServers,VLAN,DHCPv4,DHCPv6}
    end
)} + (if $action=="info" then {NTP:$ntp} else {} end)
