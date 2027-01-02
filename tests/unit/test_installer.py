"""AppImage and .deb reading in ajar.installer (AJAR-08, AJAR-09)."""
import shutil

import pytest


@pytest.fixture
def inst(load, monkeypatch):
    load("common")
    m = load("installer")
    shown = []
    monkeypatch.setattr(m.ui, "message", lambda *a, **k: shown.append((a, k)))
    monkeypatch.setattr(m.ui, "log_event", lambda *a, **k: None)
    m.shown = shown
    return m


def real_elf():
    for p in ("/bin/true", "/usr/bin/true"):
        if shutil.which(p) or __import__("os").path.exists(p):
            return p
    pytest.skip("no ELF program to test with")


# ---- AJAR-08: a truncated or garbage AppImage gives a clean error ----------

@pytest.mark.parametrize("data", [
    b"", b"\x7f", b"\x7fELF", b"\x7fELF\x02\x01\x01" + b"\0" * 10,
    b"\x7fELF\x01\x01\x01" + b"\0" * 30, b"\x7fELF\x07\x09" + b"\xff" * 80,
    b"#!/bin/sh\necho hi\n", bytes(range(256)) * 4,
])
def test_elf_end_never_raises_on_bad_input(inst, tmp_path, data):
    f = tmp_path / "bad.AppImage"
    f.write_bytes(data)
    assert inst.elf_end(str(f)) is None
    info = inst.appimage_info(str(f))
    assert info["broken"]


def test_truncated_real_elf(inst, tmp_path):
    src = open(real_elf(), "rb").read()
    f = tmp_path / "cut.AppImage"
    f.write_bytes(src[:200])          # header intact, the rest of the file missing
    assert inst.elf_end(str(f)) is None
    assert inst.appimage_info(str(f))["broken"]


def test_complete_elf_is_fine(inst, tmp_path):
    f = tmp_path / "ok.AppImage"
    f.write_bytes(open(real_elf(), "rb").read())
    end = inst.elf_end(str(f))
    assert end is not None and 0 < end <= f.stat().st_size
    assert not inst.appimage_info(str(f))["broken"]


def test_install_refuses_broken_appimage_with_a_message(inst, tmp_path, home):
    f = tmp_path / "Half.AppImage"
    f.write_bytes(b"\x7fELF\x02")
    assert inst.install_appimage(str(f), assume_yes=True) == 1
    assert inst.shown and inst.shown[-1][1].get("level") == "error"
    assert not (home / "Applications" / "Half.AppImage").exists()
    assert not list((home / ".local/share/applications").glob("*.desktop")) \
        if (home / ".local/share/applications").exists() else True


# ---- AJAR-09: grouped Installed-Size values don't stop a .deb import -------

CONTROL = "Package: hello\nVersion: 2.10-3\nInstalled-Size: {}\nDescription: says hello\n"


@pytest.mark.parametrize("value, kib", [
    ("12,345", 12345), ("12 345", 12345), (" 280 ", 280), ("1'234", 1234), ("12.345", 12345),
    ("", 0), ("big", 0), ("-5", 0),
])
def test_deb_installed_size(inst, monkeypatch, tmp_path, value, kib):
    monkeypatch.setattr(inst, "_out", lambda cmd: CONTROL.format(value) if cmd[:2] == ["dpkg-deb", "-f"] else "")
    info = inst.deb_info(str(tmp_path / "hello.deb"))
    assert info["name"] == "hello"
    assert info["size"] == kib * 1024
