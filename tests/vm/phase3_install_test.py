#!/usr/bin/env python3
"""Phase 3 virtual machine test for Ajar's installer.

Boots the live ISO with three disks:
  A  "AJARTARGET"  empty, 50 GB
  B  "AJARWINDOWS" looks like a Windows PC: EFI + NTFS partitions, 45 GB unused
  C  "AJAROTHER"   a small data disk that must never change

and checks, using Ajar's installer (ajar-installer) the way the install icon
starts it:
  1. it lists every disk with its name, size and contents, and never offers
     the live USB;
  2. with no disk picked it stops and changes nothing;
  3. "install beside" on B keeps B's Windows partitions byte for byte;
  4. "erase" with encryption on A gives an encrypted install;
  5. "partition it myself" opens Fedora's installer offered only the picked disk;
  6. disk C is unchanged after everything;
  7. both installed systems start (A after typing its passphrase) and reach
     KDE's first-start setup.
Screenshots of the installer window are saved for the report.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qemu_vm import VM, TestFailure, sha256, unique_colors  # noqa: E402
from phase1_test import (Results, cdrom, disk, extract_live_boot, find_ovmf,  # noqa: E402
                         make_bystander, pflash, sh)

PASSPHRASE = "ajar-disk-passphrase"
HOME = "/var/home/liveuser"
LOG = f"{HOME}/.local/share/ajar/test/log.jsonl"
ANS = f"{HOME}/.local/share/ajar/test/answers.json"
SESSION_ENV = (
    "pid=$(pgrep -u liveuser -x plasmashell | head -1); "
    "while IFS= read -r -d '' kv; do case \"$kv\" in "
    "WAYLAND_DISPLAY=*|DISPLAY=*|XAUTHORITY=*|XDG_RUNTIME_DIR=*|DBUS_SESSION_BUS_ADDRESS=*|XDG_SESSION_TYPE=*|"
    "XDG_CURRENT_DESKTOP=*) export \"$kv\";; esac; done < /proc/$pid/environ"
)
DESKTOP_COLOURS = 1500


def make_windows_like(path: Path):
    sh(f"rm -f {path} && truncate -s 60G {path}")
    sh(f"printf 'label: gpt\\nsize=260M, type=U, name=EFI\\nsize=14G, type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7, "
       f"name=\"Basic data partition\"\\n' | sfdisk --quiet {path}")
    loop = sh(f"sudo losetup -Pf --show {path}", capture_output=True).stdout.strip()
    try:
        sh(f"sudo udevadm settle; for i in $(seq 30); do [ -b {loop}p2 ] && break; sleep 1; done")
        sh(f"sudo mkfs.vfat -n SYSTEM {loop}p1")
        sh(f"sudo mkfs.ntfs -Q -L Windows {loop}p2")
        mnt = path.parent / "win-mnt"
        mnt.mkdir(exist_ok=True)
        sh(f"sudo mount {loop}p2 {mnt}")
        sh(f"sudo mkdir -p {mnt}/Windows/System32 {mnt}/Users/Raghav/Documents")
        sh(f"echo 'My notes' | sudo tee {mnt}/Users/Raghav/Documents/notes.txt >/dev/null")
        sh(f"sudo dd if=/dev/urandom of={mnt}/Users/Raghav/Documents/photo.bin bs=1M count=32 status=none")
        sh(f"sudo umount {mnt}")
        sh(f"sudo mount {loop}p1 {mnt} && sudo mkdir -p {mnt}/EFI/Microsoft/Boot && "
           f"echo bootmgr | sudo tee {mnt}/EFI/Microsoft/Boot/bootmgfw.efi >/dev/null && sudo umount {mnt}")
    finally:
        sh(f"sudo losetup -d {loop}")


def win_state(live):
    """sha256 of the NTFS partition, and of Windows' boot file on the EFI partition
    (Ajar adds its own boot files there, as Fedora does; Windows' must stay)."""
    rc, out = live.run("sudo sha256sum /dev/disk/by-id/virtio-AJARWINDOWS-part2 | cut -c1-64; "
                       "sudo mkdir -p /mnt/esp && sudo mount -o ro /dev/disk/by-id/virtio-AJARWINDOWS-part1 /mnt/esp && "
                       "sha256sum /mnt/esp/EFI/Microsoft/Boot/bootmgfw.efi | cut -c1-64; sudo umount /mnt/esp", timeout=900)
    return [x[:16] for x in out.split() if len(x) == 64]


class Live:
    """One boot of the live USB, logged in on the serial console as liveuser."""

    def __init__(self, name, a, ovmf, disks, work):
        kernel, initrd, args = extract_live_boot(a.iso, work)
        vars_ = work / f"vars-{name}.fd"
        shutil.copy(ovmf["vars"], vars_)
        self.vm = VM(name, work, pflash(ovmf["code"], vars_) + cdrom(a.iso) + disks
                     + ["-kernel", str(kernel), "-initrd", str(initrd), "-append",
                        f"{args} console=tty0 console=ttyS0,115200"], memory_gb=8)
        s = self.s = self.vm.serial
        s.expect(r"login:", timeout=900)
        s.send("liveuser\n")
        m = s.expect(r"(Password:|\$ )", timeout=120)
        if m.group(1) == "Password:":
            s.send("\n")
            s.expect(r"\$ ", timeout=60)
        s.run("timeout 900 bash -c 'until pgrep -x plasmashell >/dev/null; do sleep 5; done'", timeout=960)
        time.sleep(30)

    def run(self, cmd, timeout=300):
        rc, out = self.s.run(cmd, timeout=timeout)
        # drop the echoed command (and the shell's 3008 marks around it) and terminal escape codes
        # (the shell's OSC 3008 marks sit at the start of the first output line)
        out = re.sub(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)", "", out)
        out = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", out)
        lines = [ln for ln in out.splitlines() if "-RC=$?-END" not in ln]
        return rc, "\n".join(lines)

    def events(self, kind):
        rc, out = self.run(f"grep -h '\"kind\": \"{kind}\"' {LOG} 2>/dev/null | tail -5")
        evs = []
        for ln in out.splitlines():
            ln = ln[ln.find("{"):]
            try:
                evs.append(json.loads(ln))
            except ValueError:
                pass
        return evs

    def answers(self, **ans):
        text = json.dumps({"installer": ans})
        self.run(f"mkdir -p $(dirname {ANS}); cat > {ANS} <<'EOF'\n{text}\nEOF\nrm -f {LOG}; sudo mkdir -p /etc/ajar; "
                 "sudo touch /etc/ajar/test-mode")

    def close(self):
        try:
            self.s.send("sudo systemctl poweroff\n")
            self.vm.wait_exit(180)
        except TestFailure:
            pass
        self.vm.kill()


def boot_installed(name, ovmf, work, disks, out, R, label, passphrase=None):
    vars_ = work / f"vars-{name}.fd"
    shutil.copy(ovmf["vars_sb"], vars_)
    vm = VM(name, work, pflash(ovmf["code_sb"], vars_) + disks, no_reboot=False)
    try:
        best, shots = 0, []
        for i in range(30):          # up to 10 minutes
            time.sleep(20)
            png = vm.qmp.screenshot(out / f"{name}-{i:02d}.png")
            shots.append(png)
            c = unique_colors(png)
            best = max(best, c)
            if passphrase and i in (3, 6, 9, 12) and c < DESKTOP_COLOURS:
                vm.qmp.type_text(passphrase)
                vm.qmp.send_keys(["ret"])
            if c >= DESKTOP_COLOURS and i >= 4:
                time.sleep(20)
                final = vm.qmp.screenshot(out / f"{name}-first-start.png")
                # Look at KDE's first-start setup: press Enter a few times and keep pictures
                for k in range(4):
                    vm.qmp.send_keys(["ret"])
                    time.sleep(6)
                    vm.qmp.screenshot(out / f"{name}-first-start-{k + 1}.png")
                R.add(f"{label}: starts and shows a graphical screen", True,
                      f"{unique_colors(final)} colours after {(i + 1) * 20}s")
                return True
        R.add(f"{label}: starts and shows a graphical screen", False, f"best {best} colours in 10 minutes")
        return False
    finally:
        vm.kill()
        for p in list(out.glob(f"{name}-[0-9][0-9].png"))[:-3]:
            p.unlink()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--iso", required=True, type=Path)
    ap.add_argument("--workdir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.iso = a.iso.resolve()
    work, out = a.workdir.resolve(), a.out.resolve()
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    R = Results(out)
    ovmf = find_ovmf()
    A, B, C = work / "a.qcow2", work / "b.raw", work / "c.raw"
    sh(f"rm -f {A} && qemu-img create -q -f qcow2 {A} 50G")
    make_windows_like(B)
    make_bystander(C)
    c_sum = sha256(C)
    disks = (disk(A, "AJARTARGET", "qcow2") + disk(B, "AJARWINDOWS", "raw") + disk(C, "AJAROTHER", "raw"))
    live = None
    try:
        # ---------------------------------------------------------- live boot 1
        live = Live("p3-live1", a, ovmf, disks, work)
        # Before anything else uses sudo (a password typed earlier is remembered
        # for a while, which hid this until phase 7): the installer and Rescue
        # run their administrator steps with "sudo -n" and pkexec.
        rc, adm = live.run("sudo -n true && echo SUDO-$((40+2)); pkexec true && echo PKEXEC-$((40+2))", timeout=120)
        R.add("A fresh USB session can do the installer's and Rescue's administrator steps without a password",
              "SUDO-42" in adm and "PKEXEC-42" in adm, adm.strip()[-200:])
        rc, listing = live.run("ajar-installer --list", timeout=300)
        (out / "installer-list.txt").write_text(listing)
        rc, js = live.run("ajar-installer --list --json", timeout=300)
        try:
            found = json.loads(js[js.find("\n[") + 1 if js.find("\n[") >= 0 else js.find("["):])
        except ValueError:
            found = []
        serials = {d.get("serial"): d for d in found}
        ok = {"AJARTARGET", "AJARWINDOWS", "AJAROTHER"} <= set(serials) and \
            "NTFS" in listing and "Windows" in listing and "KEEPME" in listing and "not used" in listing
        R.add("Installer lists every disk with its name, size and contents", ok, listing[:600])
        live_usb = [d for d in found if d.get("is_live_usb")]
        R.add("The live USB itself is never offered", all(d["serial"] not in ("AJARTARGET", "AJARWINDOWS", "AJAROTHER")
                                                           for d in live_usb), json.dumps(live_usb)[:200])
        # The installer window, as a person sees it (before test mode is switched on)
        live.run(f"({SESSION_ENV}; nohup ajar-installer >/tmp/ajar-installer.log 2>&1 &); true")
        time.sleep(25)
        p = live.vm.qmp.screenshot(out / "10-installer-pick-disk.png")
        R.add("Installer window opens with no disk picked", unique_colors(p) > 300,
              "see 10-installer-pick-disk.png", required=False)
        live.run("pkill -f '[a]jar-installer'; true")
        # Pictures of the later steps for the install guide. A preview opens the
        # window already at that step and never installs anything.
        for name, prev in (("11-installer-disk-picked", "disk:AJARTARGET"),
                           ("12-installer-how", "how:AJARTARGET:erase"),
                           ("12b-installer-how-beside", "how:AJARWINDOWS:beside"),
                           ("12c-installer-confirm", "confirm:AJARTARGET:erase"),
                           ("12d-installer-confirm-beside", "confirm:AJARWINDOWS:beside")):
            live.run(f"({SESSION_ENV}; nohup ajar-installer --preview {prev} >/tmp/ajar-preview.log 2>&1 &); true")
            time.sleep(20)
            live.vm.qmp.screenshot(out / f"{name}.png")
            live.run("pkill -f '[a]jar-installer'; sleep 2; true")

        # Nothing picked: stop without touching a disk
        b_before = win_state(live)
        live.answers(mode="erase", confirm=True)          # no disk named
        rc, _ = live.run("ajar-installer; echo rc=$?", timeout=300)
        stopped = live.events("installer-stopped")
        R.add("With no disk picked, the installer stops and installs nothing", bool(stopped) and not live.events("installer-done"),
              json.dumps(stopped)[:200])

        # Manual: Fedora's installer, offered only the picked disk
        live.run("rm -f /etc/ajar/test-mode 2>/dev/null; sudo rm -f /etc/ajar/test-mode")
        live.run(f"({SESSION_ENV}; nohup python3 -c \"import sys; sys.path.insert(0,'/usr/lib/ajar/python'); "
                 "from ajar import diskinstall as di, installwizard as w; "
                 "d=[x for x in di.disks() if x['serial']=='AJARWINDOWS'][0]; w.run_manual(d)\" "
                 ">/tmp/manual.log 2>&1 &); true")
        time.sleep(120)
        live.vm.qmp.screenshot(out / "13-manual-fedora-installer.png")
        rc, ks = live.run("cat /usr/share/anaconda/interactive-defaults.ks; "
                          "sudo grep -h -i -E 'ignoredisk|ignored disks|exclusive|only.use' /tmp/anaconda.log /tmp/storage.log "
                          "2>/dev/null | head -5")
        R.add("Partition it myself: Fedora's installer opens, offered only the picked disk",
              "ignoredisk --only-use=disk/by-id/virtio-AJARWINDOWS" in ks, ks[-500:])
        live.run("sudo pkill -f '[a]naconda'; pkill -f '[f]irefox'; sleep 10; pkill -f '[r]un_manual'; true")
        time.sleep(10)
        rc, ks2 = live.run("grep -c ignoredisk /usr/share/anaconda/interactive-defaults.ks")
        R.add("Partition it myself: the installer's defaults are put back afterwards", ks2.strip().endswith("0"), ks2,
              required=False)
        live.close()
        live = None

        # ---------------------------------------------------------- live boot 2: install beside
        live = Live("p3-live2", a, ovmf, disks, work)
        live.answers(disk_serial="AJARWINDOWS", mode="beside", encrypt=False, confirm=True)
        rc, _ = live.run("ajar-installer; echo rc=$?", timeout=5400)
        check = live.events("installer-beside-check")
        done = live.events("installer-done")
        R.add("Install beside Windows: offered because the disk has enough unused space",
              bool(check) and check[-1].get("possible"), json.dumps(check)[:300])
        R.add("Install beside Windows: installer finished", bool(done) and done[-1].get("ok"),
              (done[-1].get("tail", "") if done else "no result")[-400:])
        b_after = win_state(live)
        R.add("Install beside Windows: the Windows partition is unchanged, byte for byte, and Windows' boot file is still there",
              len(b_before) == 2 and b_before == b_after, f"before {b_before} after {b_after}")
        rc, parts = live.run("lsblk -o NAME,SIZE,FSTYPE,LABEL /dev/disk/by-id/virtio-AJARWINDOWS")
        R.add("Install beside Windows: Ajar's partitions are in the unused space", "btrfs" in parts, parts)
        live.close()
        live = None

        # ---------------------------------------------------------- live boot 3: erase + encrypt
        live = Live("p3-live3", a, ovmf, disks, work)
        live.answers(disk_serial="AJARTARGET", mode="erase", encrypt=True, passphrase=PASSPHRASE, confirm=True)
        rc, _ = live.run("ajar-installer; echo rc=$?", timeout=5400)
        conf = live.events("installer-confirm")
        done = live.events("installer-done")
        R.add("Erase: the confirmation names the disk and says it will be erased",
              bool(conf) and "will be erased" in conf[-1].get("text", "") and "No other disk" in conf[-1].get("text", ""),
              (conf[-1].get("text", "") if conf else "")[:300])
        R.add("Erase with encryption: installer finished", bool(done) and done[-1].get("ok"),
              (done[-1].get("tail", "") if done else "no result")[-400:])
        rc, luks = live.run("lsblk -o NAME,SIZE,FSTYPE /dev/disk/by-id/virtio-AJARTARGET")
        R.add("Erase with encryption: the disk is encrypted (LUKS)", "crypto_LUKS" in luks, luks)
        rc, ks_left = live.run("sudo ls /run/ajar-installer/ 2>&1")
        R.add("The passphrase is not left behind in a file", "ajar-install.ks" not in ks_left, ks_left)
        b_after2 = win_state(live)
        R.add("Erasing disk A left disk B's Windows partition unchanged", b_after2 == b_before, f"{b_after2}")
        live.close()
        live = None
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        R.add("Installer test ran to the end", False, f"{type(e).__name__}: {e}")
    finally:
        if live:
            live.vm.kill()
    R.add("The disk that was never picked is unchanged after everything", sha256(C) == c_sum, "")

    # ---------------------------------------------------------- the installed systems start
    try:
        boot_installed("p3-boot-a", ovmf, work, disk(A, "AJARTARGET", "qcow2"), out, R,
                       "Encrypted install on A (after typing the passphrase)", passphrase=PASSPHRASE)
        boot_installed("p3-boot-b", ovmf, work, disk(B, "AJARWINDOWS", "raw"), out, R,
                       "Install beside Windows on B")
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        R.add("Installed systems start", False, f"{type(e).__name__}: {e}")
    R.write()
    return 0


if __name__ == "__main__":
    sys.exit(main())
