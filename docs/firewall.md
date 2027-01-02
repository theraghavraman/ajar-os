# What Ajar lets in from the network

Ajar's default firewall zone is **ajar** (`/usr/lib/firewalld/zones/ajar.xml`).
It replaces the base image's `FedoraWorkstation` zone, which accepts
connections on every port from 1025 to 65535.

| Let in | Port | Why |
|---|---|---|
| DHCPv6 client | 546/udp | getting an IPv6 address |
| mDNS | 5353/udp | finding printers, scanners and other devices (Avahi) |
| Samba client | 137/udp, replies only | browsing Windows file shares in Dolphin |
| KDE Connect | 1714-1764 tcp+udp | the phone link; it only acts for phones you paired |

Everything else coming in is refused. Remote login (sshd) is off and not let
in; printing (CUPS) only listens on the computer itself.

LLMNR (5355), which announces the computer's name on every network, is off
(`/usr/lib/systemd/resolved.conf.d/ajar-no-llmnr.conf`).

## Changing it

- See the rules: `firewall-cmd --list-all`
- Close KDE Connect: `sudo firewall-cmd --permanent --zone=ajar --remove-service=kdeconnect && sudo firewall-cmd --reload`
- Go back to Fedora's zone: `sudo firewall-cmd --set-default-zone=FedoraWorkstation`

## Still to decide

KDE Connect's daemon listens on all network interfaces. Keeping its ports
open by default keeps phone pairing working out of the box; closing them, or
opening them only on networks marked trusted (the `home` zone), is a product
decision (see the TODO in `ajar.xml`).
