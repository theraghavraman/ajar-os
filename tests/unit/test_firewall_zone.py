"""AJAR-11: Ajar's default firewall zone opens no port ranges."""
import os
import xml.etree.ElementTree as ET

from conftest import ROOT

ZONE = os.path.join(ROOT, "system_files/usr/lib/firewalld/zones/ajar.xml")
ALLOWED = {"dhcpv6-client", "mdns", "samba-client", "kdeconnect"}


def test_zone_lets_in_only_the_listed_services():
    z = ET.parse(ZONE).getroot()
    assert z.tag == "zone"
    assert z.get("target") in (None, "default")          # default = reject the rest
    assert not z.findall("port") and not z.findall("source-port") and not z.findall("rule")
    assert {s.get("name") for s in z.findall("service")} == ALLOWED


def test_build_sets_it_as_default():
    with open(os.path.join(ROOT, "build_files/extras.sh")) as f:
        assert "firewall-offline-cmd --set-default-zone=ajar" in f.read()


def test_llmnr_off():
    with open(os.path.join(ROOT, "system_files/usr/lib/systemd/resolved.conf.d/ajar-no-llmnr.conf")) as f:
        assert "LLMNR=no" in f.read().split()
