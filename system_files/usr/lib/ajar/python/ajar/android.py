"""Android Apps: run Android apps (.apk) with Waydroid.

Waydroid runs a full Android system (LineageOS, without Google's apps) in a
container. Ajar includes Waydroid itself (Fedora package, GPL-3.0); the
Android system images are downloaded from Waydroid's own server the first
time, only after the person agrees (they are about 1 GB).

Opening an .apk installs it; Waydroid then puts the app in the normal menu.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

from . import common, ui

WAYDROID = "waydroid"
IMAGES = "/var/lib/waydroid/images"
HELPER = "/usr/libexec/ajar/android-system"
FDROID = "https://f-droid.org/F-Droid.apk"
APPS_DIR = os.path.join(common.HOME, ".local/share/applications")


def run(cmd, timeout=120, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, **kw)


def have_waydroid():
    return bool(shutil.which(WAYDROID))


def initialized():
    return os.path.exists(os.path.join(IMAGES, "system.img")) or os.path.exists("/var/lib/waydroid/waydroid.cfg")


def status():
    if not have_waydroid():
        return {"installed": False}
    r = run([WAYDROID, "status"], timeout=30)
    st = {"installed": True, "initialized": initialized(), "raw": r.stdout.strip()}
    for line in r.stdout.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            st[k.strip().lower().replace(" ", "_")] = v.strip()
    return st


def session_running():
    return status().get("session", "").upper().startswith("RUNNING")


def needs_software_rendering():
    """Waydroid needs a graphics card it can share; in many virtual machines
    and on some older cards it only works with software drawing."""
    nodes = glob.glob("/dev/dri/renderD*")
    if not nodes:
        return True
    for n in nodes:
        drv = os.path.realpath(f"/sys/class/drm/{os.path.basename(n)}/device/driver")
        if os.path.basename(drv) in ("i915", "xe", "amdgpu", "radeon", "nouveau", "nvidia"):
            return False
    return True


def setup(assume_yes=False):
    """First use: ask, then download Android from Waydroid's server."""
    if not have_waydroid():
        ui.message("android-missing", "Waydroid is missing", "Waydroid isn't installed on this system.", level="error")
        return False
    if initialized():
        return True
    if not assume_yes:
        ok = ui.ask("android-setup", "Set up Android apps?",
                    "Android apps run inside Waydroid, a small Android system in a window. The first "
                    "time, Ajar downloads Android (LineageOS, about 1 GB) from Waydroid's own server "
                    "(ota.waydro.id).\n\nThis Android has no Google apps, so apps that need Google "
                    "Play services may not work. You can get free apps from F-Droid.",
                    yes="Download Android", no="Cancel")[0]
        if not ok:
            return False
    cmd = ["pkexec", HELPER, "--init"] + (["--software"] if needs_software_rendering() else [])
    rc, out = ui.run_with_progress("android-init", "Setting up Android apps",
                                   "Downloading Android from Waydroid's server and preparing it.", cmd)
    return rc == 0 and initialized()


def start_session(timeout=240):
    if session_running():
        return True
    log = os.path.join(common.DATA, "waydroid-session.log")
    os.makedirs(common.DATA, exist_ok=True)
    subprocess.Popen([WAYDROID, "session", "start"], stdout=open(log, "w"), stderr=subprocess.STDOUT,
                     start_new_session=True)
    t0 = time.time()
    while time.time() - t0 < timeout:
        st = status()
        if st.get("session", "").upper().startswith("RUNNING"):
            # Android needs a little longer to finish starting its package manager
            for _ in range(60):
                if run([WAYDROID, "app", "list"], timeout=60).returncode == 0:
                    return True
                time.sleep(3)
            return True
        time.sleep(3)
    return False


def app_list():
    r = run([WAYDROID, "app", "list"], timeout=120)
    apps, cur = [], {}
    for line in r.stdout.splitlines():
        m = re.match(r"\s*(Name|packageName|categories):\s*(.*)", line)
        if not m:
            continue
        if m.group(1) == "Name" and cur:
            apps.append(cur)
            cur = {}
        cur[m.group(1)] = m.group(2).strip()
    if cur:
        apps.append(cur)
    return apps


def install_apk(path, assume_yes=False):
    path = os.path.realpath(path)
    name = os.path.basename(path)
    if common.needs_warning(path) and not assume_yes:
        if not ui.ask("downloaded-warning", "Downloaded from the internet", common.warning_text(path),
                      yes="Continue", no="Cancel", warning=True)[0]:
            return 1
        common.mark_trusted(path)
    if not assume_yes and initialized():
        if not ui.ask("android-confirm", f"Install {name}?",
                      f"{name} is an Android app. Ajar will install it in Waydroid, the Android system "
                      "on this computer, and add it to your app menu.", yes="Install", no="Cancel")[0]:
            return 1
    if not setup(assume_yes):
        return 1
    if not start_session():
        ui.message("android-start-failed", "Android didn't start",
                   "Waydroid's Android system didn't start. On some graphics cards it needs software "
                   "drawing; open Android Apps and choose “Use software drawing”.", level="error")
        return 1
    before = {a.get("packageName") for a in app_list()}
    r = run([WAYDROID, "app", "install", path], timeout=600)
    new = []
    for _ in range(40):
        new = [a for a in app_list() if a.get("packageName") not in before]
        if new:
            break
        time.sleep(3)
    ui.log_event("android-install", "android-install", file=name, rc=r.returncode,
                 new=[a.get("packageName") for a in new])
    if not new:
        ui.message("android-install-failed", "The app wasn't installed",
                   f"Android didn't accept {name}. It may be for another kind of processor (many games "
                   "are only for Arm phones), or need a newer Android.",
                   details=(r.stdout + r.stderr)[-2000:], level="error")
        return 1
    app = new[0]
    ui.message("android-installed", f"{app.get('Name', name)} is installed",
               "It's in your app menu, and runs in a window like your other apps.")
    return 0


def launch(package):
    if not start_session():
        return 1
    return run([WAYDROID, "app", "launch", package], timeout=60).returncode


def get_fdroid():
    """F-Droid, the store of free Android apps, from its official site."""
    if not ui.ask("fdroid", "Get F-Droid?",
                  "F-Droid is a store of free and open-source Android apps. Ajar downloads it from "
                  "f-droid.org and installs it in Waydroid.", yes="Get F-Droid", no="Cancel")[0]:
        return 1
    dest = os.path.join(common.HOME, ".cache/ajar/F-Droid.apk")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    rc, _ = ui.run_with_progress("fdroid-download", "Downloading F-Droid", "Downloading from f-droid.org.",
                                 ["curl", "-fL", "--proto", "=https", "-o", dest, FDROID])
    if rc != 0:
        return 1
    return install_apk(dest, assume_yes=True)


def window():
    from PyQt6 import QtWidgets
    ui._qt()
    w = QtWidgets.QWidget()
    w.setWindowTitle("Android Apps")
    w.resize(620, 440)
    lay = QtWidgets.QVBoxLayout(w)
    st = status()
    info = QtWidgets.QLabel(
        "Open an Android app (.apk) to install it. Apps run in Waydroid, an Android system without "
        "Google's apps.\n\nAndroid: " + ("ready" if st.get("initialized") else "not set up yet") +
        (", running" if st.get("session", "").upper().startswith("RUNNING") else ""))
    info.setWordWrap(True)
    lay.addWidget(info)
    lst = QtWidgets.QListWidget()
    if st.get("initialized") and session_running():
        for a in app_list():
            lst.addItem(a.get("Name", a.get("packageName", "")))
    lay.addWidget(lst, 1)
    row = QtWidgets.QHBoxLayout()
    b_setup = QtWidgets.QPushButton("Set up Android")
    b_open = QtWidgets.QPushButton("Install an .apk…")
    b_fd = QtWidgets.QPushButton("Get F-Droid")
    b_sw = QtWidgets.QPushButton("Use software drawing")
    b_stop = QtWidgets.QPushButton("Stop Android")
    for b in (b_setup, b_open, b_fd, b_sw, b_stop):
        row.addWidget(b)
    lay.addLayout(row)
    b_setup.setEnabled(not st.get("initialized"))
    b_setup.clicked.connect(lambda: setup())
    b_open.clicked.connect(lambda: (lambda f: f and install_apk(f))(
        QtWidgets.QFileDialog.getOpenFileName(w, "Install an Android app", os.path.expanduser("~/Downloads"),
                                              "Android apps (*.apk)")[0]))
    b_fd.clicked.connect(get_fdroid)
    b_sw.clicked.connect(lambda: subprocess.run(["pkexec", HELPER, "--software"]))
    b_stop.clicked.connect(lambda: run([WAYDROID, "session", "stop"]))
    ui.log_event("window", "android")
    w.show()
    return QtWidgets.QApplication.instance().exec()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Android Apps: install and run Android apps with Waydroid.")
    ap.add_argument("file", nargs="?", help="an .apk to install")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--setup", action="store_true", help="download Android (asks first)")
    ap.add_argument("--start", action="store_true", help="start Android")
    ap.add_argument("--list", action="store_true", help="installed Android apps as JSON")
    ap.add_argument("--launch", metavar="PACKAGE")
    ap.add_argument("--fdroid", action="store_true")
    ap.add_argument("--yes", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    assume_yes = a.yes and ui.test_mode()
    if a.status:
        print(json.dumps({**status(), "software_rendering_needed": needs_software_rendering()}, indent=1))
        return 0
    if a.setup:
        return 0 if setup(assume_yes) else 1
    if a.start:
        return 0 if start_session() else 1
    if a.list:
        print(json.dumps(app_list(), indent=1))
        return 0
    if a.launch:
        return launch(a.launch)
    if a.fdroid:
        return get_fdroid()
    if a.file:
        return install_apk(a.file, assume_yes)
    return window()


if __name__ == "__main__":
    sys.exit(main())
