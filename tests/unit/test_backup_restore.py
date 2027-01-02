"""AJAR-15: a backup can be restored on a computer where the person has a
different user name (the documented "restore on any computer")."""
import importlib
import os

import pytest

from conftest import needs_restic

pytestmark = needs_restic


def as_user(monkeypatch, tmp_path, name):
    home = tmp_path / "home" / name
    home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USER", name)
    monkeypatch.setenv("LOGNAME", name)
    b = importlib.reload(importlib.import_module("ajar.backup"))
    monkeypatch.setattr(b, "notify_send", lambda *a, **k: None)
    return b, home


@pytest.fixture
def drive(tmp_path):
    d = tmp_path / "usb"
    d.mkdir()
    return d


def fake_drive(b, monkeypatch, drive):
    fake = {"path": "/dev/fake1", "uuid": "FAKE-UUID", "label": "USB", "fstype": "ext4",
            "size": 64 * 10**9, "mountpoint": str(drive), "model": ""}
    monkeypatch.setattr(b, "find_drive", lambda uuid: fake if uuid == "FAKE-UUID" else None)


def test_restore_whole_home_under_another_user_name(tmp_path, monkeypatch, drive, home):
    b, alice = as_user(monkeypatch, tmp_path, "alice")
    fake_drive(b, monkeypatch, drive)
    (alice / "Documents").mkdir()
    (alice / "Documents" / "letter.txt").write_text("from alice\n")
    conf = {"drive_uuid": "FAKE-UUID", "enabled": True}
    b.backup_now(conf)

    # a new computer: another user name, another home folder, no settings yet
    b, bob = as_user(monkeypatch, tmp_path, "bob")
    fake_drive(b, monkeypatch, drive)
    conf = {"drive_uuid": "FAKE-UUID"}
    found = b.backup_sets(str(drive))
    assert [name for name, _ in found] == ["alice"]
    repo = b.repo_for_restore(str(drive))
    snaps = b.snapshots(conf, repo)
    assert len(snaps) == 1
    target = b.restore(conf, repo, snaps[0]["short_id"])
    assert target.startswith(str(bob))
    with open(os.path.join(target, "Documents", "letter.txt")) as f:
        assert f.read() == "from alice\n"


def test_restore_picks_named_source_when_several(tmp_path, monkeypatch, drive, home):
    for name in ("alice", "carol"):
        b, h = as_user(monkeypatch, tmp_path, name)
        fake_drive(b, monkeypatch, drive)
        (h / f"{name}.txt").write_text(name)
        b.backup_now({"drive_uuid": "FAKE-UUID"})
    b, bob = as_user(monkeypatch, tmp_path, "bob")
    with pytest.raises(RuntimeError, match="alice.*carol"):
        b.repo_for_restore(str(drive))
    repo = b.repo_for_restore(str(drive), "carol")
    target = b.restore({}, repo, "latest", target=str(tmp_path / "out"))
    assert (tmp_path / "out" / "carol.txt").read_text() == "carol"


def test_own_backups_come_first(tmp_path, monkeypatch, drive, home):
    for name in ("alice", "bob"):
        b, h = as_user(monkeypatch, tmp_path, name)
        fake_drive(b, monkeypatch, drive)
        (h / "x.txt").write_text(name)
        b.backup_now({"drive_uuid": "FAKE-UUID"})
    # bob is the current user: his own folder is used without asking
    assert b.repo_for_restore(str(drive)) == b.repo_path(str(drive))


def test_restore_of_one_file_still_works(tmp_path, monkeypatch, drive, home):
    b, alice = as_user(monkeypatch, tmp_path, "alice")
    fake_drive(b, monkeypatch, drive)
    (alice / "a.txt").write_text("a")
    b.backup_now({"drive_uuid": "FAKE-UUID"})
    repo = b.repo_path(str(drive))
    target = b.restore({}, repo, "latest", target=str(tmp_path / "one"), paths=[str(alice / "a.txt")])
    assert (tmp_path / "one" / str(alice / "a.txt").lstrip("/")).read_text() == "a"
