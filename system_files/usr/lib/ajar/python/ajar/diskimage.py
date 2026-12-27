"""ajar-disk-image: open disk images (.iso, .img, virtual machine disks)."""
import argparse
import os
import re
import subprocess
import time

from . import ui

VM_DISKS = (".qcow2", ".qcow", ".vhd", ".vhdx", ".vmdk", ".vdi")


def udisks(*args):
    # Allowed without a password for the person at the computer (udisks'
    # rules); otherwise the desktop asks for it.
    try:
        return subprocess.run(["udisksctl", *args], capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.SubprocessError) as e:
        return subprocess.CompletedProcess(args, 1, "", str(e))


def mount_image(path):
    r = udisks("loop-setup", "-r", "-f", path)
    m = re.search(r"as (/dev/loop\d+)", r.stdout)
    if not m:
        return None, r.stdout + r.stderr
    loop = m.group(1)
    time.sleep(2)
    names = subprocess.run(["lsblk", "-nrpo", "NAME,FSTYPE,MOUNTPOINT", loop], capture_output=True,
                           text=True).stdout.splitlines()
    mounts = []
    for line in names:
        parts = line.split(" ")
        dev, fstype = parts[0], parts[1] if len(parts) > 1 else ""
        mp = parts[2] if len(parts) > 2 else ""
        if not fstype:
            continue
        if not mp:
            r = udisks("mount", "-b", dev, "-o", "ro")
            mm = re.search(r"at (/\S+)", r.stdout)
            mp = mm.group(1) if mm else ""
        if mp:
            mounts.append(mp.replace("\\x20", " "))
    return mounts, ""


def main(argv=None):
    p = argparse.ArgumentParser(prog="ajar-disk-image")
    p.add_argument("file")
    a = p.parse_args(argv)
    path = os.path.realpath(a.file)
    name = os.path.basename(path)
    if path.lower().endswith(VM_DISKS):
        choice = ui.choose(
            "disk-vm", f"Open {name}?",
            f"{name} is a virtual machine disk. GNOME Boxes can start it. Ajar can install "
            "GNOME Boxes from Flathub.", [("boxes", "Start it with GNOME Boxes")])
        if choice == "boxes":
            if subprocess.run(["flatpak", "info", "org.gnome.Boxes"], capture_output=True).returncode:
                rc, _ = ui.run_with_progress("install-boxes", "Installing GNOME Boxes",
                                             "Downloading GNOME Boxes from Flathub.",
                                             ["flatpak", "install", "--user", "-y", "--noninteractive",
                                              "flathub", "org.gnome.Boxes"])
                if rc:
                    return 1
            subprocess.Popen(["flatpak", "run", "org.gnome.Boxes", path], start_new_session=True)
        return 0
    choice = ui.choose(
        "disk-image", f"Open {name}?",
        f"{name} is a disk image. You can look at the files inside it, or write it to a USB "
        "stick (for example to install a system from it).",
        [("browse", "Show the files inside"), ("write", "Write it to a USB stick")])
    if choice == "browse":
        mounts, err = mount_image(path)
        ui.log_event("disk-mounted", "disk-mounted", mounts=mounts)
        if not mounts:
            ui.message("disk-mount-failed", "Couldn't open the image",
                       "Ajar couldn't find files it can read inside this image.",
                       details=err, level="error")
            return 1
        if not ui.test_mode():
            subprocess.Popen(["xdg-open", mounts[0]], start_new_session=True)
    elif choice == "write":
        if not ui.test_mode():
            subprocess.Popen(["mediawriter"], start_new_session=True)
        ui.message("disk-write", "Fedora Media Writer is opening",
                   f"Choose \"Select .iso file\", pick {name}, then choose your USB stick. "
                   "Everything on the USB stick will be erased.")
    return 0
