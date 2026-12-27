#!/usr/bin/env python3
"""Phase 3 virtual machine test for Ajar: disks and filesystems.

The image is installed onto a virtual disk with bootc, started in QEMU/KVM
with two extra disks that the host filled with every filesystem Ajar should
handle, and a test user is logged in to KDE Plasma.  Each filesystem is
mounted the way Dolphin does it (through udisks, as the logged-in user),
a file is read, and on writable filesystems a file is written and read back.
Encrypted volumes (LUKS, BitLocker) are unlocked with their passphrase first.
"""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qemu_vm import VM, TestFailure, unique_colors  # noqa: E402
import phase2_test as p2  # noqa: E402
from phase2_test import ENV_SCRIPT, SSH, Session, make_disk, setup_user, sh  # noqa: E402

LUKS_PASS = "ajar-test-passphrase"
BITLK_PASS = "anaconda"  # from cryptsetup's own BitLocker test images
BITLK_URL = "https://gitlab.com/cryptsetup/cryptsetup/-/raw/main/tests/bitlk-images.tar.xz"

# (partition label, mkfs command with {dev}, writable)
FILESYSTEMS = [
    ("aj-ext2", "mkfs.ext2 -q -F -L AJEXT2 {dev}", True),
    ("aj-ext3", "mkfs.ext3 -q -F -L AJEXT3 {dev}", True),
    ("aj-ext4", "mkfs.ext4 -q -F -L AJEXT4 {dev}", True),
    ("aj-btrfs", "mkfs.btrfs -q -f -L AJBTRFS {dev}", True),
    ("aj-xfs", "mkfs.xfs -q -f -L AJXFS {dev}", True),
    ("aj-f2fs", "mkfs.f2fs -q -f -l AJF2FS {dev}", True),
    ("aj-fat", "mkfs.vfat -n AJFAT {dev}", True),
    ("aj-exfat", "mkfs.exfat -L AJEXFAT {dev}", True),
    ("aj-ntfs", "mkfs.ntfs -Q -F -L AJNTFS {dev}", True),
    ("aj-hfsplus", "mkfs.hfsplus -v AJHFSPLUS {dev}", True),
    ("aj-apfs", "mkapfs -L AJAPFS {dev}", False),
]


class Results(p2.Results):
    def publish(self, note=""):
        import os
        import tempfile
        token, repo = os.environ.get("GH_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
        if not token or not repo:
            return
        d = tempfile.mkdtemp()
        try:
            subprocess.run(f"cp -r {shlex.quote(str(self.out))}/. {d}/", shell=True)
            (Path(d) / "README.md").write_text(
                f"# Phase 3 disk test results\n\n- Commit: {os.environ.get('GITHUB_SHA', '')[:7]}\n"
                f"- Run: {os.environ.get('RUN_URL', '')}\n- State: {note or 'running'}\n\n"
                + (self.out / "results.md").read_text())
            subprocess.run(
                "git init -q -b test-results-phase3-disks && git add -A && "
                "git -c user.name=github-actions[bot] -c user.email=41898282+github-actions[bot]@users.noreply.github.com "
                "commit -q -m 'Phase 3 disk results' && "
                f"git push -q -f https://x-access-token:{token}@github.com/{repo}.git test-results-phase3-disks",
                shell=True, cwd=d, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        except Exception as e:  # noqa: BLE001
            print("publish failed:", e)
        finally:
            subprocess.run(["rm", "-rf", d])


def settle(loop):
    sh(f"sudo partprobe {loop} || true; sudo udevadm settle; sleep 2")


def fill(dev, text, mnt):
    sh(f"sudo mount {dev} {mnt} && echo {shlex.quote(text)} | sudo tee {mnt}/hello.txt >/dev/null && "
       f"sudo chown -R 1000:1000 {mnt} && sync && sudo umount {mnt}")


def make_fs_disk(path: Path, work: Path) -> dict:
    """GPT disk: one partition per filesystem, plus LUKS, BitLocker, LVM and a RAID 1 pair."""
    made = {}
    sh(f"rm -f {path} && truncate -s 16G {path}")
    parts = [(label, "300M") for label, _, _ in FILESYSTEMS]
    parts += [("aj-luks", "300M"), ("aj-bitlk", "200M"), ("aj-lvm", "400M"), ("aj-raid-a", "300M"),
              ("aj-raid-b", "300M")]
    script = "label: gpt\\n" + "".join(f"size={size}, type=L, name={label}\\n" for label, size in parts)
    sh(f"printf '{script}' | sfdisk --quiet {path}")
    loop = sh(f"sudo losetup -Pf --show {path}", capture_output=True).stdout.strip()
    mnt = work / "fs-mnt"
    mnt.mkdir(exist_ok=True)
    try:
        settle(loop)
        for i, (label, mkfs, _) in enumerate(FILESYSTEMS, 1):
            dev = f"{loop}p{i}"
            r = sh("sudo " + mkfs.format(dev=dev), check=False)
            if r.returncode != 0:
                made[label] = f"could not be created on the test machine (rc {r.returncode})"
                continue
            if label != "aj-apfs":   # nothing on the host can write APFS
                r = sh(f"sudo mount {dev} {mnt} && echo 'Ajar {label}' | sudo tee {mnt}/hello.txt >/dev/null && "
                       f"(sudo chown -R 1000:1000 {mnt} 2>/dev/null; true) && sync; sudo umount {mnt}", check=False)
                if r.returncode != 0:
                    # e.g. the test machine's kernel lacks that driver; the
                    # filesystem is still tested, just without a file in it
                    made[label] = "empty"
                    continue
            made[label] = "ok"
        n = len(FILESYSTEMS)
        # LUKS2 with ext4 inside
        luks = f"{loop}p{n + 1}"
        sh(f"printf %s {LUKS_PASS} | sudo cryptsetup -q luksFormat --type luks2 --pbkdf pbkdf2 {luks} -")
        sh(f"printf %s {LUKS_PASS} | sudo cryptsetup open {luks} ajluks -")
        sh("sudo mkfs.ext4 -q -L AJLUKSFS /dev/mapper/ajluks")
        fill("/dev/mapper/ajluks", "Ajar aj-luks", mnt)
        sh("sudo cryptsetup close ajluks")
        made["aj-luks"] = "ok"
        # BitLocker: a real BitLocker volume from cryptsetup's test images
        bdir = work / "bitlk"
        bdir.mkdir(exist_ok=True)
        r = sh(f"curl -fsSL {BITLK_URL} | tar -xJ -C {bdir}", check=False)
        img = bdir / "bitlk-images" / "bitlk-aes-xts-128.img"
        if r.returncode == 0 and img.exists():
            sh(f"sudo dd if={img} of={loop}p{n + 2} bs=1M conv=fsync status=none")
            made["aj-bitlk"] = "ok"
        else:
            made["aj-bitlk"] = "test image could not be downloaded"
        # LVM: a volume group with one logical volume
        lvm = f"{loop}p{n + 3}"
        sh(f"sudo pvcreate -q -ff -y {lvm} && sudo vgcreate -q ajarvg {lvm} && "
           "sudo lvcreate -q -y -n data -l 100%FREE ajarvg && sudo mkfs.ext4 -q -L AJLVM /dev/ajarvg/data")
        fill("/dev/ajarvg/data", "Ajar aj-lvm", mnt)
        sh("sudo vgchange -q -an ajarvg")
        made["aj-lvm"] = "ok"
        # RAID 1 from two partitions
        sh(f"yes | sudo mdadm --create /dev/md/ajarraid --run --level=1 --raid-devices=2 --metadata=1.2 "
           f"--homehost=any --name=ajarraid {loop}p{n + 4} {loop}p{n + 5}")
        sh("sudo mkfs.ext4 -q -F -L AJRAID /dev/md/ajarraid")
        fill("/dev/md/ajarraid", "Ajar aj-raid", mnt)
        sh("sudo mdadm --stop /dev/md/ajarraid")
        made["aj-raid"] = "ok"
    finally:
        sh(f"sudo vgchange -q -an ajarvg 2>/dev/null; sudo losetup -d {loop}", check=False)
    return made


def make_mbr_disk(path: Path, work: Path):
    sh(f"rm -f {path} && truncate -s 1G {path}")
    sh(f"printf 'label: dos\\n,500M,L\\n' | sfdisk --quiet {path}")
    loop = sh(f"sudo losetup -Pf --show {path}", capture_output=True).stdout.strip()
    try:
        settle(loop)
        sh(f"sudo mkfs.ext4 -q -L AJMBR {loop}p1")
        mnt = work / "fs-mnt"
        mnt.mkdir(exist_ok=True)
        fill(f"{loop}p1", "Ajar aj-mbr", mnt)
    finally:
        sh(f"sudo losetup -d {loop}", check=False)


def mount_check(t: Session, R: Results, name: str, dev: str, expect: str | None, writable: bool,
                required: bool = True, note: str = ""):
    """Mount like Dolphin does (udisks, as the user), read, write, unmount."""
    rc, out = t(f"udisksctl mount --no-user-interaction -b {dev} 2>&1", timeout=120)
    mp = out.split(" at ", 1)[1].strip().rstrip(".") if " at " in out else ""
    if not mp or "rror" in out:
        rc, diag = t(f"sudo dmesg | tail -8; sudo blkid {dev}; for d in ntfs3 ntfs ntfs-3g; do "
                     f"sudo mkdir -p /mnt/diag; sudo mount -t $d -o ro {dev} /mnt/diag 2>&1 && echo $d=ok && sudo umount /mnt/diag; "
                     "done", timeout=120)
        R.add(f"{name}: mounts", False, note + out[-300:] + " | " + diag[-500:], required=required)
        return
    q = shlex.quote(mp)
    rc, listing = t(f"ls -la {q} | head -8", timeout=60)
    if expect:
        rc, content = t(f"cat {q}/hello.txt 2>&1", timeout=60)
        listing += "\n" + content
    read_ok = (expect in listing) if expect else (rc == 0 and "total" in listing)
    detail = f"mounted at {mp}; " + listing.replace("\n", " ")[-200:]
    if writable:
        rc2, back = t(f"echo written-by-ajar > {q}/ajar-write-test.txt && sync && cat {q}/ajar-write-test.txt", timeout=60)
        write_ok = "written-by-ajar" in back
        R.add(f"{name}: mounts, reads and writes", read_ok and write_ok,
              detail + ("" if write_ok else f"; write failed: {back[-200:]}"))
    else:
        rc2, back = t(f"touch {q}/should-fail 2>&1; echo rc=$?", timeout=60)
        R.add(f"{name}: mounts read-only and reads", read_ok and "rc=0" not in back, detail, required=required)
    t(f"udisksctl unmount --no-user-interaction -b {dev} 2>&1", timeout=60)


def by_label(label):
    return f"/dev/disk/by-partlabel/{label}"


def test_disks(t: Session, R: Results, made: dict):
    t("lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,PARTLABEL > /tmp/lsblk.txt; cat /tmp/lsblk.txt", timeout=60)
    for label, _, writable in FILESYSTEMS:
        name = label.removeprefix("aj-").upper()
        if made.get(label) not in ("ok", "empty"):
            R.add(f"{name}: test disk prepared", False, made.get(label, "missing"), required=label != "aj-apfs")
            continue
        expect = None if label == "aj-apfs" or made[label] == "empty" else f"Ajar {label}"
        mount_check(t, R, name, by_label(label), expect, writable)
    # LUKS: unlock with the passphrase, then mount what's inside
    rc, out = t(f"udisksctl unlock --no-user-interaction -b {by_label('aj-luks')} "
                f"--key-file <(printf %s {LUKS_PASS}) 2>&1", timeout=120)
    clear = out.split(" as ", 1)[1].strip().rstrip(".") if " as " in out else ""
    R.add("LUKS: unlocks with its passphrase", bool(clear), out[-300:])
    if clear:
        mount_check(t, R, "LUKS (ext4 inside)", clear, "Ajar aj-luks", True)
        t(f"udisksctl lock --no-user-interaction -b {by_label('aj-luks')}", timeout=60)
    # BitLocker
    if made.get("aj-bitlk") == "ok":
        rc, out = t(f"udisksctl unlock --no-user-interaction -b {by_label('aj-bitlk')} "
                    f"--key-file <(printf %s {BITLK_PASS}) 2>&1", timeout=120)
        clear = out.split(" as ", 1)[1].strip().rstrip(".") if " as " in out else ""
        R.add("BitLocker: unlocks with its password", bool(clear), out[-300:])
        if clear:
            mount_check(t, R, "BitLocker (NTFS inside)", clear, None, False, required=False,
                        note="cryptsetup's BitLocker test images hold only part of a drive, so the NTFS inside "
                             "can't be read; unlocking is the part this image can test. ")
            t(f"udisksctl lock --no-user-interaction -b {by_label('aj-bitlk')}", timeout=60)
    else:
        R.add("BitLocker: test disk prepared", False, made.get("aj-bitlk", "missing"))
    # LVM and RAID are found when the computer starts
    rc, out = t("sudo vgchange -ay ajarvg 2>&1; ls -l /dev/ajarvg/ 2>&1", timeout=60)
    R.add("LVM: volume group found", "data" in out, out[-300:])
    if "data" in out:
        mount_check(t, R, "LVM (ext4 logical volume)", "/dev/ajarvg/data", "Ajar aj-lvm", True)
    rc, out = t("cat /proc/mdstat; ls -l /dev/md/ 2>&1", timeout=60)
    md = "/dev/md/ajarraid" if "ajarraid" in out else ""
    if not md:
        t("sudo mdadm --assemble --scan 2>&1; cat /proc/mdstat; ls -l /dev/md/ 2>&1", timeout=60)
        rc, out = t("ls /dev/md/ 2>&1", timeout=30)
        md = "/dev/md/ajarraid" if "ajarraid" in out else ""
    R.add("RAID 1: array assembled when the computer started", "ajarraid" in out, out[-300:])
    if md:
        mount_check(t, R, "RAID 1 (ext4)", md, "Ajar aj-raid", True)
    # GPT and MBR partition tables
    rc, out = t("lsblk -no PTTYPE /dev/disk/by-id/virtio-AJARFS /dev/disk/by-id/virtio-AJARMBR 2>&1 | sort -u", timeout=30)
    R.add("GPT and MBR partition tables are read", "gpt" in out and "dos" in out, out)
    mbr_part = "/dev/disk/by-id/virtio-AJARMBR-part1"
    mount_check(t, R, "MBR disk (ext4)", mbr_part, "Ajar aj-mbr", True)
    # ZFS and bcachefs: not included (see STATUS.md)
    rc, out = t("modinfo zfs 2>&1 | head -1; modinfo bcachefs 2>&1 | head -1", timeout=30)
    R.add("ZFS and bcachefs kernel support (not included on purpose)", True, out, required=False)


def test_apps(t: Session, R: Results):
    # Partition manager and USB writer: start each and look for its window
    for desktop, term in (("org.kde.partitionmanager.desktop", "Partition"),
                          ("org.fedoraproject.MediaWriter.desktop", "Media Writer")):
        rc, path = t(f"ls /usr/share/applications/{desktop} 2>&1", timeout=30)
        if rc != 0:
            R.add(f"{term}: installed", False, path)
            continue
        t.launch_entry(f"/usr/share/applications/{desktop}")
        found = None
        for _ in range(20):
            time.sleep(3)
            found = t.windows(term)
            if found:
                break
        shot = t.screenshot(f"0{2 if 'Partition' in term else 3}-{term.split()[0].lower()}.png")
        R.add(f"{term}: opens a window", bool(found), json.dumps(found)[:200] + f" colours {unique_colors(shot) if shot else 0}")
        t(f"pkill -u tester -f '[{term[0]}]{term[1:].split()[0].lower()}' ; true", timeout=30)
    # Dolphin lists the disks
    t("(dolphin --new-window /run/media/tester >/dev/null 2>&1 &); sleep 15", timeout=60)
    t.screenshot("04-dolphin-devices.png")
    t("pkill -u tester dolphin; true", timeout=30)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True)
    ap.add_argument("--workdir", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    work = a.workdir / "phase3"
    work.mkdir(parents=True, exist_ok=True)
    R = Results(a.out)
    key = work / "id_test"
    if not key.exists():
        sh(f"ssh-keygen -q -t ed25519 -N '' -f {key}")
    vm = None
    try:
        fsdisk, mbrdisk = work / "fs.raw", work / "mbr.raw"
        made = make_fs_disk(fsdisk, work)
        make_mbr_disk(mbrdisk, work)
        (a.out / "prepared.json").write_text(json.dumps(made, indent=2))
        disk = make_disk(a.image, work, key)
        R.add("Image installed onto a virtual disk with bootc", disk.exists())
        vars_copy = work / "OVMF_VARS.fd"
        sh(f"cp /usr/share/OVMF/OVMF_VARS_4M.fd {vars_copy}")
        vm = VM("phase3", work, [
            "-drive", "if=pflash,format=raw,unit=0,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd",
            "-drive", f"if=pflash,format=raw,unit=1,file={vars_copy}",
            "-drive", f"file={disk},if=none,id=d0,format=raw,cache=unsafe,discard=unmap",
            "-device", "virtio-blk-pci,drive=d0",
            "-drive", f"file={fsdisk},if=none,id=d1,format=raw,cache=unsafe",
            "-device", "virtio-blk-pci,drive=d1,serial=AJARFS",
            "-drive", f"file={mbrdisk},if=none,id=d2,format=raw,cache=unsafe",
            "-device", "virtio-blk-pci,drive=d2,serial=AJARMBR",
            "-netdev", f"user,id=n0,hostfwd=tcp:127.0.0.1:{p2.SSH_PORT}-:22",
            "-device", "virtio-net-pci,netdev=n0",
            "-device", "virtio-tablet-pci",
        ], memory_gb=8, cpus=4, no_reboot=False)
        root = SSH(key, "root")
        up = root.wait_up(900)
        R.add("Installed system starts and accepts SSH", up)
        if not up:
            raise TestFailure("no SSH")
        setup_user(root)
        # The test works over SSH, which polkit counts as a remote login; let
        # the test user do what the person at the computer may do with disks.
        root("cat > /etc/polkit-1/rules.d/48-ajar-test-disks.rules <<'RULES'\n"
             "polkit.addRule(function(action, subject) {\n"
             "  if (subject.user == \"tester\" && action.id.indexOf(\"org.freedesktop.udisks2.\") == 0) {\n"
             "    return polkit.Result.YES;\n  }\n});\nRULES")
        tester = SSH(key, "tester")
        root("systemctl restart display-manager")
        t = Session(tester, vm, a.out)
        for _ in range(60):
            if tester("pgrep -u tester plasmashell", quiet=True)[0] == 0:
                break
            time.sleep(5)
        tester(f"cat > ~/ajar-env.sh <<'EOF'\n{ENV_SCRIPT}\nEOF")
        tester("pkill -u tester plasma-welcome; true", quiet=True)
        time.sleep(15)
        shot = t.screenshot("01-desktop.png")
        R.add("Test user logged in to KDE Plasma", shot is not None and unique_colors(shot) > 1500)
        rc, out = t("cat /usr/share/ajar/phase3-packages.txt 2>&1")
        R.add("Phase 3 disk tools are installed", "apfs-fuse" in out and "not installed" not in out, out[:600])
        test_disks(t, R, made)
        test_apps(t, R)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        R.add("Test ran to the end", False, f"{type(e).__name__}: {e}")
    finally:
        if vm:
            vm.kill()
        R.write()
        R.publish("finished")
    return 1 if R.failed else 0


if __name__ == "__main__":
    sys.exit(main())
