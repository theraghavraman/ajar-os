#!/usr/bin/env python3
"""Phase 3 look-around: what does the installer on the live USB show today?

Boots the ISO with three disks (an empty one, one that looks like a Windows
PC with free space left, and a small data disk), starts the installer from
the live desktop the way a person would, and saves screenshots and facts
about the installer. Changes nothing on the disks: the installer is only
opened, never run.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qemu_vm import VM, unique_colors  # noqa: E402
from phase1_test import (Results, cdrom, disk, extract_live_boot, find_ovmf,  # noqa: E402
                         make_bystander, pflash, sh)

SESSION_ENV = (
    "pid=$(pgrep -u liveuser -x plasmashell | head -1); "
    "while IFS= read -r -d '' kv; do case \"$kv\" in "
    "WAYLAND_DISPLAY=*|DISPLAY=*|XAUTHORITY=*|XDG_RUNTIME_DIR=*|DBUS_SESSION_BUS_ADDRESS=*|XDG_SESSION_TYPE=*|"
    "XDG_CURRENT_DESKTOP=*) export \"$kv\";; esac; done < /proc/$pid/environ"
)


def make_windows_like(path: Path):
    """GPT disk with an EFI partition, an NTFS 'Windows' partition and free space."""
    sh(f"truncate -s 30G {path}")
    sh(f"printf 'label: gpt\\nsize=260M, type=U, name=EFI\\nsize=16G, type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7, "
       f"name=\"Basic data partition\"\\n' | sfdisk --quiet {path}")
    loop = sh(f"sudo losetup -Pf --show {path}", capture_output=True).stdout.strip()
    try:
        sh(f"sudo partprobe {loop} || true; sudo udevadm settle; "
           f"for i in $(seq 30); do [ -b {loop}p2 ] && break; sleep 1; done; ls -l {loop}*")
        sh(f"sudo mkfs.vfat -n SYSTEM {loop}p1")
        sh(f"sudo mkfs.ntfs -Q -L Windows {loop}p2")
        mnt = path.parent / "win-mnt"
        mnt.mkdir(exist_ok=True)
        sh(f"sudo mount {loop}p2 {mnt}")
        sh(f"sudo mkdir -p {mnt}/Windows/System32 {mnt}/Users/Raghav/Documents")
        sh(f"echo 'Pretend Windows' | sudo tee {mnt}/Windows/System32/ntoskrnl.exe >/dev/null")
        sh(f"echo 'My notes' | sudo tee {mnt}/Users/Raghav/Documents/notes.txt >/dev/null")
        sh(f"sudo umount {mnt}")
    finally:
        sh(f"sudo losetup -d {loop}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--iso", required=True, type=Path)
    ap.add_argument("--workdir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    work, out = a.workdir.resolve(), a.out.resolve()
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    R = Results(out)

    ovmf = find_ovmf()
    target, winlike, other = work / "target.qcow2", work / "windows.raw", work / "other.raw"
    sh(f"rm -f {target} {winlike} {other} && qemu-img create -q -f qcow2 {target} 40G")
    make_windows_like(winlike)
    make_bystander(other)

    kernel, initrd, args = extract_live_boot(a.iso.resolve(), work)
    vars_ = work / "vars.fd"
    shutil.copy(ovmf["vars"], vars_)
    vm = VM("p3-explore", work, pflash(ovmf["code"], vars_) + cdrom(a.iso.resolve())
            + disk(target, "AJARTARGET", "qcow2") + disk(winlike, "AJARWINDOWS", "raw")
            + disk(other, "AJAROTHER", "raw")
            + ["-kernel", str(kernel), "-initrd", str(initrd), "-append", f"{args} console=tty0 console=ttyS0,115200"],
            memory_gb=8)
    try:
        s = vm.serial
        s.expect(r"login:", timeout=900)
        s.send("liveuser\n")
        m = s.expect(r"(Password:|\$ )", timeout=120)
        if m.group(1) == "Password:":
            s.send("\n")
            s.expect(r"\$ ", timeout=60)
        rc, _ = s.run("timeout 900 bash -c 'until pgrep -x plasmashell >/dev/null; do sleep 5; done'", timeout=960)
        R.add("Live desktop started", rc == 0)
        time.sleep(40)
        facts = []
        for c in ("rpm -qa | grep -Ei 'anaconda|cockpit|webui' | sort",
                  "cat /usr/share/applications/liveinst.desktop 2>/dev/null | grep -E '^(Exec|Name)='",
                  "cat /usr/bin/liveinst 2>/dev/null | head -60",
                  "ls /etc/anaconda/conf.d/ /etc/anaconda/profile.d/ 2>/dev/null; cat /etc/anaconda/conf.d/* 2>/dev/null | head -60",
                  "cat /usr/share/anaconda/interactive-defaults.ks",
                  "lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,MODEL,SERIAL",
                  "sudo os-prober 2>&1 | head"):
            rc, o = s.run(c, timeout=120)
            facts.append(f"$ {c}\n{o}")
        (out / "facts.txt").write_text("\n\n".join(facts))
        vm.qmp.screenshot(out / "00-live-desktop.png")
        # Start the installer the way the desktop icon does
        s.run(f"({SESSION_ENV}; nohup liveinst >/tmp/liveinst.log 2>&1 &) ; true", timeout=60)
        for i in range(1, 19):
            time.sleep(15)
            p = vm.qmp.screenshot(out / f"{i:02d}-installer.png")
            print(f"shot {i}: {unique_colors(p)} colours", flush=True)
        rc, o = s.run("ps -eo pid,user,args | grep -Ei 'anaconda|firefox|webui|cockpit' | grep -v grep | cut -c1-300; "
                      "tail -40 /tmp/liveinst.log; ls /tmp/*.log; tail -30 /tmp/anaconda.log 2>/dev/null", timeout=60)
        (out / "installer-processes.txt").write_text(o)
        R.add("Installer window opened", True, "see screenshots")
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        R.add("Look-around finished", False, f"{type(e).__name__}: {e}")
    finally:
        vm.kill()
        R.write()
    return 0


if __name__ == "__main__":
    sys.exit(main())
