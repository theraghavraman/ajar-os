"""Kickstart and disk checks of ajar.diskinstall (AJAR-03, AJAR-04)."""
import pytest

DISK = {"by_id": "disk/by-id/ata-TEST", "path": "/dev/sda", "partitions": [{"path": "/dev/sda1"}], "free": 0}

LOCALECTL_DE = """\
   System Locale: LANG=de_DE.UTF-8
       VC Keymap: de-nodeadkeys
      X11 Layout: de
       X11 Model: pc105
     X11 Variant: nodeadkeys
"""

LOCALECTL_UNSET = """\
   System Locale: LANG=C.UTF-8
       VC Keymap: (unset)
      X11 Layout: (unset)
"""


@pytest.fixture
def di(load, monkeypatch):
    m = load("diskinstall")
    return m


def ks_lines(text, word):
    return [l for l in text.splitlines() if l.split(" ", 1)[0] == word]


# ---- AJAR-03: keyboard and language follow the person's choice -------------

def test_kickstart_uses_chosen_layout_and_language(di):
    ks = di.kickstart(DISK, "erase", True, "pässwörd",
                      keyboard={"layout": "de", "variant": "nodeadkeys", "vckeymap": "de-nodeadkeys"},
                      lang="de_DE.UTF-8")
    assert ks_lines(ks, "lang") == ["lang de_DE.UTF-8"]
    assert ks_lines(ks, "keyboard") == ["keyboard --vckeymap=de-nodeadkeys --xlayouts='de (nodeadkeys)'"]
    assert "keyboard us" not in ks


def test_kickstart_falls_back_to_the_live_session(di, monkeypatch):
    monkeypatch.setattr(di, "_run", lambda args, **k: LOCALECTL_DE if args[:2] == ["localectl", "status"] else "")
    ks = di.kickstart(DISK, "beside", True, "secret")
    assert ks_lines(ks, "lang") == ["lang de_DE.UTF-8"]
    assert ks_lines(ks, "keyboard") == ["keyboard --vckeymap=de-nodeadkeys --xlayouts='de (nodeadkeys)'"]


def test_live_session_parse(di):
    assert di.parse_localectl(LOCALECTL_DE) == {"lang": "de_DE.UTF-8", "layout": "de",
                                                "variant": "nodeadkeys", "vckeymap": "de-nodeadkeys"}
    assert di.parse_localectl(LOCALECTL_UNSET) == {"lang": "C.UTF-8", "layout": None,
                                                   "variant": None, "vckeymap": None}


def test_only_x_layout_known(di):
    ks = di.kickstart(DISK, "erase", False, keyboard={"layout": "fr"}, lang="fr_FR.UTF-8")
    assert ks_lines(ks, "keyboard") == ["keyboard --xlayouts='fr'"]


def test_c_locale_is_not_written_as_install_language(di, monkeypatch):
    monkeypatch.setattr(di, "_run", lambda args, **k: LOCALECTL_UNSET if args[:2] == ["localectl", "status"] else "")
    ks = di.kickstart(DISK, "erase", False)
    assert ks_lines(ks, "lang") == ["lang en_US.UTF-8"]
    assert len(ks_lines(ks, "keyboard")) == 1


@pytest.mark.parametrize("bad", ["de\nrootpw --plaintext x", "de' --vckeymap=us", "../../x"])
def test_bad_layout_is_refused(di, bad):
    with pytest.raises(ValueError):
        di.kickstart(DISK, "erase", False, keyboard={"layout": bad}, lang="en_US.UTF-8")
    with pytest.raises(ValueError):
        di.kickstart(DISK, "erase", False, keyboard={"layout": "us"}, lang=bad)


# ---- AJAR-04: "install beside" needs one free region that is big enough ----

SFDISK_TWO_GAPS = """\
Disk /dev/sda: 500 GiB, 536870912000 bytes, 1048576000 sectors
Disk model: TEST
Units: sectors of 1 * 512 = 512 bytes
Sector size (logical/physical): 512 bytes / 512 bytes
Unpartitioned space /dev/sda: 45 GB, 45000000000 bytes, 87890625 sectors

    Start       End  Sectors        Size
 20973568  69801692 48828125 25000000000
300000000 339062499 39062500 20000000000
"""

SFDISK_ONE_BIG_GAP = SFDISK_TWO_GAPS.replace("48828125 25000000000", "97656250 50000000000")


def beside_disk(di, monkeypatch, sfdisk_out):
    monkeypatch.setattr(di, "_run", lambda args, **k: sfdisk_out if args[0] == "sfdisk" else "")
    free = di.free_bytes("/dev/sda", 500 * 10**9, True)
    return free, dict(DISK, free=free)


def test_two_small_gaps_are_not_enough(di, monkeypatch):
    free, disk = beside_disk(di, monkeypatch, SFDISK_TWO_GAPS)
    assert free == 25_000_000_000           # the largest gap, not 45 GB
    ok, why = di.can_install_beside(disk)
    assert not ok
    assert "one piece" in why


def test_one_big_gap_is_enough(di, monkeypatch):
    free, disk = beside_disk(di, monkeypatch, SFDISK_ONE_BIG_GAP)
    assert free == 50_000_000_000
    assert di.can_install_beside(disk)[0]


def test_gap_size_from_sectors_when_size_column_is_not_bytes(di, monkeypatch):
    out = SFDISK_TWO_GAPS.replace("1 * 512 = 512", "1 * 4096 = 4096").replace(
        " 25000000000", " 23.3G").replace(" 20000000000", " 18.6G")
    free, _ = beside_disk(di, monkeypatch, out)
    assert free == 48828125 * 4096


def test_no_partition_table_counts_whole_disk(di):
    assert di.free_bytes("/dev/sdb", 64 * 10**9, False) == 64 * 10**9
