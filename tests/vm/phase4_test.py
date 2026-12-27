#!/usr/bin/env python3
"""Phase 4 virtual machine tests for Ajar: desktops and the Desktop Switcher.

--mode boot:   install one desktop's image onto a virtual disk with bootc,
               start it, log a test user in through that desktop's own login
               screen (automatic login) and save a screenshot.
--mode switch: install the KDE image, switch to GNOME with the Desktop
               Switcher (from a registry on the test machine), restart, check
               that files stayed and each desktop kept its own look settings,
               then go back and check again.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qemu_vm import VM, TestFailure, unique_colors  # noqa: E402
from phase2_test import SSH, SSH_PORT, Results as _Results, sh  # noqa: E402

HOME = "/var/home/tester"
CATALOG = Path(__file__).resolve().parents[2] / "build_files" / "desktops.json"


class Results(_Results):
    branch = "test-results-phase4"
    title = "Phase 4 VM test results"

    def publish(self, note=""):
        token, repo = os.environ.get("GH_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
        if not token or not repo:
            return
        d = tempfile.mkdtemp()
        try:
            subprocess.run(f"cp -r {shlex.quote(str(self.out))}/. {d}/", shell=True)
            (Path(d) / "README.md").write_text(
                f"# {self.title}\n\n- Commit: {os.environ.get('GITHUB_SHA', '')[:7]}\n"
                f"- Run: {os.environ.get('RUN_URL', '')}\n- State: {note or 'running'}\n\n"
                + (self.out / "results.md").read_text())
            subprocess.run(
                f"git init -q -b {self.branch} && git add -A && "
                "git -c user.name=github-actions[bot] -c user.email=41898282+github-actions[bot]@users.noreply.github.com "
                "commit -q -m 'Phase 4 results' && "
                f"git push -q -f https://x-access-token:{token}@github.com/{repo}.git {self.branch}",
                shell=True, cwd=d, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
        except Exception as e:  # noqa: BLE001
            print("publish failed:", e)
        finally:
            subprocess.run(["rm", "-rf", d])


def catalog():
    return {d["id"]: d for d in json.loads(CATALOG.read_text())["desktops"]}


def make_disk(image: str, target_ref: str, work: Path, key: Path) -> Path:
    disk = work / "disk.raw"
    if disk.exists():
        disk.unlink()
    sh(f"truncate -s 80G {disk}")
    sh(f"sudo podman run --rm --privileged --pid=host --security-opt label=type:unconfined_t "
       f"-v /var/lib/containers:/var/lib/containers -v /dev:/dev -v {work}:/work {image} "
       f"bootc install to-disk --via-loopback --generic-image --wipe --filesystem btrfs "
       f"--root-ssh-authorized-keys /work/{key.name}.pub "
       f"--karg console=tty0 --karg console=ttyS0,115200 --karg systemd.wants=sshd.service "
       f"--target-imgref {target_ref} /work/disk.raw")
    sh(f"sudo chown $(id -u):$(id -g) {disk}")
    return disk


def start_vm(name, work, disk, memory_gb=8):
    vars_copy = work / f"OVMF_VARS-{name}.fd"
    if not vars_copy.exists():
        sh(f"cp /usr/share/OVMF/OVMF_VARS_4M.fd {vars_copy}")
    return VM(name, work, [
        "-drive", "if=pflash,format=raw,unit=0,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd",
        "-drive", f"if=pflash,format=raw,unit=1,file={vars_copy}",
        "-drive", f"file={disk},if=none,id=d0,format=raw,cache=unsafe,discard=unmap",
        "-device", "virtio-blk-pci,drive=d0",
        "-netdev", f"user,id=n0,hostfwd=tcp:127.0.0.1:{SSH_PORT}-:22",
        "-device", "virtio-net-pci,netdev=n0",
        "-device", "virtio-tablet-pci",
    ], memory_gb=memory_gb, cpus=4, no_reboot=False)


def autologin_script(d):
    """Shell lines that make the desktop's own login screen log the test user in."""
    s, dm = d["session"], d["dm"]
    if dm == "gdm":
        return ("mkdir -p /etc/gdm; printf '[daemon]\\nAutomaticLoginEnable=True\\nAutomaticLogin=tester\\n"
                "WaylandEnable=true\\n' > /etc/gdm/custom.conf\n")
    if dm == "lightdm":
        return ("usermod -aG autologin tester; mkdir -p /etc/lightdm/lightdm.conf.d; "
                f"printf '[Seat:*]\\nautologin-user=tester\\nautologin-session={s}\\nautologin-user-timeout=0\\n' "
                "> /etc/lightdm/lightdm.conf.d/zz-ajar-test.conf\n")
    if dm == "sddm":
        return ("mkdir -p /etc/sddm.conf.d; "
                f"printf '[Autologin]\\nUser=tester\\nSession={s}.desktop\\nRelogin=true\\n' "
                "> /etc/sddm.conf.d/zz-ajar-test.conf\n")
    if dm == "plasmalogin":
        return ("mkdir -p /etc/plasmalogin.conf.d /etc/sddm.conf.d; "
                "printf '[Autologin]\\nUser=tester\\nSession=plasma.desktop\\nRelogin=true\\n' "
                "> /etc/plasmalogin.conf.d/zz-ajar-test.conf; "
                "printf '[Autologin]\\nUser=tester\\nSession=plasma.desktop\\nRelogin=true\\n' >> /etc/plasmalogin.conf; "
                "touch /etc/plasma-setup-done\n")
    if dm == "cosmic-greeter":
        # cosmic-greeter runs on greetd; greetd's "initial session" logs in once at startup.
        return ("for f in /etc/greetd/cosmic-greeter.toml /usr/share/greetd/cosmic-greeter.toml; do "
                "[ -f \"$f\" ] && { mkdir -p /etc/greetd; cp -n \"$f\" /etc/greetd/cosmic-greeter.toml; break; }; done; "
                "grep -q initial_session /etc/greetd/cosmic-greeter.toml 2>/dev/null || "
                "printf '\\n[initial_session]\\ncommand = \"start-cosmic\"\\nuser = \"tester\"\\n' >> /etc/greetd/cosmic-greeter.toml; "
                "cat /etc/greetd/cosmic-greeter.toml; systemctl cat cosmic-greeter.service | grep -i exec\n")
    return ""


def setup_user(root: SSH, d, extra=""):
    script = f"""
set -e
id tester >/dev/null 2>&1 || useradd -m -G wheel -c 'Ajar Tester' tester
echo 'tester:ajar-test-password' | chpasswd
echo 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/tester
install -d -o tester -g tester -m 700 {HOME}/.ssh
install -o tester -g tester -m 600 /root/.ssh/authorized_keys {HOME}/.ssh/authorized_keys 2>/dev/null || \\
  install -o tester -g tester -m 600 /var/roothome/.ssh/authorized_keys {HOME}/.ssh/authorized_keys
mkdir -p /etc/ajar
touch /etc/ajar/test-mode
loginctl enable-linger tester
{autologin_script(d)}
{extra}
"""
    rc, out = root(f"bash -c {shlex.quote(script)}", timeout=300)
    if rc != 0:
        raise TestFailure("could not set up the test user:\n" + out)
    return out


def wait_process(ssh: SSH, proc: str, timeout=420):
    end = time.time() + timeout
    while time.time() < end:
        q = shlex.quote(proc)
        if ssh(f"pgrep -u tester -x {q} >/dev/null || pgrep -u tester -f {q} >/dev/null", quiet=True)[0] == 0:
            return True
        time.sleep(8)
    return False


def session_env(proc):
    """Commands that load the display settings of the running desktop."""
    return (f"pid=$(pgrep -u tester -x {proc} | head -1); [ -n \"$pid\" ] || pid=$(pgrep -u tester -f {proc} | head -1); "
            "export XDG_RUNTIME_DIR=/run/user/$(id -u) DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus; "
            "if [ -n \"$pid\" ]; then while IFS= read -r -d '' kv; do case \"$kv\" in "
            "WAYLAND_DISPLAY=*|DISPLAY=*|XAUTHORITY=*|XDG_SESSION_TYPE=*|XDG_CURRENT_DESKTOP=*|SWAYSOCK=*|NIRI_SOCKET=*|I3SOCK=*) "
            "export \"$kv\";; esac; done < /proc/$pid/environ; fi; "
            "[ -n \"$WAYLAND_DISPLAY\" ] || [ -n \"$DISPLAY\" ] || export WAYLAND_DISPLAY=wayland-0; ")


def reboot(root: SSH, vm: VM):
    root("systemctl reboot", timeout=30, quiet=True)
    time.sleep(30)
    return root.wait_up(900)


# --------------------------------------------------------------- boot mode
def boot_test(a, R: Results, work: Path, key: Path):
    d = catalog()[a.desktop]
    disk = make_disk(a.image, f"ghcr.io/theraghavraman/{d['image']}:latest", work, key)
    vm = start_vm(f"p4-{d['id']}", work, disk)
    try:
        root = SSH(key, "root")
        up = root.wait_up(900)
        R.add(f"{d['name']}: the installed system starts", up)
        if not up:
            raise TestFailure("no SSH")
        rc, conf = root("cat /usr/share/ajar/desktop.conf; grep PRETTY_NAME /usr/lib/os-release; "
                        "systemctl is-enabled display-manager.service; readlink -f /etc/systemd/system/display-manager.service")
        R.add(f"{d['name']}: the image is the {d['name']} image, with its own login screen",
              f"ID={d['id']}\n" in conf + "\n" and d["name"] in conf, conf)
        setup_user(root, d)
        tester = SSH(key, "tester")
        root("systemctl restart display-manager", timeout=120)
        up = wait_process(tester, d["process"])
        time.sleep(25)
        shot = vm.qmp.screenshot(R.out / f"01-{d['id']}-desktop.png")
        colors = unique_colors(shot)
        rc, sess = root("loginctl list-sessions --no-legend; for s in $(loginctl list-sessions --no-legend | awk '$3==\"tester\"{print $1}'); "
                        "do loginctl show-session $s -p Type -p Desktop -p State -p Remote; done")
        R.add(f"{d['name']}: the test user is logged in through the login screen and the desktop is running",
              up and "Remote=no" in sess, f"{d['process']} running: {up}; {colors} colours; " + sess.replace("\n", "; "))
        R.add(f"{d['name']}: the screen shows a graphical desktop", colors > 40,
              f"{colors} colours, see 01-{d['id']}-desktop.png", required=False)
        rc, lst = tester("ajar-desktops --list")
        R.add(f"{d['name']}: the Desktop Switcher lists every desktop and marks this one",
              f"* {d['id']} " in lst and lst.count("ghcr.io/theraghavraman/") == len(catalog()), lst)
        tester(session_env(d["process"]) + "(setsid ajar-desktops >/tmp/ajar-desktops.log 2>&1 &); sleep 20; cat /tmp/ajar-desktops.log")
        vm.qmp.screenshot(R.out / f"02-{d['id']}-switcher.png")
        rc, info = root("systemctl is-active ajar-desktop-settings.service; rpm -q kde-partitionmanager mediawriter; "
                        "ls /usr/share/applications/ajar-desktops.desktop")
        R.add(f"{d['name']}: the settings keeper ran, and the partition manager and USB writer are installed",
              info.startswith("active") and "not installed" not in info, info, required=False)
    finally:
        try:
            root("journalctl -b --no-pager -u display-manager -u ajar-desktop-settings | tail -80 > /tmp/dm.log; true", quiet=True)
            subprocess.run(f"scp -P {SSH_PORT} {' '.join(map(shlex.quote, root.base()))} root@127.0.0.1:/tmp/dm.log "
                           f"{shlex.quote(str(R.out / ('dm-' + d['id'] + '.log')))}", shell=True, timeout=60)
        except Exception:  # noqa: BLE001
            pass
        vm.kill()


# ------------------------------------------------------------- switch mode
KDE_LOOK = "[Settings]\ngtk-theme-name=AjarTestKDELook\n"
GNOME_LOOK = "[Settings]\ngtk-theme-name=AjarTestGNOMELook\n"


def switch_test(a, R: Results, work: Path, key: Path):
    cat = catalog()
    kde, gnome = cat["kde"], cat["gnome"]
    disk = make_disk(a.image, "10.0.2.2:5000/ajar-os:latest", work, key)
    vm = start_vm("p4-switch", work, disk, memory_gb=10)
    try:
        root = SSH(key, "root")
        if not root.wait_up(900):
            raise TestFailure("no SSH")
        extra = ("mkdir -p /etc/containers/registries.conf.d; "
                 "printf '[[registry]]\\nlocation = \"10.0.2.2:5000\"\\ninsecure = true\\n' "
                 "> /etc/containers/registries.conf.d/50-ajar-test.conf\n"
                 "printf '{\"registry\": \"10.0.2.2:5000\"}' > /etc/ajar/desktops-override.json\n"
                 + autologin_script(gnome))
        setup_user(root, kde, extra)
        tester = SSH(key, "tester")
        # A restart, so the settings keeper notes that the test user's desktop is KDE.
        if not reboot(root, vm):
            raise TestFailure("no SSH after the first restart")
        up = wait_process(tester, kde["process"])
        tester("mkdir -p ~/Documents ~/.config/gtk-3.0; echo 'my own file' > ~/Documents/keep.txt; "
               f"printf {shlex.quote(KDE_LOOK)} > ~/.config/gtk-3.0/settings.ini; cat ~/.local/share/ajar/desktops/last-desktop")
        vm.qmp.screenshot(R.out / "10-kde-before.png")
        tester(session_env(kde["process"]) + "(setsid ajar-desktops >/tmp/ajar-desktops.log 2>&1 &); sleep 20")
        vm.qmp.screenshot(R.out / "11-desktop-switcher.png")
        tester("pkill -f '[a]jar-desktops'; true", quiet=True)
        R.add("KDE Plasma is running before the switch", up)

        t0 = time.time()
        rc, out = tester("sudo ajar-desktops --switch gnome --yes", timeout=3600)
        rc2, st = tester("ajar-desktops --status --json")
        staged = '"staged": "gnome"' in st
        R.add("Desktop Switcher: GNOME is downloaded and waits for a restart", rc == 0 and staged,
              f"rc={rc}, {int(time.time() - t0)} s; " + st[-600:] + " | " + out[-600:])
        if not staged:
            raise TestFailure("switch failed")
        up = reboot(root, vm)
        R.add("One restart starts the new system", up)
        on_gnome = wait_process(tester, gnome["process"])
        time.sleep(20)
        vm.qmp.screenshot(R.out / "12-gnome-after-switch.png")
        rc, conf = tester("cat /usr/share/ajar/desktop.conf; cat ~/Documents/keep.txt; "
                          "echo ---; cat ~/.config/gtk-3.0/settings.ini 2>/dev/null; echo ---; "
                          "cat ~/.local/share/ajar/desktops/kde/.config/gtk-3.0/settings.ini")
        R.add("After the switch: GNOME is running and the test user is logged in", on_gnome and "ID=gnome" in conf, conf)
        R.add("After the switch: personal files are still there", "my own file" in conf, conf)
        parts = conf.split("---")
        R.add("After the switch: KDE's look settings are kept aside, not used by GNOME",
              len(parts) >= 3 and "AjarTestKDELook" not in parts[1] and "AjarTestKDELook" in parts[2], conf)
        tester(f"printf {shlex.quote(GNOME_LOOK)} > ~/.config/gtk-3.0/settings.ini")
        rc, st = tester("ajar-desktops --status --json")
        R.add("The Desktop Switcher offers to go back to KDE Plasma", '"previous": "kde"' in st, st[-400:])

        rc, out = tester("sudo ajar-desktops --back --yes", timeout=900)
        R.add("Go back: ready after one restart", rc == 0, out[-600:])
        up = reboot(root, vm)
        on_kde = wait_process(tester, kde["process"])
        time.sleep(20)
        vm.qmp.screenshot(R.out / "13-kde-after-going-back.png")
        rc, conf = tester("cat /usr/share/ajar/desktop.conf; cat ~/Documents/keep.txt; echo ---; "
                          "cat ~/.config/gtk-3.0/settings.ini; echo ---; "
                          "cat ~/.local/share/ajar/desktops/gnome/.config/gtk-3.0/settings.ini")
        parts = conf.split("---")
        R.add("After going back: KDE Plasma is running again", up and on_kde and "ID=kde" in conf, conf)
        R.add("After going back: files are there and KDE's own look settings are back, GNOME's kept for later",
              "my own file" in conf and len(parts) >= 3 and "AjarTestKDELook" in parts[1] and "AjarTestGNOMELook" in parts[2],
              conf)
    finally:
        vm.kill()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["boot", "switch"], required=True)
    ap.add_argument("--desktop", default="kde")
    ap.add_argument("--image", required=True)
    ap.add_argument("--workdir", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    work = a.workdir / "phase4"
    work.mkdir(parents=True, exist_ok=True)
    R = Results(a.out)
    R.branch = f"test-results-phase4-{a.desktop if a.mode == 'boot' else 'switch'}"
    key = work / "id_test"
    if not key.exists():
        sh(f"ssh-keygen -q -t ed25519 -N '' -f {key}")
    try:
        (boot_test if a.mode == "boot" else switch_test)(a, R, work, key)
        R.add("Test ran to the end", True)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        R.add("Test ran to the end", False, f"{type(e).__name__}: {e}")
    R.write()
    R.publish("finished")
    return 1 if R.failed else 0


if __name__ == "__main__":
    sys.exit(main())
