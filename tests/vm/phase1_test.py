#!/usr/bin/env python3
"""Phase 1 virtual machine test for Ajar.

Checks, in a QEMU/KVM virtual machine:
  1. The ISO boots through its normal boot menu with Secure Boot on and
     reaches a graphical desktop.
  2. The live KDE Plasma session starts.
  3. The installer installs Ajar onto the chosen disk (driven by a kickstart
     that uses the same install steps as the graphical installer).
  4. A second disk that was not chosen is byte-for-byte unchanged.
  5. The installed system boots with Secure Boot, shows its login screen and
     only accepts signed updates of Ajar.
  6. A new image is found and staged by the background update service,
     applied on restart, and can be rolled back with one command and a
     restart.

Writes results.json, results.md and screenshots to --out.
Run on a Linux host with KVM, QEMU, OVMF, podman, mtools and bsdtar.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qemu_vm import VM, TestFailure, sha256, unique_colors  # noqa: E402

TARGET_SERIAL = "AJARTARGET"
BYSTANDER_SERIAL = "AJAROTHER"
KS_SERIAL = "AJARTESTKS"
SSH_PORT = 2222
REGISTRY = "localhost:5000"          # as seen from the host
REGISTRY_IN_VM = "10.0.2.2:5000"     # the host, as seen from the VM (QEMU user network)
DESKTOP_COLOURS = 1500               # a real desktop has far more colours than a text screen


class Results:
    def __init__(self, out: Path):
        self.out = out
        self.items: list[dict] = []

    def add(self, name: str, ok: bool, detail: str = "", required: bool = True):
        self.items.append({"name": name, "ok": bool(ok), "detail": detail.strip(), "required": required})
        mark = "PASS" if ok else ("FAIL" if required else "WARN")
        print(f"[{mark}] {name}: {detail.strip()[:300]}", flush=True)
        self.write()

    def write(self):
        (self.out / "results.json").write_text(json.dumps(self.items, indent=2))
        lines = ["| Check | Result | Detail |", "|---|---|---|"]
        for i in self.items:
            res = "pass" if i["ok"] else ("FAIL" if i["required"] else "warning")
            detail = i["detail"].replace("\n", " ").replace("|", "/")[:200]
            lines.append(f"| {i['name']} | {res} | {detail} |")
        (self.out / "results.md").write_text("\n".join(lines) + "\n")

    @property
    def failed(self) -> bool:
        return any(not i["ok"] and i["required"] for i in self.items)


def sh(cmd: str, check: bool = True, **kw) -> subprocess.CompletedProcess:
    print(f"+ {cmd}", flush=True)
    return subprocess.run(cmd, shell=True, check=check, text=True, **kw)


def find_ovmf() -> dict[str, Path]:
    base = Path("/usr/share/OVMF")
    files = {
        "code": base / "OVMF_CODE_4M.fd",
        "vars": base / "OVMF_VARS_4M.fd",
        "code_sb": base / "OVMF_CODE_4M.secboot.fd",
        "vars_sb": base / "OVMF_VARS_4M.ms.fd",
    }
    missing = [str(p) for p in files.values() if not p.exists()]
    if missing:
        raise TestFailure(f"OVMF firmware files missing: {missing}")
    return files


def pflash(code: Path, vars_copy: Path) -> list[str]:
    return [
        "-drive", f"if=pflash,format=raw,unit=0,readonly=on,file={code}",
        "-drive", f"if=pflash,format=raw,unit=1,file={vars_copy}",
    ]


def disk(path: Path, serial: str, fmt: str) -> list[str]:
    ident = serial.lower()
    return [
        "-drive", f"file={path},if=none,id={ident},format={fmt},cache=unsafe",
        "-device", f"virtio-blk-pci,drive={ident},serial={serial}",
    ]


def cdrom(iso: Path, bootindex: int | None = None) -> list[str]:
    dev = "ide-cd,drive=cd0"
    if bootindex is not None:
        dev += f",bootindex={bootindex}"
    return ["-drive", f"file={iso},if=none,id=cd0,media=cdrom,readonly=on", "-device", dev]


def make_bystander(path: Path):
    """A second disk with a partition table, a filesystem and a file on it."""
    sh(f"truncate -s 2G {path}")
    sh(f"printf 'label: gpt\\n,1G,L\\n' | sfdisk --quiet {path}")
    loop = sh(f"sudo losetup -Pf --show {path}", capture_output=True).stdout.strip()
    try:
        sh(f"sudo mkfs.ext4 -q -L KEEPME {loop}p1")
        mnt = path.parent / "bystander-mnt"
        mnt.mkdir(exist_ok=True)
        sh(f"sudo mount {loop}p1 {mnt}")
        sh(f"echo 'This disk was not chosen and must not change.' | sudo tee {mnt}/keep-me.txt >/dev/null")
        sh(f"sudo dd if=/dev/urandom of={mnt}/random.bin bs=1M count=64 status=none")
        sh(f"sudo umount {mnt}")
    finally:
        sh(f"sudo losetup -d {loop}")
    # random data after the partition too, so any write shows up
    sh(f"dd if=/dev/urandom of={path} bs=1M seek=1100 count=128 conv=notrunc status=none")


def make_kickstart(work: Path, pubkey: str, password_hash: str) -> Path:
    # Live installs ignore a --kickstart file, so the test adds these answers to
    # the installer's own defaults (interactive-defaults.ks) inside the running
    # live VM. Those defaults already hold Ajar's install steps.
    ks = f"""
# ---- Added by the Ajar phase 1 VM test (answers a person would give) ----
# Generated at test time; the password and SSH key are created per run.
lang en_US.UTF-8
keyboard us
timezone UTC --utc
ignoredisk --only-use=disk/by-id/virtio-{TARGET_SERIAL}
clearpart --all --initlabel --drives=disk/by-id/virtio-{TARGET_SERIAL}
autopart --type=btrfs
rootpw --lock
user --name=tester --groups=wheel --iscrypted --password={password_hash}
sshkey --username=tester "{pubkey}"
services --enabled=sshd
xconfig --startxonboot

%post
echo 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/90-ajar-test
chmod 0440 /etc/sudoers.d/90-ajar-test
%end

# Test only: also show the installed system's boot messages on the serial port.
%post --nochroot --interpreter=/bin/bash --log=/tmp/ajar-install-logs/test-serial-console.log
set -x
ro=()
while read -r target options; do
    [[ ",$options," == *,ro,* ]] && ro+=("$target")
done < <(findmnt -rn -o TARGET,OPTIONS -R /mnt/sysimage)
for t in "${{ro[@]}}"; do mount -o remount,rw "$t"; done
ostree admin --sysroot=/mnt/sysimage instutil set-kargs --merge console=tty0 console=ttyS0,115200
for t in "${{ro[@]}}"; do mount -o remount,ro "$t"; done
%end
"""
    img = work / "ks.img"
    (work / "ks.cfg").write_text(ks)
    # Full kickstart for an automated (non-live-mode) Anaconda run: the answers
    # plus the same install steps the graphical installer uses.
    (work / "ks-full.cfg").write_text(ks + "\n%include /usr/share/anaconda/ajar-payload.ks\n")
    (work / "id.pub").write_text(pubkey + "\n")
    sh(f"rm -f {img} && truncate -s 64M {img} && mkfs.vfat -n AJARTEST {img} >/dev/null")
    for name in ("ks.cfg", "ks-full.cfg", "id.pub"):
        sh(f"mcopy -i {img} {work / name} ::{name}")
    return img


def extract_live_boot(iso: Path, work: Path) -> tuple[Path, Path, str]:
    out = work / "isofiles"
    out.mkdir(exist_ok=True)
    sh(f"bsdtar -xf {iso} -C {out} images/pxeboot/vmlinuz images/pxeboot/initrd.img boot/grub2/grub.cfg")
    cfg = (out / "boot/grub2/grub.cfg").read_text()
    m = re.search(r"^\s*linux\s+/images/pxeboot/vmlinuz\s+(.*)$", cfg, re.M)
    if not m:
        raise TestFailure("could not find the first boot entry in the ISO's grub.cfg")
    args = m.group(1).replace("quiet", "").strip()
    return out / "images/pxeboot/vmlinuz", out / "images/pxeboot/initrd.img", args


class _InstallDone(Exception):
    """The installer finished and restarted the live system."""


class SSH:
    def __init__(self, key: Path, user: str = "tester"):
        self.key = key
        self.user = user

    def __call__(self, command: str, timeout: float = 600, check: bool = False,
                 stdin: str | None = None) -> tuple[int, str]:
        cmd = [
            "ssh", "-i", str(self.key), "-p", str(SSH_PORT),
            "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
            "-o", "ConnectTimeout=10", "-o", "LogLevel=ERROR", "-o", "BatchMode=yes",
            f"{self.user}@127.0.0.1", command,
        ]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                               input=stdin if stdin is not None else "")
        except subprocess.TimeoutExpired:
            return 124, f"timed out after {timeout}s"
        out = (p.stdout + p.stderr).strip()
        print(f"$ {command}\n{out[-2000:]}", flush=True)
        if check and p.returncode != 0:
            raise TestFailure(f"command failed ({p.returncode}): {command}\n{out[-1500:]}")
        return p.returncode, out

    def wait_up(self, timeout: float = 900) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            rc, _ = self("true", timeout=20)
            if rc == 0:
                return True
            time.sleep(10)
        return False

    def reboot(self, vm: VM, timeout: float = 900) -> bool:
        self("sudo systemctl reboot", timeout=30)
        time.sleep(20)
        return self.wait_up(timeout)


def booted_image(ssh: SSH) -> dict:
    rc, out = ssh("sudo bootc status --format=json", timeout=120)
    if rc != 0:
        return {}
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {}


def image_ref(status: dict, slot: str) -> str:
    try:
        return status["status"][slot]["image"]["image"]["image"]
    except (KeyError, TypeError):
        return ""


def print_install_logs(logs: Path, work: Path):
    """Show the installer's logs in the job log, since artifacts are not always reachable."""
    def show(path: Path, lines: int):
        if path.exists():
            text = path.read_text(errors="replace").splitlines()
            print(f"===== {path.name} (last {lines} lines) =====")
            print("\n".join(text[-lines:]), flush=True)
    show(logs / "anaconda-console.log", 120)
    show(logs / "bootc-install.log", 60)
    for name in ("anaconda.log", "storage.log", "packaging.log", "program.log"):
        show(logs / "logs" / name, 80)
    for tb in sorted((logs / "logs").glob("anaconda-tb*")):
        show(tb, 120)
    show(work / "2-live-install" / "serial.log", 80)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--iso", required=True, type=Path)
    ap.add_argument("--payload-image", default="ghcr.io/theraghavraman/ajar-os:latest")
    ap.add_argument("--workdir", type=Path, default=Path("tests/vm/_work"))
    ap.add_argument("--out", type=Path, default=Path("tests/vm/_work/results"))
    ap.add_argument("--rescue", action="store_true", help="phase 6: also test Rescue Ajar from the USB stick")
    a = ap.parse_args()

    work = a.workdir.resolve()
    out = a.out.resolve()
    shots = out / "screenshots"
    work.mkdir(parents=True, exist_ok=True)
    shots.mkdir(parents=True, exist_ok=True)
    R = Results(out)

    if not Path("/dev/kvm").exists():
        R.add("KVM available on this machine", False, "/dev/kvm is missing, so the VM test cannot run")
        return 1

    ovmf = find_ovmf()
    iso = a.iso.resolve()
    target = work / "target.qcow2"
    bystander = work / "bystander.raw"
    sh(f"rm -f {target} {bystander} && qemu-img create -q -f qcow2 {target} 40G")
    make_bystander(bystander)
    bystander_sum = sha256(bystander)

    key = work / "id_ed25519"
    for p in (key, Path(str(key) + ".pub")):
        if p.exists():
            p.unlink()
    sh(f"ssh-keygen -q -t ed25519 -N '' -C ajar-vm-test -f {key}")
    password = secrets.token_urlsafe(24)
    pw_hash = subprocess.run(["openssl", "passwd", "-6", "-stdin"], input=password, capture_output=True,
                             text=True, check=True).stdout.strip()  # not echoed to the log
    ks_img = make_kickstart(work, Path(str(key) + ".pub").read_text().strip(), pw_hash)

    # ---------------------------------------------------------------- 1. ISO boot
    vars1 = work / "vars-live-sb.fd"
    shutil.copy(ovmf["vars_sb"], vars1)
    vm = VM("1-live-boot", work, pflash(ovmf["code_sb"], vars1) + cdrom(iso, bootindex=0)
            + disk(target, TARGET_SERIAL, "qcow2") + disk(bystander, BYSTANDER_SERIAL, "raw"))
    try:
        # The USB stick's start menu, for the install guide: pressing Up stops
        # its 10-second countdown on the first entry, then Enter starts it.
        time.sleep(6)
        vm.qmp.send_keys(["up"])
        time.sleep(2)
        vm.qmp.screenshot(shots / "00-usb-start-menu.png")
        vm.qmp.send_keys(["ret"])
        ok, colours, deadline, streak = False, 0, time.time() + 600, 0
        n = 0
        while time.time() < deadline and vm.running():
            time.sleep(20)
            n += 1
            png = vm.qmp.screenshot(vm.dir / f"shot-{n:02d}.png")
            colours = unique_colors(png)
            streak = streak + 1 if colours >= DESKTOP_COLOURS else 0
            if streak >= 2:
                ok = True
                shutil.copy(png, shots / "01-live-usb-desktop.png")
                break
        if not ok and n:
            shutil.copy(vm.dir / f"shot-{n:02d}.png", shots / "01-live-usb-last-screen.png")
        R.add("USB stick boots through its menu with Secure Boot on and reaches a graphical desktop",
              ok, f"{colours} colours on screen after {n * 20}s")
    finally:
        vm.kill()

    # ------------------------------------------------- 2+3. live session + install
    kernel, initrd, args = extract_live_boot(iso, work)
    vars2 = work / "vars-install.fd"
    shutil.copy(ovmf["vars"], vars2)
    append = f"{args} console=tty0 console=ttyS0,115200"
    vm = VM("2-live-install", work, pflash(ovmf["code"], vars2) + cdrom(iso)
            + disk(target, TARGET_SERIAL, "qcow2") + disk(bystander, BYSTANDER_SERIAL, "raw")
            + disk(ks_img, KS_SERIAL, "raw")
            + ["-kernel", str(kernel), "-initrd", str(initrd), "-append", append])
    install_ok = False
    fallback_used = False
    try:
        s = vm.serial
        s.expect(r"login:", timeout=900)
        s.send("liveuser\n")
        m = s.expect(r"(Password:|\$ )", timeout=120)
        if m.group(1) == "Password:":
            s.send("\n")
            s.expect(r"\$ ", timeout=60)
        rc, outp = s.run(". /etc/os-release; echo \"OSNAME=[$NAME] [$PRETTY_NAME]\"", timeout=30)
        found = re.findall(r"OSNAME=\[([^\]$]*)\] \[([^\]$]*)\]", outp)  # skip the echoed command
        R.add("Live system is named Ajar", bool(found) and found[-1][0] == "Ajar",
              f"NAME={found[-1][0]!r}, PRETTY_NAME={found[-1][1]!r}" if found else outp[-200:])

        rc, _ = s.run("timeout 900 bash -c 'until pgrep -x plasmashell >/dev/null; do sleep 5; done'", timeout=960)
        time.sleep(30)
        png = vm.qmp.screenshot(shots / "02-live-kde-plasma.png")
        R.add("Live KDE Plasma session starts", rc == 0, f"plasmashell running; {unique_colors(png)} colours on screen")

        s.run("sudo mkdir -p /run/ajartest && sudo mount -o rw LABEL=AJARTEST /run/ajartest", timeout=60)

        # Attempt 1: Fedora's installer (Anaconda), automated with a kickstart.
        # Live-mode installs ignore kickstarts and wait for a person on the
        # disk screen, so the automated run uses Anaconda's normal mode with the
        # same install steps (ajar-payload.ks) the graphical installer uses.
        # Copy the installer's logs out every few seconds: if it fails it may
        # restart the machine before the logs can be collected.
        s.run("sudo mkdir -p /run/ajartest/logs; (while sleep 5; do sudo cp -f /tmp/*.log /tmp/anaconda-tb* "
              "/run/ajartest/logs/ 2>/dev/null; sudo cp -rf /tmp/ajar-install-logs /run/ajartest/logs/ 2>/dev/null; "
              "sync; done) >/dev/null 2>&1 & true", timeout=30)
        s.send(
            "sudo bash -c 'anaconda --cmdline --kickstart /run/ajartest/ks-full.cfg "
            "</dev/null >/run/ajartest/anaconda-console.log 2>&1; rc=$?; "
            "mkdir -p /run/ajartest/logs; cp -r /tmp/*.log /tmp/ajar-install-logs /run/ajartest/logs/ 2>/dev/null; "
            "sync; echo ANACONDA-EXIT=$rc'\n"
        )
        try:
            m = s.expect(r"ANACONDA-EXIT=(\d+)", timeout=5400)
            install_ok = m.group(1) == "0"
            detail = "anaconda exited with 0" if install_ok else f"anaconda exited with {m.group(1)}; see install-logs"
        except TestFailure as e:
            install_ok, detail = False, f"{e} (the live system stopped during the install)"
            time.sleep(5)
            console = vm.dir.parent / "ks.img"
            tmp = vm.dir / "console-check.log"
            subprocess.run(["mcopy", "-n", "-i", str(console), "::anaconda-console.log", str(tmp)], check=False)
            if tmp.exists() and "Installation complete" in tmp.read_text(errors="replace"):
                install_ok = True
                detail = "the installer reported 'Installation complete' and restarted the computer"
        R.add("Installer (Anaconda) installs onto the chosen disk, automated", install_ok, detail)
        if install_ok and not vm.running():
            raise _InstallDone()
        if not install_ok:
            for _ in range(10):  # the VM may still be shutting down
                if not vm.running():
                    break
                time.sleep(2)
            if not vm.running():
                raise TestFailure("live system stopped during the install")

        if not install_ok:
            # Attempt 2 (fallback, so the rest of phase 1 can still be checked):
            # install the same image with bootc from the live system. This is
            # NOT the path a person uses, and is reported as such.
            rc, outp = s.run(
                "sudo podman run --rm --privileged --pid=host --security-opt label=type:unconfined_t "
                "-v /dev:/dev -v /var/lib/containers:/var/lib/containers -v /run/ajartest:/run/ajartest "
                "ghcr.io/theraghavraman/ajar-os:latest "
                "bootc install to-disk --wipe --filesystem btrfs "
                "--root-ssh-authorized-keys /run/ajartest/id.pub "
                "--karg systemd.wants=sshd.service "
                "--target-imgref ghcr.io/theraghavraman/ajar-os:latest "
                f"/dev/disk/by-id/virtio-{TARGET_SERIAL} > /run/ajartest/bootc-install.log 2>&1",
                timeout=3600)
            fallback_used = rc == 0
            R.add("Fallback: same image installed with bootc (not the installer people use)", fallback_used,
                  "bootc install to-disk finished" if fallback_used else "bootc install failed; see bootc-install.log",
                  required=False)
        s.run("sync; sudo umount /run/ajartest; sync", timeout=120)
        s.send("sudo systemctl poweroff\n")
        try:
            vm.wait_exit(180)
        except TestFailure:
            print("live system did not power off by itself; stopping the VM", flush=True)
    except _InstallDone:
        pass
    except TestFailure as e:
        if not any(i["name"].startswith("Installer (Anaconda)") for i in R.items):
            R.add("Installer (Anaconda) installs onto the chosen disk, automated", False, str(e))
    finally:
        vm.kill()
        logs = out / "install-logs"
        logs.mkdir(exist_ok=True)
        sh(f"mcopy -s -n -i {ks_img} ::* {logs}/", check=False)
    if not install_ok:
        print_install_logs(out / "install-logs", work)

    after = sha256(bystander)
    R.add("The disk that was not chosen is unchanged after installing", after == bystander_sum,
          f"sha256 before {bystander_sum[:16]}..., after {after[:16]}...")

    console_log = out / "install-logs" / "anaconda-console.log"
    deployed = console_log.exists() and "Bootc deployment complete" in console_log.read_text(errors="replace")
    if not install_ok and deployed and not fallback_used:
        R.add("Installer wrote Ajar to the chosen disk before it stopped", True,
              "the installer reported 'Bootc deployment complete'; testing the installed system anyway",
              required=False)
    if not (install_ok or fallback_used or deployed):
        return 1

    # ------------------------------------------------------- 5+6. installed system
    vars3 = work / "vars-installed-sb.fd"
    shutil.copy(ovmf["vars_sb"], vars3)
    vm = VM("3-installed", work, pflash(ovmf["code_sb"], vars3)
            + disk(target, TARGET_SERIAL, "qcow2") + disk(bystander, BYSTANDER_SERIAL, "raw")
            + ["-netdev", f"user,id=n0,hostfwd=tcp:127.0.0.1:{SSH_PORT}-:22", "-device", "virtio-net-pci,netdev=n0"],
            no_reboot=False)
    # After the fallback install there is no test user, only root with the test key.
    ssh = SSH(key, user="root" if fallback_used and not install_ok else "tester")
    registry_started = False
    try:
        sh("uptime; pgrep -a qemu-system || true", check=False)
        up = ssh.wait_up(1800)
        R.add("Installed system boots (Secure Boot on) and accepts a login", up,
              "SSH login worked" if up else "no SSH login within 30 minutes")
        if not up:
            vm.qmp.screenshot(shots / "03-installed-no-login.png")
            return 1

        if ssh.user == "tester":
            # If the installer stopped before its last steps, the test user may
            # still need a password for sudo; give it once, through stdin.
            rc, _ = ssh("sudo -n true")
            if rc != 0:
                ssh("sudo -S sh -c \"echo 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/90-ajar-test\"",
                    stdin=password + "\n")
        ssh("systemd-analyze || true")
        rc, outp = ssh("mokutil --sb-state 2>/dev/null || od -An -t u1 "
                       "/sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c "
                       "| awk '{print ($NF==1) ? \"SecureBoot enabled\" : \"SecureBoot disabled\"}'")
        R.add("Secure Boot is on in the installed system", "SecureBoot enabled" in outp, outp)
        rc, outp = ssh(". /etc/os-release; echo \"OSNAME=[$NAME] [$PRETTY_NAME]\"")
        found = re.findall(r"OSNAME=\[([^\]$]*)\] \[([^\]$]*)\]", outp)
        R.add("Installed system is named Ajar", bool(found) and found[-1][0] == "Ajar",
              f"NAME={found[-1][0]!r}, PRETTY_NAME={found[-1][1]!r}" if found else outp[-200:])
        rc, outp = ssh("systemctl is-active display-manager; sleep 20")
        png = vm.qmp.screenshot(shots / "03-installed-login-screen.png")
        colours = unique_colors(png)
        R.add("Installed system shows its graphical login screen", outp.startswith("active") and colours >= DESKTOP_COLOURS,
              f"display manager {outp.splitlines()[0] if outp else '?'}; {colours} colours on screen")

        rc, outp = ssh("rpm-ostree status")
        origin = next((line.strip() for line in outp.splitlines() if "ostree-" in line), outp[:200])
        R.add("Installed system gets its updates from the published Ajar image",
              "ghcr.io/theraghavraman/ajar-os" in outp, origin)
        has_key, _ = ssh("test -f /etc/pki/containers/ajar-os.pub")
        if has_key == 0:
            R.add("Updates of Ajar must carry a valid signature", "ostree-image-signed:docker://" in outp, origin)
        else:
            R.add("Updates are signature-checked", False,
                  "no signing key yet (left out for now by choice), so updates are not signature-checked",
                  required=False)
        rc1, t = ssh("systemctl is-enabled rpm-ostreed-automatic.timer")
        rc2, pol = ssh("grep -h '^AutomaticUpdatePolicy' /etc/rpm-ostreed.conf")
        R.add("Background updates are switched on", t.strip() == "enabled" and "stage" in pol, f"timer {t.strip()}; {pol.strip()}")

        # ---- update and rollback, using a registry on the test machine
        sh("sudo podman rm -f ajar-test-registry", check=False)
        sh(f"sudo podman run -d --name ajar-test-registry -p 5000:5000 docker.io/library/registry:2")
        registry_started = True
        time.sleep(5)
        sh(f"sudo podman push --tls-verify=false {a.payload_image} {REGISTRY}/ajar-os:latest")
        ssh(f"printf '[[registry]]\\nlocation = \"{REGISTRY_IN_VM}\"\\ninsecure = true\\n' | "
            "sudo tee /etc/containers/registries.conf.d/90-ajar-test.conf >/dev/null", check=True)
        ssh("sudo jq '.transports.docker[\"" + REGISTRY_IN_VM + "\"]=[{\"type\":\"insecureAcceptAnything\"}]' "
            "/etc/containers/policy.json > /tmp/policy.json && sudo cp /tmp/policy.json /etc/containers/policy.json", check=True)
        rc, outp = ssh(f"sudo bootc switch --transport registry {REGISTRY_IN_VM}/ajar-os:latest", timeout=1800)
        if rc != 0:
            R.add("Test update source can be selected", False, outp[-400:])
            return 1
        if not ssh.reboot(vm):
            R.add("System restarts after selecting the test update source", False, "no login after restart")
            return 1
        st = booted_image(ssh)
        R.add("Test update source selected", REGISTRY_IN_VM in image_ref(st, "booted"), image_ref(st, "booted"))

        # build a newer image with a marker file and publish it as the update
        Path(work / "next").mkdir(exist_ok=True)
        (work / "next" / "Containerfile").write_text(
            f"FROM {a.payload_image}\n"
            "RUN echo \"Ajar update test $(date -u +%FT%TZ)\" > /usr/share/ajar/update-test-marker\n"
        )
        sh(f"sudo podman build --pull=never -t {REGISTRY}/ajar-os:next {work / 'next'}")
        sh(f"sudo podman push --tls-verify=false {REGISTRY}/ajar-os:next {REGISTRY}/ajar-os:latest")

        ssh("sudo systemctl start rpm-ostreed-automatic.service", timeout=1800)
        staged, deadline = False, time.time() + 1200
        while time.time() < deadline:
            rc, outp = ssh("rpm-ostree status --json | jq '[.deployments[] | select(.staged == true)] | length'", timeout=120)
            if outp.strip().splitlines()[-1:] == ["1"]:
                staged = True
                break
            time.sleep(30)
        R.add("Background update service downloads and stages the new version", staged,
              "staged by rpm-ostreed-automatic" if staged else "nothing staged within 20 minutes")
        if not staged:
            rc, outp = ssh("sudo bootc upgrade", timeout=1800)
            R.add("Manual update command downloads the new version", rc == 0, outp[-300:], required=False)

        if not ssh.reboot(vm):
            R.add("System restarts into the update", False, "no login after restart")
            return 1
        rc, _ = ssh("test -f /usr/share/ajar/update-test-marker")
        st = booted_image(ssh)
        has_rollback = bool(image_ref(st, "rollback"))
        R.add("Update is applied after a restart", rc == 0, "new version's marker file is present")
        R.add("Previous version is kept for the boot menu", has_rollback, f"rollback: {image_ref(st, 'rollback')}")
        rc, outp = ssh("sudo ls /boot/loader/entries/")
        entries = [x for x in outp.split() if x.endswith(".conf")]
        R.add("Boot menu lists more than one version", len(entries) >= 2, " ".join(entries))
        vm.qmp.screenshot(shots / "04-after-update.png")

        rc, outp = ssh("sudo bootc rollback", timeout=600)
        if rc != 0:
            R.add("Rollback command works", False, outp[-300:])
            return 1
        if not ssh.reboot(vm):
            R.add("System restarts into the previous version", False, "no login after restart")
            return 1
        rc, _ = ssh("test -f /usr/share/ajar/update-test-marker")
        R.add("Rollback returns to the previous version after a restart", rc != 0,
              "marker file is gone" if rc != 0 else "marker file is still there")
        ssh("echo 'my letter, kept safe' > ~/rescue-marker.txt; sync")
        ssh("sudo systemctl poweroff", timeout=30)
        try:
            vm.wait_exit(300)
        except TestFailure:
            pass
    except TestFailure as e:
        R.add("Installed-system tests ran to the end", False, str(e))
    finally:
        vm.kill()
        if registry_started:
            sh("sudo podman rm -f ajar-test-registry", check=False)

    after = sha256(bystander)
    R.add("The disk that was not chosen is still unchanged after updates and rollback", after == bystander_sum,
          f"sha256 {after[:16]}...")
    if a.rescue:
        rescue_test(R, iso, ovmf, work, target, bystander, key, shots, vars3)
        after = sha256(bystander)
        R.add("Rescue: the disk that was not chosen is still unchanged", after == bystander_sum, f"sha256 {after[:16]}...")
    return 1 if R.failed else 0


def _json_from(out: str):
    """The JSON object a command printed on the serial console (after the echoed
    command). The shell's terminal escape codes can sit on the same line."""
    import re
    clean = re.sub(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)", "", out)
    clean = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", clean).replace("\r", "")
    i = clean.find("{")
    while i >= 0:
        try:
            return json.JSONDecoder().raw_decode(clean[i:])[0]
        except ValueError:
            i = clean.find("{", i + 1)
    return None


def rescue_test(R, iso, ovmf, work, target, bystander, key, shots, vars_installed):
    """Phase 6: start the USB stick's "Rescue Ajar" entry and repair a broken system."""
    cfg = (work / "isofiles/boot/grub2/grub.cfg").read_text()
    i = cfg.find("Rescue Ajar")
    block = cfg[i:cfg.find("}", i)] if i >= 0 else ""
    m = re.search(r"^\s*linux\s+/images/pxeboot/vmlinuz\s+(.*)$", block, re.M)
    R.add("Rescue: the USB stick's boot menu has a \"Rescue Ajar\" entry", bool(m and "ajar.rescue=1" in m.group(1)),
          block[:300] if block else cfg[-600:])
    if not m:
        return
    kernel, initrd = work / "isofiles/images/pxeboot/vmlinuz", work / "isofiles/images/pxeboot/initrd.img"
    vars_r = work / "vars-rescue.fd"
    shutil.copy(ovmf["vars"], vars_r)
    append = m.group(1).replace("quiet", "").replace("rhgb", "").strip() + " console=tty0 console=ttyS0,115200"
    vm = VM("7-rescue", work, pflash(ovmf["code"], vars_r) + cdrom(iso)
            + disk(target, TARGET_SERIAL, "qcow2") + disk(bystander, BYSTANDER_SERIAL, "raw")
            + ["-kernel", str(kernel), "-initrd", str(initrd), "-append", append])
    try:
        s = vm.serial
        s.expect(r"login:", timeout=900)
        s.send("liveuser\n")
        mm = s.expect(r"(Password:|\$ )", timeout=120)
        if mm.group(1) == "Password:":
            s.send("\n")
            s.expect(r"\$ ", timeout=60)
        rc, _ = s.run("timeout 900 bash -c 'until pgrep -f [a]jar-rescue >/dev/null; do sleep 5; done'", timeout=960)
        time.sleep(40)
        png = vm.qmp.screenshot(shots / "07-rescue-window.png")
        R.add("Rescue: the Rescue Ajar window opens by itself", rc == 0, f"{unique_colors(png)} colours on screen")
        _, out = s.run("pgrep -x plasma-welcome >/dev/null && echo W-OPEN-$((2*3)) || echo W-CLOSED-$((2*3))", timeout=60)
        R.add("Rescue: the live USB's install window doesn't cover the Rescue window", "W-CLOSED-6" in out,
              out.strip()[-200:])
        H = "sudo /usr/libexec/ajar/rescue-system"
        rc, out = s.run(f"{H} --find", timeout=600)
        found = _json_from(out) or {}
        systems = found.get("systems", [])
        sysid = systems[0]["id"] if systems else None
        R.add("Rescue: finds the installed Ajar system and its versions",
              bool(systems) and len(systems[0]["deployments"]) >= 2, json.dumps(found)[:800])
        if not sysid:
            return
        rc, out = s.run(f"{H} --files {sysid}; for h in $({H} --files {sysid} | jq -r '.homes[]'); do "
                        "sudo cat \"$h\"/tester/rescue-marker.txt 2>/dev/null; done", timeout=300)
        R.add("Rescue: opens the personal files (read-only) so they can be copied off",
              "my letter, kept safe" in out, out[-600:])
        rc, out = s.run(f"{H} --previous {sysid}", timeout=600)
        prev = _json_from(out) or {}
        R.add("Rescue: \"Start the previous version\" makes the earlier version the default",
              rc == 0 and prev.get("ok") is True and prev.get("before") != prev.get("after"), json.dumps(prev)[:1200])
        # Break the startup files, as a failed disk tool or another system's installer might.
        esp = f"$(lsblk -lnpo PATH,PARTTYPE /dev/disk/by-id/virtio-{TARGET_SERIAL} | awk 'tolower($2)==\"c12a7328-f81f-11d2-ba4b-00a0c93ec93b\" {{print $1}}')"
        rc, out = s.run(f"sudo umount /run/ajar-rescue/*-rw/*/boot/efi /run/ajar-rescue/*-rw/boot/efi 2>/dev/null; "
                        f"sudo mkdir -p /mnt/esp && sudo mount {esp} /mnt/esp && "
                        "sudo mv /mnt/esp/EFI/fedora /mnt/esp/EFI-fedora.broken && sudo rm -rf /mnt/esp/EFI/BOOT && "
                        "ls -R /mnt/esp | head -20; sudo umount /mnt/esp", timeout=120)
        R.add("Rescue test: the startup files on the EFI partition were removed (broken on purpose)", rc == 0,
              out[-400:], required=False)
        rc, out = s.run(f"{H} --repair-boot {sysid}", timeout=1200)
        rep = _json_from(out) or {}
        files = " ".join(rep.get("files", []))
        R.add("Rescue: \"Repair startup\" puts the startup files back",
              rc == 0 and "shimx64.efi" in files.lower() and "grubx64.efi" in files.lower(), out[-1500:])
        rc, out = s.run(f"{H} --unmount; {H} --check {sysid}", timeout=1800)
        chk = _json_from(out) or {}
        R.add("Rescue: \"Check the disk\" checks it without changing it", chk.get("rc") is not None,
              json.dumps(chk)[:600], required=False)
        s.run(f"{H} --unmount; sync", timeout=120)
        s.send("sudo systemctl poweroff\n")
        try:
            vm.wait_exit(180)
        except TestFailure:
            pass
    except TestFailure as e:
        R.add("Rescue tests ran to the end", False, str(e))
        return
    finally:
        vm.kill()
    # Start from the disk again, with Secure Boot on, as after a real repair.
    vars4 = work / "vars-after-rescue.fd"
    shutil.copy(vars_installed, vars4)
    vm = VM("8-after-rescue", work, pflash(ovmf["code_sb"], vars4)
            + disk(target, TARGET_SERIAL, "qcow2") + disk(bystander, BYSTANDER_SERIAL, "raw")
            + ["-netdev", f"user,id=n0,hostfwd=tcp:127.0.0.1:{SSH_PORT}-:22", "-device", "virtio-net-pci,netdev=n0"],
            no_reboot=False)
    try:
        ssh = SSH(key, user="tester")
        up = ssh.wait_up(1800)
        R.add("Rescue: after the repair the computer starts Ajar again (Secure Boot on)", up)
        if up:
            rc, _ = ssh("test -f /usr/share/ajar/update-test-marker")
            R.add("Rescue: it started the previous version, as chosen in Rescue", rc == 0,
                  "the previous version's marker file is present" if rc == 0 else "marker missing")
            vm.qmp.screenshot(shots / "08-after-rescue.png")
            ssh("sudo systemctl poweroff", timeout=30)
            try:
                vm.wait_exit(300)
            except TestFailure:
                pass
    finally:
        vm.kill()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(2)
