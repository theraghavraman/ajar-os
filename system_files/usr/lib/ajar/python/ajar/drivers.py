"""Drivers: what hardware this computer has, and what it still needs.

- Graphics: Intel and AMD work out of the box (Mesa). For NVIDIA cards Ajar
  has NVIDIA versions of the KDE Plasma and GNOME systems, with NVIDIA's
  driver built in; this app offers to switch to one (one download, one
  restart, files and apps stay).
- Secure Boot: Fedora's start-up files are signed by Microsoft's key, so
  Ajar starts with Secure Boot on. NVIDIA's driver and a few Wi-Fi drivers
  are signed with Universal Blue's key, which the computer must be told to
  trust once ("enroll"); this app does that, with a one-time password.
- Wi-Fi, Bluetooth, printers, scanners and firmware updates are listed, with
  a button for each thing that needs attention.
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys

from . import desktops as dsk, ui

UBLUE_KEY = "/etc/pki/akmods/certs/akmods-ublue.der"
MOK_PASSWORD = "ajar1234"   # one-time; typed once in the blue key screen after a restart
VENDORS = {"10de": "NVIDIA", "1002": "AMD", "8086": "Intel", "1af4": "virtual (virtio)",
           "1234": "virtual (QEMU)", "15ad": "virtual (VMware)", "80ee": "virtual (VirtualBox)", "14e4": "Broadcom"}


def run(cmd, timeout=60, input_text=None):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, input=input_text)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(cmd, 1, "", str(e))


def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def pci_devices():
    out = []
    for dev in sorted(glob.glob("/sys/bus/pci/devices/*")):
        cls = read(f"{dev}/class")
        vendor = read(f"{dev}/vendor").replace("0x", "")
        drv = os.path.basename(os.path.realpath(f"{dev}/driver")) if os.path.exists(f"{dev}/driver") else None
        out.append({"slot": os.path.basename(dev), "class": cls, "vendor": vendor,
                    "device": read(f"{dev}/device").replace("0x", ""), "driver": drv})
    return out


def lspci_name(slot):
    r = run(["lspci", "-s", slot])
    return r.stdout.split(": ", 1)[-1].strip() if r.returncode == 0 else ""


def graphics():
    gpus = []
    for d in pci_devices():
        if d["class"].startswith("0x03"):
            gpus.append({**d, "maker": VENDORS.get(d["vendor"], d["vendor"]), "name": lspci_name(d["slot"])})
    return gpus


def wifi():
    out = []
    for d in pci_devices():
        if d["class"].startswith("0x0280"):
            out.append({**d, "maker": VENDORS.get(d["vendor"], d["vendor"]), "name": lspci_name(d["slot"])})
    return out


def secure_boot():
    r = run(["mokutil", "--sb-state"])
    on = "enabled" in r.stdout.lower()
    key = None
    if os.path.exists(UBLUE_KEY):
        t = run(["mokutil", "--test-key", UBLUE_KEY])
        key = "already enrolled" in (t.stdout + t.stderr).lower()
    pending = "pending" if run(["mokutil", "--list-new"]).stdout.strip() else None
    return {"enabled": on, "state": r.stdout.strip() or r.stderr.strip(), "ublue_key_enrolled": key,
            "enroll_pending": bool(pending)}


def printers():
    r = run(["lpstat", "-v"])
    return [line.split(":", 1)[0].replace("device for ", "") for line in r.stdout.splitlines() if line.startswith("device for")]


def bluetooth():
    # Without an adapter bluetoothctl waits for one, so look first.
    if not os.path.isdir("/sys/class/bluetooth") or not os.listdir("/sys/class/bluetooth"):
        return {"present": False}
    r = run(["bluetoothctl", "show"], timeout=10)
    if "Controller" not in r.stdout:
        return {"present": False}
    return {"present": True, "powered": "Powered: yes" in r.stdout}


def status(scan_scanners=False):
    gpus = graphics()
    st = {
        "graphics": gpus,
        "nvidia_card": any(g["vendor"] == "10de" for g in gpus),
        "nvidia_image": dsk.on_nvidia_image(),
        "nvidia_driver_loaded": os.path.isdir("/sys/module/nvidia"),
        "wifi": wifi(),
        "secure_boot": secure_boot(),
        "bluetooth": bluetooth(),
        "printers": printers(),
        "firmware_tool": bool(shutil.which("fwupdmgr")),
    }
    if scan_scanners:
        r = run(["scanimage", "-L"], timeout=60)
        st["scanners"] = [ln for ln in r.stdout.splitlines() if ln.startswith("device")]
    st["needs"] = needs(st)
    return st


def needs(st):
    """Plain sentences for what needs attention, with an action key."""
    out = []
    if st["nvidia_card"] and not st["nvidia_image"]:
        out.append(("nvidia", "This computer has an NVIDIA graphics card. Ajar's NVIDIA version has NVIDIA's "
                              "own driver, which is much faster for games and video."))
    if st["nvidia_image"] and st["secure_boot"]["enabled"] and st["secure_boot"]["ublue_key_enrolled"] is False:
        out.append(("enroll", "Secure Boot is on, so the computer must be told once to trust the key NVIDIA's "
                              "driver is signed with. Until then the NVIDIA driver can't load."))
    for w in st["wifi"]:
        if w["vendor"] == "14e4" and not w["driver"]:
            out.append(("broadcom", f"The Wi-Fi card ({w['name']}) needs Broadcom's driver, which is included "
                                    "but switched off; turning it on needs a restart."))
    return out


def enroll_key():
    """Ask the firmware to trust Universal Blue's key at the next restart."""
    if not os.path.exists(UBLUE_KEY):
        return 1, "The key file is missing."
    ok, _ = ui.ask("enroll-key", "Trust the driver key?",
                   "After you restart, a blue screen called “MOK management” appears. Choose “Enroll MOK”, "
                   f"then “Continue”, then “Yes”, type the password {MOK_PASSWORD} and choose “Reboot”. "
                   "This tells the computer to trust the key that NVIDIA's driver (and some Wi-Fi drivers) "
                   "are signed with. You only do this once.", yes="Get it ready", no="Cancel")
    if not ok:
        return 1, "Cancelled."
    cmd = (["pkexec"] if os.geteuid() else []) + ["mokutil", "--import", UBLUE_KEY]
    r = run(cmd, input_text=f"{MOK_PASSWORD}\n{MOK_PASSWORD}\n")
    ui.log_event("drivers", "enroll-key", rc=r.returncode)
    return r.returncode, (r.stdout + r.stderr).strip()


def use_nvidia(assume_yes=False):
    cat = dsk.load_catalog()
    here = dsk.current_id()
    d = next((x for x in cat["desktops"] if x["id"] == here), None)
    if not d or not d.get("nvidia_ref"):
        ui.message("nvidia-none", "NVIDIA", "There is no NVIDIA version of this desktop yet. KDE Plasma and "
                   "GNOME have one: switch to one of them first in the Desktops app.")
        return 1
    if not assume_yes:
        ok, _ = ui.ask("nvidia-switch", "Use NVIDIA's driver?",
                       f"Ajar will download the NVIDIA version of {d['name']} (about 3 GB) and use it after a "
                       "restart. Your files, apps and settings stay. If anything goes wrong, pick the "
                       "previous system in the startup menu.\n\nNVIDIA's driver is not open source; NVIDIA "
                       "allows it to be shared.", yes="Download it", no="Cancel")
        if not ok:
            return 1
    rc, out = ui.run_with_progress("nvidia-switch-progress", "Getting the NVIDIA version",
                                   "Downloading. You can keep working.",
                                   (["pkexec"] if os.geteuid() else []) + ["bootc", "switch", d["nvidia_ref"]])
    ui.log_event("drivers", "nvidia-switch", rc=rc, ref=d["nvidia_ref"])
    if rc == 0 and secure_boot()["enabled"] and secure_boot()["ublue_key_enrolled"] is False:
        enroll_key()
    return rc


def window():
    from PyQt6 import QtWidgets
    ui._qt()
    st = status()
    w = QtWidgets.QWidget()
    w.setWindowTitle("Drivers")
    w.resize(680, 480)
    lay = QtWidgets.QVBoxLayout(w)
    lines = []
    for g in st["graphics"]:
        lines.append(f"Graphics: {g['name'] or g['maker']} — driver: {g['driver'] or 'none'}")
    for x in st["wifi"]:
        lines.append(f"Wi-Fi: {x['name'] or x['maker']} — driver: {x['driver'] or 'none'}")
    sb = st["secure_boot"]
    lines.append("Secure Boot: " + ("on" if sb["enabled"] else "off"))
    bt = st["bluetooth"]
    lines.append("Bluetooth: " + ("on" if bt.get("powered") else ("off" if bt.get("present") else "not found")))
    lines.append("Printers: " + (", ".join(st["printers"]) or "none set up (most are found by themselves)"))
    info = QtWidgets.QLabel("\n".join(lines))
    info.setWordWrap(True)
    lay.addWidget(info)
    if not st["needs"]:
        lay.addWidget(QtWidgets.QLabel("Nothing needs your attention."))
    for key, text in st["needs"]:
        lab = QtWidgets.QLabel(text)
        lab.setWordWrap(True)
        lay.addWidget(lab)
        label = {"nvidia": "Use NVIDIA's driver…", "enroll": "Trust the driver key…",
                 "broadcom": "Turn on the Broadcom driver…"}[key]
        b = QtWidgets.QPushButton(label)
        if key == "nvidia":
            b.clicked.connect(lambda: use_nvidia())
        elif key == "enroll":
            b.clicked.connect(lambda: ui.message("enroll-result", "Drivers", enroll_key()[1] or
                                                 "Ready: restart the computer and follow the blue screen."))
        else:
            b.clicked.connect(lambda: subprocess.Popen(["konsole", "-e", "ujust", "configure-broadcom-wl"]))
        lay.addWidget(b)
    row = QtWidgets.QHBoxLayout()
    for label, cmd in (("Printers…", ["kcmshell6", "kcm_printer_manager"] if shutil.which("kcmshell6") else ["system-config-printer"]),
                       ("Scanners…", ["skanpage"] if shutil.which("skanpage") else ["simple-scan"]),
                       ("Check for firmware updates…", ["plasma-discover", "--mode", "update"] if shutil.which("plasma-discover")
                        else ["gnome-software", "--mode", "updates"])):
        b = QtWidgets.QPushButton(label)
        b.clicked.connect(lambda _=False, c=cmd: subprocess.Popen(c, start_new_session=True))
        row.addWidget(b)
    lay.addLayout(row)
    lay.addStretch(1)
    ui.log_event("window", "drivers")
    w.show()
    return QtWidgets.QApplication.instance().exec()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Drivers: graphics, Secure Boot, Wi-Fi, Bluetooth, printers, scanners.")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--scanners", action="store_true", help="with --status: also look for scanners (slow)")
    ap.add_argument("--use-nvidia", action="store_true")
    ap.add_argument("--enroll-key", action="store_true")
    ap.add_argument("--yes", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.status:
        print(json.dumps(status(a.scanners), indent=1))
        return 0
    if a.use_nvidia:
        return use_nvidia(a.yes and ui.test_mode())
    if a.enroll_key:
        rc, out = enroll_key()
        print(out)
        return rc
    return window()


if __name__ == "__main__":
    sys.exit(main())
