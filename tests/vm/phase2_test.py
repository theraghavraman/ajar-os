#!/usr/bin/env python3
"""Phase 2 virtual machine test for Ajar: Windows apps, the Universal
Installer, the app center, terminal package commands and file types.

The image is installed onto a virtual disk with bootc (the installer itself
is covered by the phase 1 test), started in QEMU/KVM, and a test user is
logged in to KDE Plasma automatically.  Checks run over SSH inside that
user's desktop session.  Ajar's dialogs answer from a file of test answers
(only possible because the test creates /etc/ajar/test-mode as root); every
dialog is logged, so the test can check that warnings really appear.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shlex
import subprocess
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qemu_vm import VM, TestFailure, unique_colors  # noqa: E402

SSH_PORT = 2222
HOME = "/var/home/tester"
S = f"{HOME}/ajar-samples"
LOG = f"{HOME}/.local/share/ajar/test/log.jsonl"          # fixed paths: apps started by
ANSWERS = f"{HOME}/.local/share/ajar/test/answers.json"   # the desktop read them too


class Results:
    def __init__(self, out: Path):
        self.out = out
        self.items: list[dict] = []

    def add(self, name, ok, detail="", required=True):
        self.items.append({"name": name, "ok": bool(ok), "detail": str(detail).strip(), "required": required})
        mark = "PASS" if ok else ("FAIL" if required else "WARN")
        print(f"[{mark}] {name}: {str(detail).strip()[:400]}", flush=True)
        self.write()
        self.publish("running")

    def write(self):
        (self.out / "results.json").write_text(json.dumps(self.items, indent=2))
        lines = ["| Check | Result | Detail |", "|---|---|---|"]
        for i in self.items:
            res = "pass" if i["ok"] else ("FAIL" if i["required"] else "warning")
            d = i["detail"].replace("\n", " ").replace("|", "/")[:300]
            lines.append(f"| {i['name']} | {res} | {d} |")
        (self.out / "results.md").write_text("\n".join(lines) + "\n")

    def publish(self, note=""):
        """Push the results so far to the test-results-phase2 branch, so a
        long run can be followed while it is still going."""
        import os
        import tempfile
        token, repo = os.environ.get("GH_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
        if not token or not repo:
            return
        d = tempfile.mkdtemp()
        try:
            subprocess.run(f"cp -r {shlex.quote(str(self.out))}/. {d}/", shell=True)
            run = os.environ.get("RUN_URL", "")
            (Path(d) / "README.md").write_text(
                f"# Phase 2 VM test results\n\n- Commit: {os.environ.get('GITHUB_SHA', '')[:7]}\n"
                f"- Run: {run}\n- State: {note or 'running'}\n\n" + (self.out / "results.md").read_text())
            subprocess.run(
                "git init -q -b test-results-phase2 && git add -A && "
                "git -c user.name=github-actions[bot] -c user.email=41898282+github-actions[bot]@users.noreply.github.com "
                "commit -q -m 'Phase 2 results (in progress)' && "
                f"git push -q -f https://x-access-token:{token}@github.com/{repo}.git test-results-phase2",
                shell=True, cwd=d, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        except Exception as e:  # noqa: BLE001
            print("publish failed:", e)
        finally:
            subprocess.run(["rm", "-rf", d])

    @property
    def failed(self):
        return any(not i["ok"] and i["required"] for i in self.items)


def sh(cmd, check=True, **kw):
    print(f"+ {cmd}", flush=True)
    return subprocess.run(cmd, shell=True, check=check, text=True, **kw)


class SSH:
    def __init__(self, key: Path, user: str):
        self.key, self.user = key, user

    def base(self):
        return ["-i", str(self.key), "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
                "-o", "ConnectTimeout=10", "-o", "LogLevel=ERROR", "-o", "BatchMode=yes"]

    def __call__(self, command, timeout=600, quiet=False):
        cmd = ["ssh", *self.base(), "-p", str(SSH_PORT), f"{self.user}@127.0.0.1", command]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, input="")
        except subprocess.TimeoutExpired:
            return 124, f"timed out after {timeout}s"
        out = (p.stdout + p.stderr).strip()
        if not quiet:
            print(f"$ {command[:300]}\n{out[-1500:]}", flush=True)
        return p.returncode, out

    def put(self, src: Path, dest: str):
        sh(f"scp -r -P {SSH_PORT} {' '.join(map(shlex.quote, self.base()))} {shlex.quote(str(src))} "
           f"{self.user}@127.0.0.1:{shlex.quote(dest)}")

    def wait_up(self, timeout=900):
        end = time.time() + timeout
        while time.time() < end:
            if self("true", timeout=20, quiet=True)[0] == 0:
                return True
            time.sleep(10)
        return False


ENV_SCRIPT = r"""
export XDG_RUNTIME_DIR=/run/user/$(id -u)
export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus
# Take the display settings from the running Plasma session
pid=$(pgrep -u "$(id -u)" -x plasmashell | head -1)
if [ -n "$pid" ]; then
    while IFS= read -r -d '' kv; do
        case "$kv" in
            WAYLAND_DISPLAY=*|DISPLAY=*|XAUTHORITY=*|XDG_SESSION_TYPE=*|XDG_CURRENT_DESKTOP=*|KDE_SESSION_VERSION=*|KDE_FULL_SESSION=*|XDG_SESSION_ID=*|QT_QPA_PLATFORMTHEME=*|XDG_DATA_DIRS=*)
                export "$kv" ;;
        esac
    done < /proc/$pid/environ
fi
export AJAR_TEST_ANSWERS=@ANSWERS@ AJAR_TEST_LOG=@LOG@
export PATH=$HOME/.local/bin:$PATH
""".replace("@ANSWERS@", ANSWERS).replace("@LOG@", LOG)


class Session:
    """Runs commands as the logged-in test user, inside the desktop session."""

    def __init__(self, ssh: SSH, vm: VM, out: Path):
        self.ssh, self.vm, self.out = ssh, vm, out
        self.answers: dict = {}

    def __call__(self, command, timeout=600, quiet=False):
        # timeout inside the VM too, so a stuck program can't hold up the test
        limit = max(30, int(timeout) - 20)
        return self.ssh(f"source ~/ajar-env.sh; timeout -k 15 {limit} bash -c {shlex.quote(command)}",
                        timeout=timeout, quiet=quiet)

    def set_answers(self, **answers):
        self.answers.update(answers)
        data = json.dumps(self.answers)
        return self.ssh(f"mkdir -p $(dirname {ANSWERS}) && cat > {ANSWERS} <<'EOF'\n{data}\nEOF", quiet=True)

    def log(self):
        rc, out = self.ssh(f"cat {LOG} 2>/dev/null", quiet=True)
        events = []
        for line in out.splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                pass
        return events

    def clear_log(self):
        self.ssh(f": > {LOG}", quiet=True)

    def events(self, dialog_id):
        return [e for e in self.log() if e.get("id") == dialog_id]

    def wait_file(self, path, timeout=180, contains=None):
        end = time.time() + timeout
        while time.time() < end:
            rc, out = self.ssh(f"cat {shlex.quote(path)} 2>/dev/null", quiet=True)
            if rc == 0 and out and (contains is None or contains in out):
                return out
            time.sleep(3)
        return None

    def screenshot(self, name):
        p = self.out / name
        try:
            self.vm.qmp.screenshot(p)
            return p
        except Exception as e:  # noqa: BLE001
            print("screenshot failed:", e)
            return None

    def windows(self, term):
        """Titles of open windows that match `term`, from KWin's window
        search (the one KRunner uses); None if KWin can't be asked."""
        rc, out = self("busctl --user --json=short call org.kde.KWin /WindowsRunner org.kde.krunner1 Match s "
                       + shlex.quote(term), quiet=True)
        try:
            data = json.loads(out.strip().splitlines()[-1])["data"][0]
        except (IndexError, ValueError, KeyError, TypeError):
            return None
        return [str(m[1]) for m in data if isinstance(m, list) and len(m) > 1]

    def launch_entry(self, desktop, timeout=60):
        """Start a menu entry the way the menu does."""
        rc, out = self(f"timeout {timeout} kioclient exec {shlex.quote(desktop)}", timeout=timeout + 30)
        if rc != 0:
            rc, out = self("python3 -c \"import sys,subprocess;sys.path.insert(0,'/usr/lib/ajar/python');"
                           "from ajar import common;d=common.read_desktop(sys.argv[1]);"
                           "subprocess.Popen(common.split_exec(d['Exec']),start_new_session=True)\" "
                           + shlex.quote(desktop), timeout=60)
        return rc, out


def make_disk(image: str, work: Path, key: Path) -> Path:
    disk = work / "disk.raw"
    sh(f"truncate -s 80G {disk}")
    sh(f"sudo podman run --rm --privileged --pid=host --security-opt label=type:unconfined_t "
       f"-v /var/lib/containers:/var/lib/containers -v /dev:/dev -v {work}:/work {image} "
       f"bootc install to-disk --via-loopback --generic-image --wipe --filesystem btrfs "
       f"--root-ssh-authorized-keys /work/{key.name}.pub "
       f"--karg console=tty0 --karg console=ttyS0,115200 --karg systemd.wants=sshd.service "
       f"--target-imgref ghcr.io/theraghavraman/ajar-os:latest /work/disk.raw")
    sh(f"sudo chown $(id -u):$(id -g) {disk}")
    return disk


def setup_user(root: SSH):
    script = f"""
set -e
id tester >/dev/null 2>&1 || useradd -m -G wheel -c 'Ajar Tester' tester
echo 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/tester
install -d -o tester -g tester -m 700 {HOME}/.ssh
install -o tester -g tester -m 600 /root/.ssh/authorized_keys {HOME}/.ssh/authorized_keys 2>/dev/null || \
  install -o tester -g tester -m 600 /var/roothome/.ssh/authorized_keys {HOME}/.ssh/authorized_keys
mkdir -p /etc/sddm.conf.d /etc/plasmalogin.conf.d /etc/ajar
printf '[Autologin]\\nUser=tester\\nSession=plasma\\n' > /etc/sddm.conf.d/zz-ajar-test.conf
printf '[Autologin]\\nUser=tester\\nSession=plasma.desktop\\nRelogin=true\\n' > /etc/plasmalogin.conf.d/zz-ajar-test.conf
printf '[Autologin]\\nUser=tester\\nSession=plasma.desktop\\nRelogin=true\\n' >> /etc/plasmalogin.conf
systemctl status display-manager --no-pager | head -5 || true
touch /etc/ajar/test-mode
# Skip KDE's first-start setup (it creates the first account; the test makes its own)
touch /etc/plasma-setup-done
loginctl enable-linger tester
# The test drives the desktop over SSH, which polkit counts as a remote login.
# Let the test user set up disk images the way the person at the computer can
# (udisks allows that to the active local session without a password).
cat > /etc/polkit-1/rules.d/49-ajar-test.rules <<'RULES'
polkit.addRule(function(action, subject) {{
  if (subject.user == "tester" &&
      (action.id == "org.freedesktop.udisks2.loop-setup" ||
       action.id == "org.freedesktop.udisks2.filesystem-mount")) {{
    return polkit.Result.YES;
  }}
}});
RULES
"""
    rc, out = root(f"bash -c {shlex.quote(script)}")
    if rc != 0:
        raise TestFailure("could not create the test user:\n" + out)


def md5_uri(path):
    return hashlib.md5(("file://" + path).encode()).hexdigest()


# --- Test sections ----------------------------------------------------------

def test_windows(t: Session, R: Results):
    W = f"{S}/windows"
    t(f"mkdir -p ~/Downloads ~/Documents && echo secret > ~/secret-home.txt && echo secret > ~/Documents/secret-docs.txt"
      f" && chmod -R a-x+X {S} && cp {W}/hello64.exe ~/Downloads/ && setfattr -n user.xdg.origin.url "
      f"-v https://downloads.example.invalid/hello64.exe ~/Downloads/hello64.exe")
    rc, mime = t("xdg-mime query filetype ~/Downloads/hello64.exe; xdg-mime query default application/x-ms-dos-executable"
                 "; xdg-mime query default application/x-msi")
    R.add("Windows programs open with Ajar's Windows App Runner", "ajar-windows.desktop" in mime, mime)

    def debug():
        return t("tail -n 15 ~/.local/share/ajar/windows/*/last-run.log 2>/dev/null | tail -n 40; "
                 f"tail -n 5 {LOG}", quiet=True)[1]

    def win_file(slug, name):
        rc, out = t(f"cat ~/.local/share/ajar/windows/{slug}/prefix/drive_c/ajar-test/{name}.txt 2>/dev/null")
        return out if rc == 0 else ""

    # 64-bit program, downloaded: warning must be shown, files hidden
    t.clear_log()
    t.set_answers(**{"windows-first-run": {"answer": True, "checkboxes": {"add_menu": True}}})
    # Double-click in the file manager: open Dolphin with the file selected, press Enter
    t("pkill -u tester dolphin; (setsid dolphin --new-window --select ~/Downloads/hello64.exe >/dev/null 2>&1 &); sleep 12",
      timeout=60)
    t.screenshot("02a-dolphin-before-enter.png")
    t.vm.qmp.send_keys(["ret"])
    time.sleep(6)
    t.screenshot("02b-after-double-click.png")
    # KDE asks "Would you like to launch this file?" with Cancel selected: choose Launch
    t.vm.qmp.send_keys(["shift", "tab"])
    time.sleep(1)
    t.vm.qmp.send_keys(["ret"])
    time.sleep(6)
    t.screenshot("02c-after-launch.png")
    rc, out = t("for i in $(seq 90); do "
                "ls ~/.local/share/ajar/windows/*/prefix/drive_c/ajar-test/hello64.txt 2>/dev/null && break; sleep 4; done",
                timeout=900)
    t("pkill -u tester dolphin || true", quiet=True)
    ev = t.events("windows-first-run")
    R.add("Warning shown before a downloaded Windows program runs",
          bool(ev) and ev[0].get("warning") is True and "came from" in ev[0].get("text", ""),
          (ev[0].get("text", "")[:200] if ev else "no dialog logged"))
    rc, out = t("cat ~/.local/share/ajar/windows/*/prefix/drive_c/ajar-test/hello64.txt")
    R.add("64-bit Windows program runs (double-click)", "arch=x64" in out, out if "arch=x64" in out else out + debug())
    R.add("Windows program can't see personal files by default",
          "home-visible=no" in out and "docs-visible=no" in out, out)
    rc, ents = t("grep -l 'ajar-windows' ~/.local/share/applications/ajar-win-*.desktop; "
                 "grep -h '^Icon=' ~/.local/share/applications/ajar-win-*.desktop")
    R.add("Windows program added to the app menu with its icon", "ajar-win-" in ents and ".png" in ents, ents)
    # Second start from the menu, no second warning
    t.clear_log()
    desk = next((l for l in ents.splitlines() if l.endswith(".desktop")), "")
    if desk:
        t.launch_entry(desk)
        time.sleep(30)
    rc, out = t("cat ~/.local/share/ajar/windows/*/prefix/drive_c/ajar-test/hello64.txt | wc -l")
    R.add("Windows program starts again from the menu", out.strip().endswith("2") or out.strip() == "2", out)
    R.add("No second warning for a file already allowed", not t.events("windows-first-run"),
          json.dumps(t.events("windows-first-run"))[:200])

    # 32-bit program
    t.set_answers(**{"windows-first-run": {"answer": True, "checkboxes": {"add_menu": False}}})
    t(f"ajar-windows {W}/hello32.exe", timeout=900)
    rc, out = t("cat ~/.local/share/ajar/windows/*/prefix/drive_c/ajar-test/hello32.txt")
    R.add("32-bit Windows program runs", "arch=x86" in out, out if "arch=x86" in out else out + debug())

    # Allowed personal folders
    t.set_answers(**{"windows-first-run": {"answer": True, "checkboxes": {"allow_files": True, "add_menu": False}}})
    t(f"ajar-windows {W}/allowed-files.exe", timeout=900)
    rc, out = t("cat ~/.local/share/ajar/windows/*/prefix/drive_c/ajar-test/allowed.txt")
    R.add("Windows program sees Documents when the user allows it", "docs-visible=yes" in out, out)

    # Batch file
    t.set_answers(**{"windows-first-run": {"answer": True}})
    t(f"ajar-windows {W}/test.bat", timeout=900)
    rc, out = t("cat ~/.local/share/ajar/windows/*/prefix/drive_c/ajar-test/batch.txt")
    R.add("Windows batch file (.bat) runs", "ran batch" in out, out)

    # MSI installer: shortcut becomes a menu entry, which starts the app
    t.clear_log()
    t.set_answers(**{"windows-first-run": {"answer": True}})
    rc, out = t(f"ajar-windows {W}/ajar-test-app.msi", timeout=1200)
    rc, ents = t("grep -l 'Ajar Test App' ~/.local/share/applications/ajar-win-*.desktop")
    R.add(".msi installer installs and adds a menu entry", rc == 0 and ".desktop" in ents,
          ents + "\n" + json.dumps(t.events("windows-installed"))[:300] + ("" if rc == 0 else debug()))
    desk = next((l for l in ents.splitlines() if l.endswith(".desktop")), "")
    if desk:
        t.launch_entry(desk)
        time.sleep(8)
        t.screenshot("02-windows-app.png")
        time.sleep(15)
    rc, out = t("cat ~/.local/share/ajar/windows/*/prefix/drive_c/ajar-test/msi-app.txt", quiet=True)
    for _ in range(10):
        if "ran msi-app" in out:
            break
        time.sleep(5)
        rc, out = t("cat ~/.local/share/ajar/windows/*/prefix/drive_c/ajar-test/msi-app.txt", quiet=True)
    R.add("App installed from the .msi starts from the menu", "ran msi-app" in out, out)

    # A program Wine can't run: the user gets alternatives
    t.clear_log()
    t.set_answers(**{"windows-first-run": {"answer": True}, "windows-failed": "web"})
    t(f"ajar-windows {W}/broken.exe", timeout=900)
    ev = t.events("windows-failed")
    urls = t.events("open-url")
    ok = bool(ev) and set(ev[0].get("options", [])) >= {"linux", "web", "vm"} and bool(urls)
    R.add("When a Windows program fails, Linux, web and virtual machine choices are offered", ok,
          json.dumps(ev[:1])[:300] + " " + json.dumps(urls[:1])[:200] + ("" if ok else debug()))

    # Game mode (Proton through umu-launcher)
    t.set_answers(**{"windows-first-run": {"answer": True, "checkboxes": {"game": True, "add_menu": False}},
                     "proton-download": {"answer": True}})
    rc, gout = t(f"ajar-windows {W}/game.exe", timeout=2400)
    rc, out = t("cat ~/.local/share/ajar/windows/*/prefix/drive_c/ajar-test/game.txt")
    t("cp ~/.local/share/ajar/windows/game*/last-run.log /tmp/game-last-run.log 2>/dev/null; true", quiet=True)
    full = t("cat /tmp/game-last-run.log", quiet=True)[1]
    (t.out / "game-mode-log.txt").write_text(full[-60000:])
    glog = t("grep -E ' E: |rror|not found|No such' /tmp/game-last-run.log | tail -n 15; "
             "tail -n 10 ~/.local/share/ajar/windows/game*/last-run.log; ls ~/.local/share/umu "
             "~/.local/share/Steam/compatibilitytools.d 2>&1 | head", quiet=True)[1]
    R.add("Game mode runs a Windows program with Proton (umu-launcher)", "arch=x64" in out,
          out if "arch=x64" in out else gout[-800:] + "\n" + glog[-2500:], required=False)
    R.add("Game mode hides personal files", "home-visible=no" in out, out, required=False)

    # Screenshot of the real first-run dialog (not answered by the test)
    t.ssh(f"cp {W}/hello64.exe ~/Downloads/another-program.exe; setfattr -n user.xdg.origin.url "
          "-v https://downloads.example.invalid/another-program.exe ~/Downloads/another-program.exe", quiet=True)
    t.ssh("source ~/ajar-env.sh; unset AJAR_TEST_ANSWERS; (ajar-windows ~/Downloads/another-program.exe "
          ">/dev/null 2>&1 &) ; sleep 12", timeout=60)
    t.screenshot("03-windows-first-run-dialog.png")
    t("pkill -f 'ajar-windows .*another-program' || true")


def windows_diagnostics(t: Session, R: Results):
    """Facts for fixing Windows problems; not pass/fail checks."""
    W = f"{S}/windows"
    cmds = [
        "echo DISPLAY=$DISPLAY WAYLAND=$WAYLAND_DISPLAY XAUTH=$XAUTHORITY; ls -la /tmp/.X11-unix $XDG_RUNTIME_DIR | head -30",
        "getenforce; rpm -qa | grep -i -E '^wine' | sort | head -30; ls /usr/lib64/wine /usr/lib/wine 2>&1 | head",
        "ls -Z /usr/lib64/wine/i386-windows/ntdll.dll /usr/bin/wine 2>&1",
        "rpm -ql wine-core | grep -E 'windows/ntdll|wow64' | head; rpm -q --qf '%{ARCH}\\n' wine-core",
        f"rm -rf ~/plainpfx; WINEPREFIX=$HOME/plainpfx WINEDEBUG=err+all timeout -s KILL 180 wine {W}/hello32.exe "
        "> ~/plain32.log 2>&1; WINEPREFIX=$HOME/plainpfx wineserver -k; grep -v MESA ~/plain32.log | tail -12; "
        "cat ~/plainpfx/drive_c/ajar-test/hello32.txt",
        f"sudo semodule -DB; rm -rf ~/pfxd; (WINEPREFIX=$HOME/pfxd timeout -s KILL 150 wine {W}/hello32.exe > ~/plain32d.log 2>&1 &); "
        "sleep 40; ps -eZ | grep -i -E 'wine|preloader' | head -8; sleep 115; WINEPREFIX=$HOME/pfxd wineserver -k; "
        "sudo journalctl --no-pager -b --since '-4min' | grep -i 'avc:.*denied' | grep -v -E 'bootupd|tuned' | sort | uniq -c | sort -rn | head -12; "
        "sudo semodule -B; ls -Z /usr/bin/wine* /usr/lib64/wine-wow64/wine/x86_64-unix/wine* 2>/dev/null | head",
        "sudo journalctl --no-pager -b | grep -i -E 'avc:.*denied' | tail -15; getsebool selinuxuser_execmod; "
        "ls -Z $(rpm -ql wine-core | grep -E 'i386-windows/ntdll.dll$')",
        f"old=$(getsebool selinuxuser_execmod | awk '{{print $3}}'); sudo setsebool selinuxuser_execmod 1; WINEPREFIX=$HOME/plainpfx3 WINEDEBUG=err+all timeout -s KILL 180 wine {W}/hello32.exe "
        "> ~/plain32c.log 2>&1; WINEPREFIX=$HOME/plainpfx3 wineserver -k; sudo setsebool selinuxuser_execmod $old; "
        "grep -v MESA ~/plain32c.log | tail -8; echo EXECMOD-RESULT; cat ~/plainpfx3/drive_c/ajar-test/hello32.txt",
        f"sudo setenforce 0; WINEPREFIX=$HOME/plainpfx2 WINEDEBUG=err+all timeout -s KILL 180 wine {W}/hello32.exe "
        "> ~/plain32b.log 2>&1; WINEPREFIX=$HOME/plainpfx2 wineserver -k; sudo setenforce 1; "
        "grep -v MESA ~/plain32b.log | tail -8; echo PERMISSIVE-RESULT; cat ~/plainpfx2/drive_c/ajar-test/hello32.txt",
        "env | grep -E 'DISPLAY|XAUTH|WAYLAND'",
        "sudo ausearch -m avc -ts boot 2>/dev/null | tail -25 || sudo journalctl -k --no-pager | grep -i avc | tail -25",
        "bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /var/home --bind /tmp /tmp cat /proc/self/mountinfo | "
        "grep -E ' / | /tmp | /usr ' | head",
        "p=$(ls -d ~/.local/share/ajar/windows/ajar-test-app*/prefix | head -1); "
        "WINEPREFIX=$p timeout 60 wine 'C:\\Program Files\\Ajar Test App\\ajartest.exe' 2>&1 | tail -8; "
        "cat $p/drive_c/ajar-test/msi-app.txt; ls -R \"$p/drive_c/ProgramData/Microsoft/Windows/Start Menu\" | head -20; "
        "find ~/.local/share/ajar/windows/ajar-test-app*/home/.local/share/applications -name '*.desktop' -exec cat {} \\;",
        "tail -n 40 ~/.local/share/ajar/windows/game*/last-run.log 2>/dev/null; ls ~/.local/share/umu ~/.local/share/Steam 2>&1 | head",
    ]
    out = []
    for c in cmds:
        rc, o = t(c, timeout=420)
        out.append(f"$ {c}\n{o}")
    (t.out / "windows-diagnostics.txt").write_text("\n\n".join(out))
    R.add("Windows diagnostics collected", True, "see windows-diagnostics.txt", required=False)


def test_installer(t: Session, R: Results):
    P = f"{S}/packages"
    rc, out = t(f"cd {P} && for f in *; do printf '%s ' \"$f\"; xdg-mime query filetype \"$f\"; done")
    rc2, out2 = t("for m in application/vnd.debian.binary-package application/x-rpm application/x-arch-package "
                  "application/vnd.appimage application/x-iso9660-appimage application/vnd.flatpak.ref "
                  "application/vnd.snap; do echo \"$m $(xdg-mime query default $m)\"; done")
    R.add("Packages from every Linux family open with the Universal Installer",
          out2.count("ajar-install.desktop") >= 6, out + "\n" + out2)
    yes = {"answer": True}
    t.set_answers(**{"install-confirm": yes, "box-create-ubuntu": yes, "box-create-fedora": yes,
                     "box-create-arch": yes, "box-create-debian": yes, "script-confirm": "run",
                     "snap-unsupported": None})
    cases = [
        ("deb", "ajar-test-deb_1.0.0_all.deb", "ajar-ubuntu-ajar-test-deb.desktop", "ubuntu"),
        ("rpm", "ajar-test-rpm-1.0.0-1.noarch.rpm", "ajar-fedora-ajar-test-rpm.desktop", "fedora"),
        ("arch", "ajar-test-arch-1.0.0-1-any.pkg.tar.zst", "ajar-arch-ajar-test-arch.desktop", "arch"),
    ]
    for kind, fname, desk, distro in cases:
        t.clear_log()
        t(f"cp {P}/{fname} ~/Downloads/ && setfattr -n user.xdg.origin.url "
          f"-v https://packages.example.invalid/{fname} ~/Downloads/{fname}")
        start = time.time()
        rc, out = t(f"timeout 2400 ajar-install ~/Downloads/{fname}", timeout=2500)
        info = t.events("install-info")
        R.add(f"{kind}: source, signature and contents shown before installing (with internet warning)",
              bool(info) and info[0].get("downloaded") is True and bool(info[0].get("signature")),
              json.dumps(info[:1])[:300])
        path = f"{HOME}/.local/share/applications/{desk}"
        rc, ent = t(f"cat {path}")
        R.add(f"{kind}: installed in the {distro} box and added to the menu ({time.time() - start:.0f} s)",
              rc == 0 and "Exec=" in ent, ent[:300] or out[-500:])
        if rc == 0:
            t.launch_entry(path)
            got = t.wait_file(f"{HOME}/.cache/ajar-test/{kind}.json", 120)
            R.add(f"{kind}: app starts from the menu and its dependency (jq) works",
                  bool(got) and distro.split("-")[0] in got, got or "no output file")
    # AppImage
    t.clear_log()
    rc, out = t(f"ajar-install {P}/Ajar_Test-x86_64.AppImage", timeout=600)
    rc, ent = t("cat ~/.local/share/applications/appimage-*.desktop; ls -l ~/Applications/")
    R.add("AppImage: copied to Applications and added to the menu with its icon",
          "X-AppImage-Path" in ent and "Icon=/" in ent, ent[:400])
    d = t("ls ~/.local/share/applications/appimage-*.desktop | head -1", quiet=True)[1].strip()
    if d:
        t.launch_entry(d)
    got = t.wait_file(f"{HOME}/.cache/ajar-test/appimage.json", 90)
    R.add("AppImage: app starts from the menu", bool(got), got or "no output file")
    # Flatpak
    t.clear_log()
    rc, out = t(f"ajar-install {P}/org.kde.kcalc.flatpakref", timeout=2400)
    rc, lst = t("flatpak list --app --columns=application")
    R.add("Flatpak (.flatpakref): installed from Flathub", "org.kde.kcalc" in lst, lst + out[-300:])
    rc, ent = t("ls ~/.local/share/flatpak/exports/share/applications/org.kde.kcalc.desktop")
    if rc == 0:
        t.launch_entry(f"{HOME}/.local/share/flatpak/exports/share/applications/org.kde.kcalc.desktop")
        time.sleep(25)
        t.screenshot("05-flatpak-app.png")
        rc, ps = t("flatpak ps --columns=application")
        R.add("Flatpak: app starts from the menu", "org.kde.kcalc" in ps, ps)
        t("flatpak kill org.kde.kcalc || true")
    # tar.gz app, plain tar.gz, snap, script
    t.clear_log()
    t(f"ajar-install {P}/ajar-test-tar-1.0.tar.gz", timeout=300)
    d = t("ls ~/.local/share/applications/tar-*.desktop | head -1", quiet=True)[1].strip()
    if d:
        t.launch_entry(d)
    got = t.wait_file(f"{HOME}/.cache/ajar-test/tar.json", 60)
    R.add("App in a .tar.gz: unpacked, added to the menu and starts", bool(d) and bool(got), f"{d} {got}")
    t.clear_log()
    t(f"ajar-install {P}/photos.tar.gz", timeout=120)
    R.add("Ordinary .tar.gz archive is handed to the archive manager (Ark)", bool(t.events("open-ark")),
          json.dumps(t.log()[-3:])[:300])
    t.clear_log()
    t(f"ajar-install {P}/hello_1.0_amd64.snap", timeout=120)
    ev = t.events("snap-unsupported")
    R.add("Snap package: explains why and offers to look for the app elsewhere", bool(ev),
          (ev[0].get("text", "")[:200] if ev else "no message"))
    t.clear_log()
    t(f"ajar-install {P}/install-tool.sh", timeout=120)
    got = t.wait_file(f"{HOME}/.cache/ajar-test-script.txt", 30)
    R.add("Installer script (.sh): shown first, then runs without administrator rights",
          bool(t.events("script-confirm")) and bool(got), json.dumps(t.events("script-confirm"))[:200])
    # Screenshot of a real install dialog
    t.ssh(f"source ~/ajar-env.sh; unset AJAR_TEST_ANSWERS; (ajar-install ~/Downloads/ajar-test-deb_1.0.0_all.deb "
          ">/dev/null 2>&1 &); sleep 12", timeout=60)
    t.screenshot("04-install-dialog.png")
    t("pkill -f 'ajar-install .*ajar-test-deb' || true")


def test_terminal_and_center(t: Session, R: Results):
    rc, out = t("bash -ic 'type -p dnf apt pacman'")
    R.add("dnf, apt and pacman in a terminal point to the compatibility boxes",
          out.count("/usr/libexec/ajar/shims/") >= 3, out)
    rc, out = t("bash -ic 'dnf install -y cowsay' 2>&1 | tail -5; ~/.local/bin/cowsay moo", timeout=900)
    R.add("'dnf install' in a terminal installs into the Fedora box and the command works", "moo" in out and "<" in out, out[-500:])
    rc, out = t("bash -ic 'apt install -y figlet' 2>&1 | tail -3; ~/.local/bin/figlet Ajar", timeout=900)
    R.add("'apt install' in a terminal installs into the Ubuntu box", rc == 0 and "|" in out, out[-400:])
    rc, out = t("ajar-apps --list --json")
    try:
        items = json.loads(out)
    except ValueError:
        items = []
    kinds = {i.get("kind") for i in items}
    R.add("Ajar Apps lists apps from every source in one place",
          {"box", "appimage", "flatpak", "windows", "tar"} <= kinds,
          ", ".join(f"{i['name']} ({i['source']})" for i in items)[:400])
    rc, out = t("ajar-apps --search calculator --json", timeout=600)
    try:
        found = json.loads(out)
    except ValueError:
        found = []
    sources = sorted({f["source"] for f in found})
    R.add("Ajar Apps search finds apps on Flathub and in the Linux boxes",
          "Flathub" in sources and len(sources) >= 2, ", ".join(sources))
    ai = next((i for i in items if i["kind"] == "appimage"), None)
    deb = next((i for i in items if i["kind"] == "box" and i.get("package") == "ajar-test-deb"), None)
    if ai:
        t(f"ajar-apps --remove {ai['id']} --yes")
        rc, out = t(f"ls {ai['path']} {' '.join(ai.get('desktop_files', []))} 2>&1")
        R.add("Ajar Apps removes an AppImage and its menu entry", "No such file" in out and rc != 0, out)
    if deb:
        t(f"ajar-apps --remove {deb['id']} --yes", timeout=600)
        rc, out = t("distrobox enter ajar-ubuntu -- dpkg -s ajar-test-deb 2>&1 | head -2; "
                    "ls ~/.local/share/applications/ajar-ubuntu-ajar-test-deb.desktop 2>&1")
        R.add("Ajar Apps removes a .deb app from its box and the menu",
              "not installed" in out or "is not installed" in out, out)
    t.ssh("source ~/ajar-env.sh; unset AJAR_TEST_ANSWERS; (ajar-apps >/dev/null 2>&1 &); sleep 15", timeout=60)
    t.screenshot("06-ajar-apps.png")
    t("pkill -f /usr/bin/ajar-apps || true")


PROCESS = {"libreoffice": "soffice", "f3d": "f3d"}


def test_file_types(t: Session, R: Results):
    rc, report = t("cat /usr/share/ajar/default-apps-report.txt")
    expected = {}
    missing_defaults = []
    for line in report.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[0] == "OK":
            expected[parts[1]] = parts[2]
        elif parts and parts[0] == "MISSING":
            missing_defaults.append(parts[1])
    R.add("Every file type in Ajar's list has a default app in the image", not missing_defaults,
          "missing: " + ", ".join(missing_defaults) if missing_defaults else f"{len(expected)} types")
    rc, man = t(f"cat {S}/files/manifest.json")
    manifest = json.loads(man)
    t.set_answers(**{"disk-image": "browse", "whatis-unknown": None, "whatis-known": "open"})
    by_group: dict[str, list] = {}
    for f in manifest["files"]:
        by_group.setdefault(f["group"], []).append(f)
    # How launching works in this session (for fixing problems)
    png = f"{S}/files/sample.png"
    diag = []
    for c in (f"which xdg-open kde-open kde-open6 kioclient kioclient6; XDG_UTILS_DEBUG_LEVEL=3 timeout 60 xdg-open {png}; echo rc=$?",
              "sleep 8; pgrep -a gwenview; pgrep -a -u tester kded6 | head -2; pgrep -a -u tester kwin | head -2",
              "journalctl --user -n 40 --no-pager 2>&1 | tail -40",
              f"pkill gwenview; timeout 25 gwenview {png}; echo rc=$?",
              "loginctl list-sessions; loginctl show-user tester | head -20"):
        rc, o = t(c, timeout=200)
        diag.append(f"$ {c}\n{o}")
    (t.out / "file-launch-diagnostics.txt").write_text("\n\n".join(diag))
    t("pkill gwenview || true", quiet=True)
    for group, files in by_group.items():
        if group == "unknown":
            continue
        R.publish(f"running: files ({group})")
        problems, oks, opened = [], 0, []
        t(f"mkdir -p ~/Samples/{group} && cp " + " ".join(f"{S}/files/{shlex.quote(f['file'])}" for f in files)
          + f" ~/Samples/{group}/", quiet=True)
        for f in files:
            path = f"{HOME}/Samples/{group}/{f['file']}"
            rc, mime = t(f"xdg-mime query filetype {shlex.quote(path)}", quiet=True)
            mime = mime.strip().splitlines()[-1] if mime.strip() else ""
            rc, app = t(f"xdg-mime query default {shlex.quote(mime)}", quiet=True)
            app = app.strip()
            if not app:
                problems.append(f"{f['file']}: {mime} has no app")
                continue
            if app.startswith("ajar-"):
                t.clear_log()
                t(f"timeout 300 xdg-open {shlex.quote(path)}; sleep 5", timeout=330, quiet=True)
                ok = bool([e for e in t.log() if e.get("kind") != "message" or e.get("level") != "error"])
                (oks := oks + 1) if ok else problems.append(f"{f['file']}: {app} showed nothing")
                continue
            rc, execline = t(f"grep -m1 '^Exec=' /usr/share/applications/{app} "
                             f"~/.local/share/applications/{app} 2>/dev/null | head -1", quiet=True)
            prog = execline.split("Exec=", 1)[-1].split()[0] if "Exec=" in execline else app
            prog = Path(prog).name
            pattern = PROCESS.get(prog, prog)
            # "[s]office" matches soffice but not this command's own shell
            # (pkill -f on the plain name would end the shell running it).
            safe = shlex.quote(f"[{pattern[0]}]{pattern[1:]}")
            # xdg-open hands the file to KDE the way a double-click in Dolphin
            # does, and returns once the app is started.
            # The test closes apps by force; LibreOffice would then offer to
            # recover the last document instead of opening the next one.
            fresh = "; rm -rf ~/.config/libreoffice" if pattern == "soffice" else ""
            t(f"pkill -u tester -f {safe}; sleep 2{fresh}; timeout 90 xdg-open {shlex.quote(path)}; true",
              timeout=150, quiet=True)
            seen, win = False, None
            app_name = t(f"grep -m1 '^Name=' /usr/share/applications/{app} | cut -d= -f2", quiet=True)[1].strip()
            for i in range(30):
                time.sleep(2)
                stem = f["file"].rsplit(".", 1)[0]
                # A window named after the file proves the file loaded; the
                # app's own name only counts once the app had time to load it.
                match = t.windows(f["file"]) or t.windows(stem) or []
                if not match and i >= 12 and app_name:
                    match = [w + " (app window, file name not in title)" for w in
                             (t.windows(app_name.split()[0]) or [])]
                match = [w for w in match if "Recovery" not in w]
                if match:
                    seen, win = True, match[0]
                    break
            if seen:
                oks += 1
                opened.append(f"{f['file']} [{win[:40]}]")
                if f["file"] in ("sample.docx", "sample.pdf", "sample.heic", "sample.stl"):
                    time.sleep(6)
                    t.screenshot(f"07-open-{f['file'].replace('.', '-')}.png")
            else:
                problems.append(f"{f['file']}: {mime} -> {app}, no {pattern} window appeared "
                                f"(window search: {json.dumps(t.windows(f['file']))[:200]})")
            t(f"pkill -u tester -f {safe}; true", quiet=True)
        R.add(f"File types: {group} ({oks}/{len(files)} open with a good default app)", not problems,
              "; ".join(problems) or ", ".join(opened) or ", ".join(f["file"] for f in files))
    # Thumbnails: open each folder in Dolphin with previews on
    t("mkdir -p ~/.local/share/dolphin/view_properties/global && "
      "printf '[Dolphin]\\nPreviewsShown=true\\nViewMode=0\\n' > ~/.local/share/dolphin/view_properties/global/.directory",
      quiet=True)
    thumbs_ok, thumbs_missing = [], []
    for group, files in by_group.items():
        if group in ("unknown", "code"):
            continue
        wait = 90 if group == "3d" else 25  # 3D previews are drawn without a graphics card here
        t(f"pkill -u tester dolphin; (dolphin --new-window ~/Samples/{group} >/dev/null 2>&1 &); sleep {wait}",
          timeout=wait + 40, quiet=True)
        if group == "3d":
            rc, diag = t("for f in ~/Samples/3d/*; do echo \"$f: $(xdg-mime query filetype \"$f\")\"; done; "
                         "grep -H MimeType /usr/share/thumbnailers/*.thumbnailer 2>/dev/null; "
                         "ls /usr/lib64/qt6/plugins/kf6/thumbcreator/ 2>/dev/null", quiet=True)
            (t.out / "thumbnail-diagnostics.txt").write_text(diag)
        if group == "images":
            t.screenshot("08-thumbnails-images.png")
        for f in files:
            h = md5_uri(f"{HOME}/Samples/{group}/{f['file']}")
            rc, _ = t(f"ls ~/.cache/thumbnails/*/{h}.png", quiet=True)
            (thumbs_ok if rc == 0 else thumbs_missing).append(f["file"])
    t("pkill -u tester dolphin || true", quiet=True)
    expect = {"sample.png", "sample.jpg", "sample.gif", "sample.webp", "sample.tiff", "sample.bmp", "sample.svg",
              "sample.psd", "sample.heic", "sample.avif", "sample.jxl", "sample.dng", "sample.pdf", "sample.docx",
              "sample.pptx", "sample.mp4", "sample.mkv", "sample.webm", "sample.mov", "sample.avi",
              "sample.ttf", "sample.otf", "sample.stl", "sample.obj", "sample.ply", "sample.gltf", "sample.glb"}
    missing_expected = sorted(expect & set(thumbs_missing))
    R.add(f"Thumbnails for pictures, videos, PDFs, fonts and 3D models ({len(expect) - len(missing_expected)} of {len(expect)})",
          not missing_expected, "missing: " + ", ".join(missing_expected) if missing_expected else "all shown")
    R.add(f"Thumbnails for other files ({len(thumbs_ok)} of {len(thumbs_ok) + len(thumbs_missing)} in total)", True,
          "shown as icons: " + ", ".join(sorted(set(thumbs_missing) - expect)), required=False)
    # Files identified by content
    t.clear_log()
    t.set_answers(**{"whatis-known": "open", "whatis-unknown": "text"})
    t(f"ajar-whatis {S}/files/photo-without-ending; ajar-whatis {S}/files/mystery.xyzq")
    w = t.events("whatis")
    opened = t.events("whatis-open")
    R.add("A file with no name ending is identified by its content and opened with the right app",
          any(e.get("mime") == "image/png" for e in w) and any("gwenview" in e.get("desktop", "") for e in opened),
          json.dumps(w)[:300] + json.dumps(opened)[:200])
    R.add("An unknown file gets a plain explanation and choices", bool(t.events("whatis-unknown")),
          json.dumps(t.events("whatis-unknown"))[:300])
    # Disk image: browse inside
    t.clear_log()
    # Started through the user's service manager, like an app started from the
    # desktop (a command run over SSH would count as a remote login, which
    # udisks doesn't allow to set up disk images).
    t(f"systemd-run --user --wait --collect --quiet ajar-disk-image {S}/files/sample.iso", timeout=180)
    ev = t.events("disk-mounted")
    mounts = ev[0].get("mounts") if ev else []
    rc, out = t(f"cat {shlex.quote(mounts[0])}/readme.txt" if mounts else "false")
    R.add("Disk image (.iso): the files inside can be opened", "Ajar sample" in out, json.dumps(ev)[:300])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True)
    ap.add_argument("--samples", required=True, type=Path)
    ap.add_argument("--workdir", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--only", default="windows,windiag,installer,terminal,files")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    work = a.workdir / "phase2"
    work.mkdir(parents=True, exist_ok=True)
    R = Results(a.out)
    key = work / "id_test"
    if not key.exists():
        sh(f"ssh-keygen -q -t ed25519 -N '' -f {key}")
    vm = None
    try:
        disk = make_disk(a.image, work, key)
        R.add("Image installed onto a virtual disk with bootc", disk.exists())
        vars_copy = work / "OVMF_VARS.fd"
        sh(f"cp /usr/share/OVMF/OVMF_VARS_4M.fd {vars_copy}")
        vm = VM("phase2", work, [
            "-drive", "if=pflash,format=raw,unit=0,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd",
            "-drive", f"if=pflash,format=raw,unit=1,file={vars_copy}",
            "-drive", f"file={disk},if=none,id=d0,format=raw,cache=unsafe,discard=unmap",
            "-device", "virtio-blk-pci,drive=d0",
            "-netdev", f"user,id=n0,hostfwd=tcp:127.0.0.1:{SSH_PORT}-:22",
            "-device", "virtio-net-pci,netdev=n0",
            "-device", "virtio-tablet-pci",
        ], memory_gb=11, cpus=4, no_reboot=False)
        root = SSH(key, "root")
        up = root.wait_up(900)
        R.add("Installed system starts and accepts SSH", up)
        if not up:
            raise TestFailure("no SSH")
        setup_user(root)
        tester = SSH(key, "tester")
        tester(f"cat > ~/ajar-env.sh <<'EOF'\n{ENV_SCRIPT}\nEOF")
        tester.put(a.samples, S)
        root("systemctl restart display-manager")
        t = Session(tester, vm, a.out)
        desktop = False
        for _ in range(60):
            if tester("pgrep -u tester plasmashell", quiet=True)[0] == 0:
                desktop = True
                break
            time.sleep(5)
        tester(f"cat > ~/ajar-env.sh <<'EOF'\n{ENV_SCRIPT}\nEOF")
        tester("pkill -u tester plasma-welcome; true", quiet=True)
        # Keep the screen on and unlocked during the test
        tester("source ~/ajar-env.sh; kwriteconfig6 --file kscreenlockerrc --group Daemon --key Autolock false; "
               "kwriteconfig6 --file kscreenlockerrc --group Daemon --key LockOnResume false; "
               "for g in AC Battery LowBattery; do "
               "kwriteconfig6 --file powerdevilrc --group $g --group Display --key TurnOffDisplayWhenIdle false; "
               "kwriteconfig6 --file powerdevilrc --group $g --group Display --key DimDisplayWhenIdle false; "
               "kwriteconfig6 --file powerdevilrc --group $g --group SuspendAndShutdown --key AutoSuspendAction 0; done; "
               "qdbus6 org.kde.Solid.PowerManagement /org/kde/Solid/PowerManagement reparseConfiguration 2>/dev/null; "
               "(setsid nohup kde-inhibit --power --screenSaver sleep 100000 >/dev/null 2>&1 &); true")
        time.sleep(20)
        shot = t.screenshot("01-desktop.png")
        R.add("Test user logged in to KDE Plasma", desktop and shot is not None and unique_colors(shot) > 1500,
              f"colours: {unique_colors(shot) if shot else 0}")
        rc, out = t("wine --version; umu-run --help 2>&1 | head -2; cat /usr/share/ajar/phase2-packages.txt")
        R.add("Wine, umu-launcher and the phase 2 apps are installed", "wine-" in out, out[:600])
        rc, out = t("sudo semodule -l | grep ajar_wine32")
        R.add("SELinux rule that lets 32-bit Windows programs load is installed", "ajar_wine32" in out, out,
              required=False)
        # Apps that KDE starts (double-click, xdg-open) get their display
        # settings from the user's service manager, not from this shell.
        rc, before = t("systemctl --user show-environment | grep -E '^(WAYLAND_DISPLAY|DISPLAY)='", quiet=True)
        rc, now = t("echo WAYLAND_DISPLAY=$WAYLAND_DISPLAY; echo DISPLAY=$DISPLAY", quiet=True)
        same = sorted(before.split()) == sorted(now.split())
        R.add("Apps started by KDE get the desktop's display settings", same,
              f"service manager: {before.split()} desktop: {now.split()}", required=False)
        if not same:
            t("systemctl --user import-environment WAYLAND_DISPLAY DISPLAY XAUTHORITY; "
              "dbus-update-activation-environment --systemd WAYLAND_DISPLAY DISPLAY XAUTHORITY", quiet=True)
        t("(dolphin --new-window ~ >/dev/null 2>&1 &); sleep 12", timeout=60, quiet=True)
        wins = t.windows("Dolphin")
        R.add("The test can see which windows are open", bool(wins),
              json.dumps(wins)[:300])
        t("pkill -u tester dolphin || true", quiet=True)
        sections = a.only.split(",")
        for name, fn in (("windiag", windows_diagnostics), ("windows", test_windows), ("installer", test_installer),
                         ("terminal", test_terminal_and_center), ("files", test_file_types)):
            if name not in sections:
                continue
            R.publish(f"running: {name}")
            try:
                fn(t, R)
            except Exception as e:  # noqa: BLE001
                traceback.print_exc()
                R.add(f"{name} tests crashed", False, repr(e))
            R.publish(f"finished: {name}")
        t.ssh(f"cp {LOG} /tmp/ 2>/dev/null; cat {LOG}", quiet=True)
        rc, log = t.ssh(f"cat {LOG}", quiet=True)
        (a.out / "dialog-log.jsonl").write_text(log)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        R.add("Test run crashed", False, repr(e))
    finally:
        if vm:
            vm.kill()
    return 1 if R.failed else 0


if __name__ == "__main__":
    sys.exit(main())
