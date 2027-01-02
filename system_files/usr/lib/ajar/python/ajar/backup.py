"""Ajar Backup: automatic backup of personal files to a USB drive, with
simple restore.

How it works:
- The person picks a USB drive once. Its filesystem UUID is remembered, so
  the drive can have any name and be plugged into any port.
- Backups use restic (Fedora package, Apache-2.0) in a folder named
  "Ajar Backup" on the drive. Each backup is a dated snapshot; only changed
  files take new space. Old snapshots are thinned out: one a day for a week,
  one a week for a month, one a month for a year.
- Every 15 minutes a timer checks whether the drive is plugged in and the
  last backup is older than a day; if so it backs up and shows a
  notification.
- Restore: open any backup as a folder and copy files back, or put a whole
  backup back into a new folder. Nothing at home is overwritten.
- By default a backup has no password, so it can be restored on any
  computer; a password can be set, and is then needed to restore.
"""
import argparse
import datetime
import getpass
import json
import os
import shutil
import socket
import subprocess
import sys
import time

from . import ui

HOME = os.path.realpath(os.path.expanduser("~"))
CONF_DIR = os.path.join(HOME, ".config/ajar")
CONF = os.path.join(CONF_DIR, "backup.json")
KEYFILE = os.path.join(CONF_DIR, "backup.key")
STATE_DIR = os.path.join(HOME, ".local/share/ajar/backup")
MOUNT_DIR = os.path.join(STATE_DIR, "open")
REPO_DIRNAME = "Ajar Backup"
DAY = 24 * 3600
EXCLUDES = [
    "~/.cache", "~/.local/share/Trash", "~/.local/share/containers", "~/.local/share/flatpak",
    "~/.var/app/*/cache", "~/.darling.workdir", "~/.local/share/waydroid", "~/.local/share/ajar/backup",
    "~/.local/share/Steam/steamapps", "~/.var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps",
    "~/Games/*/drive_c/windows", "~/.mozilla/firefox/*/cache2", "~/.local/share/baloo",
]


# ------------------------------------------------------------------ settings
def load_conf():
    try:
        with open(CONF) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_conf(c):
    os.makedirs(CONF_DIR, exist_ok=True)
    tmp = CONF + ".tmp"
    with open(tmp, "w") as f:
        json.dump(c, f, indent=1)
    os.replace(tmp, CONF)


def run(cmd, timeout=None, env=None, input_text=None):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env, input=input_text)


# -------------------------------------------------------------------- drives
def drives():
    """Removable or USB partitions with a filesystem, for the drive picker."""
    r = run(["lsblk", "-J", "-b", "-o", "NAME,PATH,UUID,LABEL,FSTYPE,SIZE,MOUNTPOINT,RM,HOTPLUG,TRAN,TYPE,PKNAME,MODEL,VENDOR"])
    try:
        tree = json.loads(r.stdout)["blockdevices"]
    except (ValueError, KeyError):
        return []
    out = []

    def walk(devs, parent=None):
        for d in devs:
            removable = d.get("rm") or d.get("hotplug") or d.get("tran") == "usb" or \
                (parent and (parent.get("rm") or parent.get("hotplug") or parent.get("tran") == "usb"))
            test_disk = (parent or d).get("model", "") and "ajar-backup" in ((parent or d).get("model") or "").lower()
            if d.get("fstype") and d.get("uuid") and d.get("type") in ("part", "disk", "crypt") and \
                    (removable or test_disk or os.environ.get("AJAR_BACKUP_ANY_DISK") == "1") and \
                    d.get("fstype") not in ("swap", "crypto_LUKS", "LVM2_member", "linux_raid_member"):
                if d.get("mountpoint") not in ("/", "/boot", "/boot/efi", "/sysroot", "/var", "/var/home"):
                    model = " ".join(x for x in ((parent or d).get("vendor") or "", (parent or d).get("model") or "") if x).strip()
                    out.append({"path": d["path"], "uuid": d["uuid"], "label": d.get("label") or "",
                                "fstype": d["fstype"], "size": int(d.get("size") or 0),
                                "mountpoint": d.get("mountpoint"), "model": model})
            walk(d.get("children") or [], d)
    walk(tree)
    return out


def describe(d):
    gb = d["size"] / 1e9
    name = d["label"] or d["model"] or os.path.basename(d["path"])
    return f"{name} ({gb:.0f} GB, {d['fstype']})"


def find_drive(uuid):
    for d in drives():
        if d["uuid"] == uuid:
            return d
    # any disk with that filesystem, in case the drive reports itself oddly
    r = run(["blkid", "-U", uuid])
    if r.returncode == 0 and r.stdout.strip():
        path = r.stdout.strip()
        mp = run(["findmnt", "-n", "-o", "TARGET", "--source", path]).stdout.strip().splitlines()
        return {"path": path, "uuid": uuid, "label": "", "fstype": "", "size": 0,
                "mountpoint": mp[0] if mp else None, "model": ""}
    return None


def mount(d):
    if d.get("mountpoint"):
        return d["mountpoint"]
    r = run(["udisksctl", "mount", "--no-user-interaction", "-b", d["path"]], timeout=120)
    if r.returncode != 0:
        raise RuntimeError("The drive could not be opened: " + (r.stderr or r.stdout).strip())
    mp = run(["findmnt", "-n", "-o", "TARGET", "--source", d["path"]]).stdout.strip().splitlines()
    if not mp:
        raise RuntimeError("The drive was opened but its folder could not be found.")
    return mp[0]


# --------------------------------------------------------------------- restic
def repo_path(mountpoint, user=None):
    return os.path.join(mountpoint, REPO_DIRNAME, user or getpass.getuser())


def backup_sets(mountpoint):
    """[(name, repo)] for every backup on the drive: one folder per user name
    it was made under, this user's own first."""
    top = os.path.join(mountpoint, REPO_DIRNAME)
    try:
        names = sorted(os.listdir(top))
    except OSError:
        return []
    me = getpass.getuser()
    found = [(n, os.path.join(top, n)) for n in names if is_repo(os.path.join(top, n))]
    return sorted(found, key=lambda x: x[0] != me)


def repo_for_restore(mountpoint, source=None):
    """The backup to restore from. Backups are kept per user name, but a
    person may restore on a computer where their user name is different:
    their own name is used when there is a backup under it, otherwise the
    only backup on the drive; with several, source (a user name) says which."""
    sets = dict(backup_sets(mountpoint))
    if source:
        if source not in sets:
            raise RuntimeError(f"There is no backup for “{source}” on the drive. Backups on it: "
                               + (", ".join(sets) or "none") + ".")
        return sets[source]
    own = repo_path(mountpoint)
    if is_repo(own):
        return own
    if len(sets) == 1:
        return next(iter(sets.values()))
    if not sets:
        raise RuntimeError("There are no backups on this drive.")
    raise RuntimeError("The drive has backups made under several user names: " + ", ".join(sets)
                       + ". Say which one to restore from.")


def restic_env(conf):
    env = dict(os.environ)
    env.pop("RESTIC_PASSWORD", None)
    if conf.get("password") and os.path.exists(KEYFILE):
        env["RESTIC_PASSWORD_FILE"] = KEYFILE
    return env


def restic(conf, repo, args, timeout=None):
    cmd = ["restic", "-r", repo]
    if not conf.get("password"):
        cmd.append("--insecure-no-password")
    return run(cmd + args, timeout=timeout, env=restic_env(conf))


def is_repo(repo):
    return os.path.exists(os.path.join(repo, "config"))


def init_repo(conf, repo):
    os.makedirs(repo, exist_ok=True)
    if is_repo(repo):
        return
    r = restic(conf, repo, ["init"], timeout=300)
    if r.returncode != 0:
        raise RuntimeError("The backup folder could not be made: " + (r.stderr or r.stdout).strip()[-400:])


def password_repo(conf):
    """The backup folder whose password has to change along with the setting,
    or None when no backup exists yet (then only the setting is recorded).

    The password lives in the backup itself (a restic key), so it can only be
    changed while the drive is plugged in."""
    if not conf.get("drive_uuid"):
        return None
    d = find_drive(conf["drive_uuid"])
    if not d:
        if conf.get("last_success"):
            raise RuntimeError("Plug in the backup drive first. The password is kept inside the backup "
                               "itself, so it can only be changed while the drive is plugged in; "
                               "nothing was changed.")
        return None
    repo = repo_path(mount(d))
    return repo if is_repo(repo) else None


def set_password(conf, password, repo=None):
    """Turn the backup password on, off, or change it.

    When a backup already exists (repo), its restic key is changed first
    (restic key passwd), and the key file and setting only follow once restic
    has done so.  If the backup does not open with the current setting the
    change is refused, because re-keying or deleting the key file then could
    leave the existing backups unreadable."""
    os.makedirs(CONF_DIR, exist_ok=True)
    tmp = None
    if password:
        tmp = KEYFILE + ".new"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(password)
    try:
        if repo and is_repo(repo):
            r = restic(conf, repo, ["cat", "config"], timeout=300)
            if r.returncode != 0:
                raise RuntimeError("The backup on the drive does not open with the current password setting, "
                                   "so its password was not changed (changing it now could lock you out of "
                                   "your backups): " + (r.stderr or r.stdout).strip()[-300:])
            new = ["--new-password-file", tmp] if password else ["--new-insecure-no-password"]
            r = restic(conf, repo, ["key", "passwd"] + new, timeout=300)
            if r.returncode != 0:
                raise RuntimeError("The backup password could not be changed; the backup keeps its old "
                                   "password: " + (r.stderr or r.stdout).strip()[-300:])
        if password:
            os.replace(tmp, KEYFILE)
            tmp = None
            conf["password"] = True
        else:
            if os.path.exists(KEYFILE):
                os.remove(KEYFILE)
            conf["password"] = False
    finally:
        if tmp and os.path.exists(tmp):
            os.remove(tmp)


def snapshots(conf, repo):
    r = restic(conf, repo, ["snapshots", "--json"], timeout=300)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[-400:])
    try:
        snaps = json.loads(r.stdout or "[]") or []
    except ValueError:
        snaps = []
    return sorted(snaps, key=lambda s: s.get("time", ""), reverse=True)


def snap_label(s):
    t = s.get("time", "")[:19].replace("T", " ")
    try:
        dt = datetime.datetime.fromisoformat(s["time"][:19])
        t = dt.strftime("%a %d %b %Y, %H:%M")
    except (KeyError, ValueError):
        pass
    return f"{t}  ({s.get('hostname', '')})"


def backup_now(conf, notify=False, progress=None):
    """Back up the home folder. Returns a short text for the person."""
    d = find_drive(conf.get("drive_uuid", ""))
    if not d:
        raise RuntimeError("The backup drive is not plugged in.")
    mp = mount(d)
    repo = repo_path(mp)
    init_repo(conf, repo)
    excl = []
    for e in EXCLUDES + conf.get("exclude", []):
        excl += ["--exclude", os.path.expanduser(e)]
    t0 = time.time()
    r = restic(conf, repo, ["backup", HOME, "--exclude-caches", "--one-file-system", "--tag", "ajar",
                            "--host", socket.gethostname(), "--json"] + excl, timeout=None)
    summary = {}
    for line in (r.stdout or "").splitlines():
        try:
            j = json.loads(line)
        except ValueError:
            continue
        if j.get("message_type") == "summary":
            summary = j
    # restic exits 3 when some files could not be read; the backup is still made
    if r.returncode not in (0, 3) or not summary:
        raise RuntimeError("The backup did not finish: " + (r.stderr or r.stdout).strip()[-400:])
    restic(conf, repo, ["forget", "--tag", "ajar", "--host", socket.gethostname(), "--keep-daily", "7",
                        "--keep-weekly", "4", "--keep-monthly", "12", "--prune"], timeout=None)
    conf["last_success"] = time.time()
    conf["last_summary"] = {k: summary.get(k) for k in ("files_new", "files_changed", "total_files_processed",
                                                         "total_bytes_processed", "data_added", "snapshot_id")}
    conf.pop("last_error", None)
    save_conf(conf)
    n = summary.get("total_files_processed", 0)
    added = summary.get("data_added", 0) / 1e6
    text = f"Backed up {n} files to {describe(d)} in {int(time.time() - t0)} seconds ({added:.0f} MB new)."
    if r.returncode == 3:
        text += " A few files could not be read and were skipped."
    if notify:
        notify_send("Backup finished", text)
    return text


def notify_send(title, text, urgent=False):
    if shutil.which("notify-send"):
        run(["notify-send", "-a", "Ajar Backup", "-i", "drive-removable-media", "-u",
             "critical" if urgent else "normal", title, text], timeout=10)


def auto_check():
    """Called by the timer: back up if the drive is here and the last backup is over a day old."""
    conf = load_conf()
    if not conf.get("enabled") or not conf.get("drive_uuid"):
        return 0
    if time.time() - conf.get("last_success", 0) < conf.get("every_hours", 24) * 3600 - 600:
        return 0
    d = find_drive(conf["drive_uuid"])
    if not d:
        # tell the person once a week if no backup has happened for a long time
        last = conf.get("last_success", 0)
        if last and time.time() - last > 7 * DAY and time.time() - conf.get("last_reminder", 0) > 7 * DAY:
            conf["last_reminder"] = time.time()
            save_conf(conf)
            notify_send("Time for a backup", "Plug in your backup drive. Your last backup was "
                        f"{int((time.time() - last) / DAY)} days ago.")
        return 0
    try:
        backup_now(conf, notify=True)
        return 0
    except RuntimeError as e:
        conf["last_error"] = str(e)
        save_conf(conf)
        notify_send("Backup did not finish", str(e), urgent=True)
        return 1


# -------------------------------------------------------------------- restore
def restore(conf, repo, snap_id, target=None, paths=None):
    """Put a backup (or part of it) back into a new folder. Never overwrites."""
    if not target:
        stamp = datetime.datetime.now().strftime("%Y-%m-%d %H.%M")
        target = os.path.join(HOME, f"Restored from backup {stamp}")
    if os.path.exists(target) and os.listdir(target):
        raise RuntimeError(f"{target} already has files in it; pick an empty folder.")
    os.makedirs(target, exist_ok=True)
    if paths:
        # the files come back under their full path inside the target folder
        args = ["restore", snap_id, "--target", target] + sum((["--include", p] for p in paths), [])
    else:
        # the whole home folder, straight into the target folder. The folder
        # is the one that was backed up, which is not this computer's home
        # folder when the backup was made under another user name.
        args = ["restore", f"{snap_id}:{snapshot_home(conf, repo, snap_id)}", "--target", target]
    r = restic(conf, repo, args, timeout=None)
    if r.returncode != 0:
        raise RuntimeError("The restore did not finish: " + (r.stderr or r.stdout).strip()[-400:])
    return target


def snapshot_home(conf, repo, snap_id):
    """The home folder a backup was made of (its first backed-up path)."""
    r = restic(conf, repo, ["snapshots", "--json", snap_id], timeout=300)
    try:
        snaps = json.loads(r.stdout or "[]") or []
        return snaps[-1]["paths"][0]
    except (ValueError, KeyError, IndexError, TypeError):
        raise RuntimeError("The backup could not be read: " + (r.stderr or r.stdout).strip()[-300:])


def open_backup(conf, repo):
    """Show all backups as folders (restic mount) and open the file manager there."""
    os.makedirs(MOUNT_DIR, exist_ok=True)
    run(["fusermount3", "-u", MOUNT_DIR])
    subprocess.Popen(["restic", "-r", repo, "mount", MOUNT_DIR] + ([] if conf.get("password") else ["--insecure-no-password"]),
                     env=restic_env(conf), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(60):
        if os.path.isdir(os.path.join(MOUNT_DIR, "snapshots")):
            break
        time.sleep(0.5)
    target = os.path.join(MOUNT_DIR, "snapshots", "latest")
    target = os.path.join(target, HOME.lstrip("/")) if os.path.isdir(os.path.join(target, HOME.lstrip("/"))) else target
    subprocess.Popen(["xdg-open", target], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return target


# ---------------------------------------------------------------------- window
def status_text(conf):
    if not conf.get("drive_uuid"):
        return "No backup drive chosen yet."
    last = conf.get("last_success")
    parts = [f"Backup drive: {conf.get('drive_name', 'chosen')}."]
    parts.append("Automatic backups are on: every day, whenever the drive is plugged in."
                 if conf.get("enabled") else "Automatic backups are off.")
    if last:
        ago = time.time() - last
        when = "less than an hour ago" if ago < 3600 else (f"{int(ago / 3600)} hours ago" if ago < DAY else f"{int(ago / DAY)} days ago")
        parts.append(f"Last backup: {datetime.datetime.fromtimestamp(last).strftime('%a %d %b, %H:%M')} ({when}).")
    else:
        parts.append("No backup has been made yet.")
    if conf.get("last_error"):
        parts.append("Last problem: " + conf["last_error"])
    return "\n".join(parts)


def window():
    from PyQt6 import QtCore, QtWidgets
    ui._qt()
    conf = load_conf()
    w = QtWidgets.QWidget()
    w.setWindowTitle("Backup")
    w.resize(720, 560)
    lay = QtWidgets.QVBoxLayout(w)
    intro = QtWidgets.QLabel("Ajar copies your personal files (your home folder) to a USB drive. "
                             "After the first backup only changed files are copied. Backups never change "
                             "anything on this computer.")
    intro.setWordWrap(True)
    lay.addWidget(intro)
    status = QtWidgets.QLabel(status_text(conf))
    status.setWordWrap(True)
    status.setStyleSheet("padding: 8px; border: 1px solid palette(mid); border-radius: 6px;")
    lay.addWidget(status)

    box = QtWidgets.QGroupBox("Back up")
    bl = QtWidgets.QGridLayout(box)
    drive_combo = QtWidgets.QComboBox()
    rescan = QtWidgets.QPushButton("Look again")
    auto = QtWidgets.QCheckBox("Back up automatically every day when the drive is plugged in")
    auto.setChecked(bool(conf.get("enabled", True)))
    pw = QtWidgets.QCheckBox("Protect the backup with a password (you will need it to restore)")
    pw.setChecked(bool(conf.get("password")))
    now_btn = QtWidgets.QPushButton("Back up now")
    bl.addWidget(QtWidgets.QLabel("Drive:"), 0, 0)
    bl.addWidget(drive_combo, 0, 1)
    bl.addWidget(rescan, 0, 2)
    bl.addWidget(auto, 1, 0, 1, 3)
    bl.addWidget(pw, 2, 0, 1, 3)
    bl.addWidget(now_btn, 3, 2)
    lay.addWidget(box)

    rbox = QtWidgets.QGroupBox("Restore")
    rl = QtWidgets.QVBoxLayout(rbox)
    snaps_list = QtWidgets.QListWidget()
    rl.addWidget(QtWidgets.QLabel("Backups on the drive (newest first):"))
    rl.addWidget(snaps_list)
    rrow = QtWidgets.QHBoxLayout()
    open_btn = QtWidgets.QPushButton("Open backups as folders…")
    restore_btn = QtWidgets.QPushButton("Put this backup back into a new folder")
    rrow.addWidget(open_btn)
    rrow.addStretch(1)
    rrow.addWidget(restore_btn)
    rl.addLayout(rrow)
    lay.addWidget(rbox, 1)
    ui.log_event("window", "backup")

    def fill_drives():
        drive_combo.clear()
        for d in drives():
            drive_combo.addItem(describe(d), d)
            if d["uuid"] == conf.get("drive_uuid"):
                drive_combo.setCurrentIndex(drive_combo.count() - 1)
        if drive_combo.count() == 0:
            drive_combo.addItem("Plug in a USB drive, then press Look again", None)

    def current_repo():
        d = drive_combo.currentData()
        if not d:
            return None
        return repo_path(mount(d))

    def fill_snaps():
        # every backup on the drive, also those made under another user name
        # (restoring on a new computer)
        snaps_list.clear()
        try:
            d = drive_combo.currentData()
            for name, repo in (backup_sets(mount(d)) if d else []):
                other = "" if name == getpass.getuser() else f"   [{name}]"
                for s in snapshots(conf, repo):
                    it = QtWidgets.QListWidgetItem(snap_label(s) + other)
                    it.setData(QtCore.Qt.ItemDataRole.UserRole, [repo, s["short_id"]])
                    snaps_list.addItem(it)
        except RuntimeError as e:
            snaps_list.addItem(f"Could not read the backups: {e}")

    def choose_drive():
        d = drive_combo.currentData()
        if d:
            conf["drive_uuid"], conf["drive_name"] = d["uuid"], describe(d)
            conf["enabled"] = auto.isChecked()
            save_conf(conf)
            status.setText(status_text(conf))
            fill_snaps()

    def do_password():
        try:
            if pw.isChecked() and not conf.get("password"):
                text, ok = QtWidgets.QInputDialog.getText(w, "Backup password", "Choose a password. Write it down: "
                                                         "without it the backup can't be restored.",
                                                         QtWidgets.QLineEdit.EchoMode.Password)
                if ok and text:
                    set_password(conf, text, password_repo(conf))
            elif not pw.isChecked() and conf.get("password"):
                set_password(conf, None, password_repo(conf))
        except RuntimeError as e:
            ui.message("password-failed", "Backup password", str(e), level="error")
        save_conf(conf)
        pw.blockSignals(True)
        pw.setChecked(bool(conf.get("password")))
        pw.blockSignals(False)

    def do_backup():
        choose_drive()
        if not conf.get("drive_uuid"):
            return
        now_btn.setEnabled(False)
        status.setText("Backing up… this can take a while the first time.")
        QtWidgets.QApplication.processEvents()
        try:
            msg = backup_now(conf)
        except RuntimeError as e:
            msg = str(e)
            conf["last_error"] = msg
            save_conf(conf)
        now_btn.setEnabled(True)
        status.setText(status_text(conf))
        ui.message("backup-result", "Backup", msg)
        fill_snaps()

    def do_open():
        d = drive_combo.currentData()
        it = snaps_list.currentItem()
        picked = it.data(QtCore.Qt.ItemDataRole.UserRole) if it else None
        try:
            repo = picked[0] if picked else (repo_for_restore(mount(d)) if d else None)
        except RuntimeError as e:
            ui.message("open-failed", "Open backups", str(e), level="error")
            return
        if repo and is_repo(repo):
            open_backup(conf, repo)

    def do_restore():
        it = snaps_list.currentItem()
        if not it or not it.data(QtCore.Qt.ItemDataRole.UserRole):
            ui.message("restore-pick", "Restore", "Pick a backup in the list first.")
            return
        repo, sid = it.data(QtCore.Qt.ItemDataRole.UserRole)
        try:
            t = restore(conf, repo, sid)
            ui.message("restore-done", "Restore", f"The backup is back in the folder “{t}”. "
                       "Nothing else at home was changed: copy what you need from there.")
            subprocess.Popen(["xdg-open", t], start_new_session=True)
        except RuntimeError as e:
            ui.message("restore-failed", "Restore", str(e), level="error")

    rescan.clicked.connect(lambda: (fill_drives(), fill_snaps()))
    drive_combo.activated.connect(lambda _i: choose_drive())
    auto.toggled.connect(lambda v: (conf.__setitem__("enabled", v), save_conf(conf), status.setText(status_text(conf))))
    pw.toggled.connect(lambda _v: do_password())
    now_btn.clicked.connect(do_backup)
    open_btn.clicked.connect(do_open)
    restore_btn.clicked.connect(do_restore)
    fill_drives()
    fill_snaps()
    w.show()
    return QtWidgets.QApplication.instance().exec()


# ------------------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description="Ajar Backup: back up your home folder to a USB drive, and restore it.")
    ap.add_argument("--drives", action="store_true", help="list drives that can hold a backup")
    ap.add_argument("--use", metavar="UUID|DEVICE", help="choose the backup drive")
    ap.add_argument("--auto", choices=["on", "off"], help="turn daily automatic backups on or off")
    ap.add_argument("--password", metavar="TEXT", help="protect the backups with this password ('' for none); the drive must be plugged in if it has backups")
    ap.add_argument("--now", action="store_true", help="back up now")
    ap.add_argument("--auto-check", action="store_true", help="what the timer runs")
    ap.add_argument("--list", action="store_true", help="list the backups on the drive")
    ap.add_argument("--restore", metavar="ID", help="put a backup back into a new folder ('latest' for the newest)")
    ap.add_argument("--to", metavar="DIR", help="folder for --restore (must be empty or new)")
    ap.add_argument("--path", action="append", help="restore only this file or folder (full path); can repeat")
    ap.add_argument("--from", dest="source", metavar="USER",
                    help="restore from the backup made under this user name (on another computer)")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args(argv)
    conf = load_conf()
    if a.drives:
        print(json.dumps(drives(), indent=1))
        return 0
    if a.use:
        d = next((x for x in drives() if a.use in (x["uuid"], x["path"])), None) or find_drive(a.use)
        if not d:
            print("No such drive.", file=sys.stderr)
            return 1
        conf.update(drive_uuid=d["uuid"], drive_name=describe(d) if d.get("size") else d["path"])
        conf.setdefault("enabled", True)
        save_conf(conf)
        print("Backup drive:", conf["drive_name"])
    if a.password is not None:
        try:
            set_password(conf, a.password or None, password_repo(conf))
        except RuntimeError as e:
            print(e, file=sys.stderr)
            return 1
        save_conf(conf)
    if a.auto:
        conf["enabled"] = a.auto == "on"
        save_conf(conf)
        print("Automatic backups", a.auto)
    if a.auto_check:
        return auto_check()
    if a.now:
        try:
            print(backup_now(conf))
        except RuntimeError as e:
            print(e, file=sys.stderr)
            return 1
    if a.list or a.restore:
        d = find_drive(conf.get("drive_uuid", ""))
        if not d:
            print("The backup drive is not plugged in.", file=sys.stderr)
            return 1
        try:
            repo = repo_for_restore(mount(d), a.source)
        except RuntimeError as e:
            print(e, file=sys.stderr)
            return 1
        snaps = snapshots(conf, repo)
        if a.list:
            print(json.dumps([{"id": s["short_id"], "time": s["time"], "host": s.get("hostname"),
                               "label": snap_label(s)} for s in snaps], indent=1))
        if a.restore:
            sid = snaps[0]["short_id"] if a.restore == "latest" and snaps else a.restore
            try:
                print("Restored into:", restore(conf, repo, sid, a.to, a.path))
            except RuntimeError as e:
                print(e, file=sys.stderr)
                return 1
    if a.status:
        print(status_text(conf))
    if not any((a.drives, a.use, a.auto, a.password is not None, a.now, a.list, a.restore, a.status)):
        return window()
    return 0


if __name__ == "__main__":
    sys.exit(main())
