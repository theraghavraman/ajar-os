"""AJAR-01: turning the backup password on or off must re-key the restic
repository itself, never only a flag and a key file."""
import json
import os

import pytest

from conftest import needs_restic

pytestmark = needs_restic


@pytest.fixture
def bk(load, home, tmp_path, monkeypatch):
    backup = load("backup")
    drive = tmp_path / "usb"
    drive.mkdir()
    # the "USB drive" is a plain folder; no udisks, lsblk or mounting involved
    fake = {"path": "/dev/fake1", "uuid": "FAKE-UUID", "label": "USB", "fstype": "ext4",
            "size": 64 * 10**9, "mountpoint": str(drive), "model": ""}
    monkeypatch.setattr(backup, "find_drive", lambda uuid: fake if uuid == "FAKE-UUID" else None)
    monkeypatch.setattr(backup, "notify_send", lambda *a, **k: None)
    (home / "Documents").mkdir()
    (home / "Documents" / "letter.txt").write_text("dear friend\n")
    backup.test_repo = backup.repo_path(str(drive))
    return backup


def base_conf():
    return {"drive_uuid": "FAKE-UUID", "drive_name": "USB", "enabled": True}


def test_enable_password_on_existing_repo_keeps_backups_readable(bk):
    conf = base_conf()
    bk.backup_now(conf)                       # made without a password
    assert len(bk.snapshots(conf, bk.test_repo)) == 1

    bk.set_password(conf, "correct horse", bk.password_repo(conf))
    assert conf["password"] is True

    # the old backup opens with the new password ...
    assert len(bk.snapshots(conf, bk.test_repo)) == 1
    # ... a new backup works ...
    bk.backup_now(conf)
    assert len(bk.snapshots(conf, bk.test_repo)) == 2
    # ... and the repository no longer opens without the password
    r = bk.restic({}, bk.test_repo, ["snapshots", "--json"])
    assert r.returncode != 0


def test_disable_password_rekeys_instead_of_losing_access(bk):
    conf = base_conf()
    bk.set_password(conf, "correct horse", bk.password_repo(conf))   # before any backup
    bk.backup_now(conf)
    r = bk.restic({}, bk.test_repo, ["snapshots", "--json"])
    assert r.returncode != 0                  # really encrypted with the password

    bk.set_password(conf, None, bk.password_repo(conf))
    assert conf["password"] is False
    assert not os.path.exists(bk.KEYFILE)
    # the encrypted backups are still readable, now without a password
    assert len(bk.snapshots(conf, bk.test_repo)) == 1
    bk.backup_now(conf)
    assert len(bk.snapshots(conf, bk.test_repo)) == 2


def test_change_password_while_on(bk):
    conf = base_conf()
    bk.set_password(conf, "first", bk.password_repo(conf))
    bk.backup_now(conf)
    bk.set_password(conf, "second", bk.password_repo(conf))
    with open(bk.KEYFILE) as f:
        assert f.read() == "second"
    assert len(bk.snapshots(conf, bk.test_repo)) == 1


def test_refused_when_drive_with_backups_is_not_plugged_in(bk, monkeypatch):
    conf = base_conf()
    bk.set_password(conf, "pw", bk.password_repo(conf))
    bk.backup_now(conf)
    monkeypatch.setattr(bk, "find_drive", lambda uuid: None)
    with pytest.raises(RuntimeError, match="[Pp]lug in"):
        bk.set_password(conf, None, bk.password_repo(conf))
    # nothing changed: the key file is still there and still used
    assert conf["password"] is True
    with open(bk.KEYFILE) as f:
        assert f.read() == "pw"


def test_refused_when_repo_does_not_open_with_current_setting(bk):
    conf = base_conf()
    bk.set_password(conf, "pw", bk.password_repo(conf))
    bk.backup_now(conf)
    # simulate a lost/garbled key file: the current setting can't open the repo
    with open(bk.KEYFILE, "w") as f:
        f.write("not the password")
    with pytest.raises(RuntimeError):
        bk.set_password(conf, None, bk.password_repo(conf))
    assert conf["password"] is True
    assert os.path.exists(bk.KEYFILE)


def test_no_backup_yet_only_records_the_choice(bk, monkeypatch):
    conf = {}
    assert bk.password_repo(conf) is None
    bk.set_password(conf, "pw", None)
    assert conf["password"] is True
    with open(bk.KEYFILE) as f:
        assert f.read() == "pw"
    assert oct(os.stat(bk.KEYFILE).st_mode & 0o777) == "0o600"
