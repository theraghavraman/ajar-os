#!/usr/bin/env python3
"""VM test for the adversarial-test fixes (AJAR-03, 06, 07, 11, 12, 13, 14).

Runs on the ISO from an earlier "Build and test the live ISO" run:

Live USB, in a 4 GB VM (the documented minimum, AJAR-14):
  - a keyboard layout and language are set from the first boot (AJAR-07);
  - the firewall's default zone and what listens on the network (AJAR-11);
  - failed units, boot time and free memory at the desktop (AJAR-12/13/14);
  - switching the layout to German makes the installer's kickstart say so
    (AJAR-03/07).
Install, still at 4 GB: Ajar's own kickstart (di.kickstart, so keyboard and
language come from the live session), encrypted, with the test's user and SSH
key added. If the install fails at 4 GB it is tried once more at 8 GB.
Installed system (SELinux enforcing, as a real install):
  - the disk unlocks only when the passphrase is typed with the German layout
    (the passphrase "zyzy1234" is typed as the US keys "yzyz1234"; on a US
    layout those would spell something else) (AJAR-03);
  - SELinux is enforcing, and after a desktop login there are no denials for
    Ajar's own programs (AJAR-06); every denial is saved for the report;
  - no failed units, boot time, firewall zone and listening sockets
    (AJAR-11/12/13).
Writes results.md/json, avc.txt and the measured numbers to --out.
"""
from __future__ import annotations

import argparse
import json
import re
import secrets
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qemu_vm import VM, TestFailure  # noqa: E402
from phase1_test import (SSH, SSH_PORT, Results, cdrom, disk, extract_live_boot,  # noqa: E402
                         find_ovmf, pflash, sh)

TARGET = "AJARTARGET"
KS_SERIAL = "AJARTESTKS"
PASSPHRASE = "zyzy1234"          # what is stored in LUKS
TYPED_ON_US_KEYS = "yzyz1234"    # the same keys, as a US keyboard names them (German swaps y and z)
# Ajar's own programs, and files Ajar's installer writes (AJAR-06)
AJAR_PATHS = ("/usr/lib/ajar", "/usr/libexec/ajar", "/usr/bin/ajar", "ajar-", "xorg.conf.d/00-keyboard.conf",
              "vconsole.conf", "locale.conf", 'name="journal"')


def test_extra_ks(pubkey: str, password_hash: str) -> str:
    """Added to Ajar's own kickstart for the test only: a user with the test's
    SSH key, SSH on, and the user logged in to the desktop automatically so
    the desktop session runs under SELinux too."""
    return f"""
# ---- Added by the fixes VM test ----
user --name=tester --groups=wheel --iscrypted --password={password_hash}
sshkey --username=tester "{pubkey}"
services --enabled=sshd

%post
echo 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/90-ajar-test
chmod 0440 /etc/sudoers.d/90-ajar-test
mkdir -p /etc/sddm.conf.d
printf '[Autologin]\\nUser=tester\\nSession=plasma\\n' > /etc/sddm.conf.d/90-ajar-test.conf
%end
"""


class Live:
    def __init__(self, name, iso, ovmf, disks, work, memory_gb):
        kernel, initrd, args = extract_live_boot(iso, work)
        vars_ = work / f"vars-{name}.fd"
        shutil.copy(ovmf["vars"], vars_)
        self.vm = VM(name, work, pflash(ovmf["code"], vars_) + cdrom(iso) + disks
                     + ["-kernel", str(kernel), "-initrd", str(initrd), "-append",
                        f"{args} console=tty0 console=ttyS0,115200"], memory_gb=memory_gb)
        s = self.s = self.vm.serial
        s.expect(r"login:", timeout=900)
        s.send("liveuser\n")
        m = s.expect(r"(Password:|\$ )", timeout=120)
        if m.group(1) == "Password:":
            s.send("\n")
            s.expect(r"\$ ", timeout=60)
        s.run("timeout 900 bash -c 'until pgrep -x plasmashell >/dev/null; do sleep 5; done'", timeout=960)
        # no pager (it waits for a key on the serial console) and no colours
        s.run("export SYSTEMD_PAGER=cat PAGER=cat SYSTEMD_COLORS=0 NO_COLOR=1", timeout=30)
        time.sleep(60)

    def run(self, cmd, timeout=300):
        rc, out = self.s.run(cmd, timeout=timeout)
        out = re.sub(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)", "", out)
        out = re.sub(r"\x1b\[[0-9;:?]*[A-Za-z]", "", out)
        return rc, "\n".join(ln for ln in out.splitlines() if "-RC=$?-END" not in ln)

    def close(self):
        try:
            if self.vm.running():
                self.s.run("sync; sudo umount /run/ajartest 2>/dev/null; sync", timeout=120)
                self.s.send("sudo systemctl poweroff\n")
                self.vm.wait_exit(180)
        except (TestFailure, OSError):
            pass
        self.vm.kill()


def field(text, name):
    m = re.search(rf"^\s*{re.escape(name)}:\s*(.*)$", text, re.M)
    return m.group(1).strip() if m else ""


def live_checks(live, R, out):
    rc, loc = live.run("localectl status")
    rc2, files = live.run("for f in /etc/vconsole.conf /etc/locale.conf /etc/X11/xorg.conf.d/00-keyboard.conf; do "
                          "echo \"== $f\"; ls -lZ $f; cat $f; done; cat ~/.config/kxkbrc; pgrep -af ajar-welcome; "
                          "journalctl -b -u systemd-localed --no-pager | tail -5; journalctl --user -b --no-pager "
                          "| grep -i -E 'kxkb|keyboard|ajar-live' | tail -10")
    (out / "live-localectl.txt").write_text(loc + "\n\n" + files)
    layout, lang = field(loc, "X11 Layout"), field(loc, "System Locale")
    R.add("AJAR-07: the live USB has a keyboard layout and a language from the first boot",
          bool(re.fullmatch(r"[a-z]{2,3}(,[a-z]{2,3})*", layout)) and "LANG=en_US.UTF-8" in lang,
          f"X11 Layout {layout!r}, VC Keymap {field(loc, 'VC Keymap')!r}, {lang}")

    rc, fw = live.run("sudo firewall-cmd --get-default-zone; sudo firewall-cmd --list-all; sudo ss -tulpnH")
    (out / "live-network.txt").write_text(fw)
    R.add("AJAR-11: the live USB's default firewall zone is Ajar's", fw.strip().splitlines()[0:1] == ["ajar"]
          or "\najar\n" in f"\n{fw}\n", fw[:300])

    rc, failed = live.run("systemctl --failed --no-legend --plain; echo ---; systemctl --user --failed --no-legend --plain")
    (out / "live-failed-units.txt").write_text(failed)
    R.add("AJAR-12: no failed Ajar units and no bootloader-update failure on the live USB",
          "bootloader-update" not in failed and "ajar" not in failed, failed.strip()[:400] or "none")

    rc, why = live.run("journalctl --user -b -u plasma-ksplash --no-pager | tail -20; "
                       "sudo journalctl -b -u bootloader-update --no-pager | tail -10; "
                       "stat -c '%n %y' /usr /etc/.updated /var/.updated 2>&1", timeout=120)
    (out / "live-failed-units-why.txt").write_text(why)
    rc, boot = live.run("systemd-analyze; systemd-analyze blame --no-pager | head -15; "
                        "systemd-analyze critical-chain --no-pager | head -20")
    (out / "live-boot-time.txt").write_text(boot)
    R.add("AJAR-13 (live USB, for information): boot time", True, boot.strip()[:400], required=False)
    R.add("AJAR-13: ldconfig no longer runs at every live start", "ldconfig.service" not in boot, boot.strip()[:200])

    rc, mem = live.run("free -m")
    (out / "live-memory.txt").write_text(mem)
    avail = re.search(r"^Mem:\s+\d+\s+\d+\s+\d+\s+\d+\s+\d+\s+(\d+)", mem, re.M)
    R.add("AJAR-14: the live desktop at 4 GB keeps at least 1 GB available", bool(avail) and int(avail.group(1)) >= 1024,
          mem.strip()[:300])

    rc, avc_all = live.run("sudo journalctl -b --no-pager | grep 'avc:  denied' > /tmp/live-avc.txt; "
                           "wc -l < /tmp/live-avc.txt; grep -o 'tcontext=[^ ]*' /tmp/live-avc.txt | sort | uniq -c "
                           "| sort -rn | head -15; grep -o 'comm=\"[^\"]*\"' /tmp/live-avc.txt | sort | uniq -c "
                           "| sort -rn | head -15", timeout=120)
    (out / "live-avc-summary.txt").write_text(avc_all)
    rc, avc = live.run("sudo journalctl -b -k --no-pager | grep -c 'avc:  denied' ; getenforce")
    R.add("AJAR-06 (live USB runs permissive on purpose, for information): AVC denials this boot", True,
          avc.strip()[:200], required=False)


def keyboard_check(live, R, out):
    """Switch the live session to German the way the installer's list does,
    and check the kickstart copies it."""
    live.run("ajar-welcome --set-keyboard de", timeout=120)
    rc, loc = live.run("localectl status")
    rc, ks = live.run(
        "python3 -c \"import sys; sys.path.insert(0,'/usr/lib/ajar/python'); "
        "from ajar import diskinstall as di; "
        f"d=[x for x in di.disks() if x['serial']=='{TARGET}'][0]; "
        "print(di.kickstart(d,'erase',True,'x'))\" | grep -E '^(lang|keyboard) '")
    (out / "kickstart-after-german.txt").write_text(loc + "\n----\n" + ks)
    R.add("AJAR-03/07: after choosing German, the install kickstart uses the German keyboard",
          "--xlayouts='de" in ks and "keyboard us" not in ks, ks.strip()[:300])


def install(live, R, label, img):
    """Ajar's own kickstart (keyboard and language from the live session) plus
    the test's user, installed by Anaconda from the live session."""
    live.run("sudo mkdir -p /run/ajartest && sudo mount -o rw LABEL=AJARTEST /run/ajartest", timeout=60)
    live.run(
        "python3 - <<'PY'\n"
        "import sys\n"
        "sys.path.insert(0, '/usr/lib/ajar/python')\n"
        "from ajar import diskinstall as di\n"
        f"d = [x for x in di.disks() if x['serial'] == '{TARGET}'][0]\n"
        f"ks = di.kickstart(d, 'erase', True, '{PASSPHRASE}')\n"
        "extra = open('/run/ajartest/extra.ks').read()\n"
        "inc = '%include /usr/share/anaconda/ajar-payload.ks'\n"
        "ks = ks.replace(inc, extra + '\\n' + inc)\n"
        "open('/tmp/ks-full.cfg', 'w').write(ks)\n"
        "PY\n"
        "sudo cp /tmp/ks-full.cfg /run/ajartest/ks-full.cfg; grep -E '^(lang|keyboard|autopart)' /tmp/ks-full.cfg "
        "| sed 's/--passphrase=.*/--passphrase=(hidden)/'", timeout=120)
    live.run("sudo mkdir -p /run/ajartest/logs; (while sleep 5; do sudo cp -f /tmp/*.log /run/ajartest/logs/ "
             "2>/dev/null; sync; done) >/dev/null 2>&1 & true", timeout=30)
    live.s.send("sudo bash -c 'anaconda --cmdline --kickstart /run/ajartest/ks-full.cfg </dev/null "
                ">/run/ajartest/anaconda-console.log 2>&1; echo ANACONDA-EXIT=$?'\n")
    t0 = time.time()
    try:
        m = live.s.expect(r"ANACONDA-EXIT=(\d+)", timeout=5400)
        ok = m.group(1) == "0"
        detail = f"anaconda exited with {m.group(1)} after {int(time.time() - t0)}s"
    except TestFailure as e:
        ok, detail = False, f"{e} (the live system stopped during the install)"
        # Anaconda may restart the computer at the very end (the VM then stops)
        time.sleep(5)
        tmp = live.vm.dir / "console-check.log"
        subprocess.run(["mcopy", "-n", "-i", str(img), "::anaconda-console.log", str(tmp)], check=False)
        if tmp.exists() and "Installation complete" in tmp.read_text(errors="replace"):
            ok, detail = True, "the installer reported 'Installation complete' and restarted the computer"
    R.add(label, ok, detail, required=False)
    return ok


def boot_installed(R, out, work, ovmf, key, memory_gb=4):
    vars_ = work / "vars-installed.fd"
    shutil.copy(ovmf["vars_sb"], vars_)
    vm = VM("fix-installed", work, pflash(ovmf["code_sb"], vars_) + disk(work / "target.qcow2", TARGET, "qcow2")
            + ["-netdev", f"user,id=n0,hostfwd=tcp:127.0.0.1:{SSH_PORT}-:22", "-device", "virtio-net-pci,netdev=n0"],
            memory_gb=memory_gb, no_reboot=False)
    ssh = SSH(key, user="tester")
    # SSH runs commands without a terminal, so no pager or colours there
    try:
        up = False
        for i in range(60):                           # up to 20 minutes
            time.sleep(20)
            rc, _ = ssh("true", timeout=15)
            if rc == 0:
                up = True
                break
            if i in (4, 8, 12, 16, 20):
                vm.qmp.screenshot(out / f"installed-prompt-{i:02d}.png")
                vm.qmp.type_text(TYPED_ON_US_KEYS)
                vm.qmp.send_keys(["ret"])
        vm.qmp.screenshot(out / "installed-after-unlock.png")
        R.add("AJAR-03: the encrypted install unlocks with the passphrase typed on the German layout",
              up, "SSH login after typing the German-layout keys" if up else "no login within 20 minutes")
        if not up:
            return
        # give the automatic desktop login and the first-login apps time to run
        ssh("timeout 600 bash -c 'until pgrep -u tester -x plasmashell >/dev/null; do sleep 5; done'", timeout=660)
        time.sleep(180)
        vm.qmp.screenshot(out / "installed-desktop.png")
        # exercise Ajar's own programs under enforcing SELinux
        ssh("ajar-backup --status; ajar-backup --drives >/dev/null; ajar-themes --help >/dev/null; "
            "ajar-apps --help >/dev/null; ajar-drivers --help >/dev/null; "
            "systemctl --user start ajar-theme-auto.service ajar-backup.service; "
            "sudo systemctl restart ajar-desktop-settings.service; true", timeout=300)
        time.sleep(30)

        rc, se = ssh("getenforce; cat /proc/cmdline")
        R.add("AJAR-06: the installed system runs with SELinux enforcing", se.splitlines()[0:1] == ["Enforcing"], se)
        rc, avc = ssh("sudo ausearch -m AVC,USER_AVC,SELINUX_ERR -ts boot 2>/dev/null; "
                      "sudo journalctl -b --no-pager | grep -E 'avc:  denied|SELinux is preventing' ", timeout=300)
        (out / "avc.txt").write_text(avc)
        denials = [ln for ln in avc.splitlines() if "denied" in ln]
        ajar = [ln for ln in denials if any(p in ln for p in AJAR_PATHS)]
        R.add("AJAR-06: no SELinux denials for Ajar's own programs on the enforcing install", not ajar,
              f"{len(denials)} denials in all, {len(ajar)} for Ajar (all in avc.txt): " + " | ".join(ajar[:3])[:600])
        R.add("AJAR-06 (for information): all SELinux denials this boot", True, f"{len(denials)}; see avc.txt",
              required=False)

        rc, failed = ssh("systemctl --failed --no-legend --plain; echo ---; "
                         "systemctl --user --failed --no-legend --plain")
        (out / "installed-failed-units.txt").write_text(failed)
        system_failed = failed.split("---")[0].strip()
        ajar_failed = [ln for ln in failed.splitlines() if "ajar" in ln]
        R.add("AJAR-12: no failed Ajar units on the installed system", not ajar_failed, failed.strip()[:400] or "none")
        R.add("AJAR-12: bootloader-update.service works on an installed system",
              "bootloader-update" not in system_failed, system_failed[:300] or "no failed system units")

        rc, boot = ssh("systemd-analyze; systemd-analyze blame --no-pager | head -20; "
                       "systemd-analyze critical-chain --no-pager | head -20")
        (out / "installed-boot-time.txt").write_text(boot)
        R.add("AJAR-13 (for information): installed system's boot time (4 CPUs, 4 GB)", True, boot[:500],
              required=False)

        rc, net = ssh("sudo firewall-cmd --get-default-zone; sudo firewall-cmd --list-all; sudo ss -tulpnH; "
                      "resolvectl status | grep -i llmnr | head -3")
        (out / "installed-network.txt").write_text(net)
        R.add("AJAR-11: the installed system's default zone is Ajar's and opens no port range",
              net.splitlines()[0:1] == ["ajar"] and "1025-65535" not in net, net[:500])

        rc, mem = ssh("free -m; cat /proc/pressure/memory 2>/dev/null")
        (out / "installed-memory.txt").write_text(mem)
        R.add("AJAR-14 (for information): memory on the installed desktop at 4 GB", True, mem[:300], required=False)

        rc, kb = ssh("localectl status; cat /etc/vconsole.conf")
        (out / "installed-keyboard.txt").write_text(kb)
        R.add("AJAR-03: the installed system's console keymap is German",
              bool(re.search(r"^KEYMAP=\"?de", kb, re.M)), kb[:300])
        rc, lab = ssh("ls -Z /etc/X11/xorg.conf.d/00-keyboard.conf /etc/vconsole.conf /etc/locale.conf; ls -dZ /var/log")
        (out / "installed-labels.txt").write_text(lab)
        R.add("AJAR-06: the files the installer wrote have their SELinux labels (not unlabeled_t / var_t)",
              "unlabeled_t" not in lab and "var_log_t" in lab, lab[:400])
        rc, rfs = ssh("systemctl status systemd-remount-fs --no-pager | head -20; cat /etc/fstab; findmnt / /sysroot /var")
        (out / "installed-remount-fs.txt").write_text(rfs)
    finally:
        vm.kill()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--iso", required=True, type=Path)
    ap.add_argument("--workdir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    iso, work, out = a.iso.resolve(), a.workdir.resolve(), a.out.resolve()
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    R = Results(out)
    ovmf = find_ovmf()
    target = work / "target.qcow2"
    sh(f"rm -f {target} && qemu-img create -q -f qcow2 {target} 50G")

    key = work / "id_ed25519"
    for p in (key, Path(str(key) + ".pub")):
        if p.exists():
            p.unlink()
    sh(f"ssh-keygen -q -t ed25519 -N '' -C ajar-vm-test -f {key}")
    pw_hash = subprocess.run(["openssl", "passwd", "-6", "-stdin"], input=secrets.token_urlsafe(24),
                             capture_output=True, text=True, check=True).stdout.strip()
    img = work / "ks.img"
    (work / "extra.ks").write_text(test_extra_ks(Path(str(key) + ".pub").read_text().strip(), pw_hash))
    sh(f"rm -f {img} && truncate -s 64M {img} && mkfs.vfat -n AJARTEST {img} >/dev/null")
    sh(f"mcopy -i {img} {work / 'extra.ks'} ::extra.ks")
    disks = disk(target, TARGET, "qcow2") + disk(img, KS_SERIAL, "raw")

    installed = False
    live = None
    try:
        live = Live("fix-live-4g", iso, ovmf, disks, work, memory_gb=4)
        live_checks(live, R, out)
        keyboard_check(live, R, out)
        installed = install(live, R, "AJAR-14: the installer finishes in a 4 GB VM", img)
        live.close()
        live = None
        if not installed:
            live = Live("fix-live-8g", iso, ovmf, disks, work, memory_gb=8)
            live.run("ajar-welcome --set-keyboard de", timeout=120)
            installed = install(live, R, "Install at 8 GB (after the 4 GB try failed)", img)
            live.close()
            live = None
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        R.add("Live part ran to the end", False, f"{type(e).__name__}: {e}")
    finally:
        if live:
            live.vm.kill()
        logs = out / "install-logs"
        logs.mkdir(exist_ok=True)
        sh(f"mcopy -s -n -i {img} ::* {logs}/", check=False)
        for f in logs.glob("ks-full.cfg"):
            f.write_text(re.sub(r"--passphrase=\S+", "--passphrase=(hidden)", f.read_text()))
    R.add("Ajar installed with its own kickstart (encrypted, German keyboard from the live session)", installed,
          "see install-logs" if not installed else "")
    if installed:
        try:
            boot_installed(R, out, work, ovmf, key)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            R.add("Installed-system part ran to the end", False, f"{type(e).__name__}: {e}")
    R.write()
    return 0


if __name__ == "__main__":
    sys.exit(main())
