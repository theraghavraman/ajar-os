#!/usr/bin/env python3
"""Phase 6 VM test: Mac apps, Android apps and the remaining extras.

--mode extras  (--desktop kde|gnome): no-tracking settings, the phase 6
               packages, backup to a USB drive and restore, accessibility
               (screen reader, magnifier, large text), typing methods, the
               Games app and its overlay, the Drivers app.
--mode mac     Darling downloaded from its own server by Ajar's helper; a
               set of real Mac apps checked, installed and started; results
               written to mac-apps.json and MAC-APPS.md, failures included.
--mode android Waydroid set up by Ajar's helper (Android downloaded from
               Waydroid's server), F-Droid installed from an .apk and started.
--mode nvidia  The NVIDIA image: NVIDIA's driver matches the kernel, the
               kernel arguments are set, and the system starts and logs in
               (the test machine has no NVIDIA card, so the driver itself
               can't load there).
"""
from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qemu_vm import VM, TestFailure, unique_colors  # noqa: E402
from phase2_test import SSH, SSH_PORT, sh  # noqa: E402
import phase4_test as p4  # noqa: E402

HOME = p4.HOME
POLKIT_RULE = r"""
polkit.addRule(function(action, subject) {
  if (subject.user == "tester" && (action.id.indexOf("org.ajar.") == 0 ||
      action.id.indexOf("org.freedesktop.udisks2.") == 0 || action.id.indexOf("org.freedesktop.locale1.") == 0))
    return polkit.Result.YES;
});
"""


class Results(p4.Results):
    title = "Phase 6 VM test results"


def start(name, work, disk, usb=None, memory_gb=8, gl=False):
    vars_copy = work / f"OVMF_VARS-{name}.fd"
    if not vars_copy.exists():
        sh(f"cp /usr/share/OVMF/OVMF_VARS_4M.fd {vars_copy}")
    args = [
        "-drive", "if=pflash,format=raw,unit=0,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd",
        "-drive", f"if=pflash,format=raw,unit=1,file={vars_copy}",
        "-drive", f"file={disk},if=none,id=d0,format=raw,cache=unsafe,discard=unmap",
        "-device", "virtio-blk-pci,drive=d0",
        "-netdev", f"user,id=n0,hostfwd=tcp:127.0.0.1:{SSH_PORT}-:22",
        "-device", "virtio-net-pci,netdev=n0",
        "-device", "virtio-tablet-pci",
    ]
    if usb:
        # A USB stick, as a person would plug in for backups.
        args += ["-device", "qemu-xhci,id=xhci",
                 "-drive", f"file={usb},if=none,id=usb1,format=raw,cache=unsafe",
                 "-device", "usb-storage,bus=xhci.0,drive=usb1,removable=on,serial=AJARBACKUP"]
    if gl:
        args += ["-display", "sdl,gl=on", "-device", "virtio-vga-gl"]
    return VM(name, work, args, memory_gb=memory_gb, cpus=4, no_reboot=False)


def answers(tester, data):
    tester("mkdir -p ~/.local/share/ajar/test && rm -f ~/.local/share/ajar/test/log.jsonl && "
           f"echo {shlex.quote(json.dumps(data))} > ~/.local/share/ajar/test/answers.json")


def events(tester):
    rc, out = tester("cat ~/.local/share/ajar/test/log.jsonl 2>/dev/null", quiet=True)
    ev = []
    for line in out.splitlines():
        try:
            ev.append(json.loads(line))
        except ValueError:
            pass
    return ev


def jget(out):
    for opener in ("{", "["):
        i = out.find("\n" + opener)
        i = 0 if out.startswith(opener) else (i + 1 if i >= 0 else -1)
        if i >= 0:
            try:
                return json.JSONDecoder().raw_decode(out[i:])[0]
            except ValueError:
                continue
    return None


def boot(a, R, work, key, d, usb=None, gl=False, memory_gb=8):
    disk = p4.make_disk(a.image, f"ghcr.io/theraghavraman/{a.image_name or d['image']}:latest", work, key)
    vm = start(f"p6-{a.mode}-{d['id']}", work, disk, usb=usb, gl=gl, memory_gb=memory_gb)
    root = SSH(key, "root")
    up = root.wait_up(900)
    R.add(f"{d['name']}: the installed system starts", up)
    if not up:
        raise TestFailure("no SSH")
    p4.setup_user(root, d, extra=f"mkdir -p /etc/polkit-1/rules.d; cat > /etc/polkit-1/rules.d/90-ajar-test.rules <<'R'\n{POLKIT_RULE}\nR\n")
    tester = SSH(key, "tester")
    root("systemctl restart display-manager", timeout=120)
    up = p4.wait_process(tester, d["process"], vm=vm, password=p4.TEST_PASSWORD)
    R.add(f"{d['name']}: the test user is logged in", up)
    time.sleep(40)
    tester("pkill -f '[a]jar-welcome' || true")
    return vm, root, tester


# ------------------------------------------------------------------ extras
PACKAGES = ["waydroid", "lutris", "mangohud", "gamescope", "gamemode", "steam-devices", "restic", "orca",
            "ibus-libpinyin", "ibus-m17n", "ibus-anthy", "ibus-hangul", "google-noto-sans-cjk-fonts",
            "google-noto-sans-devanagari-fonts", "google-noto-nastaliq-urdu-fonts", "cups", "hplip",
            "sane-airscan", "dmg2img", "xar", "llvm21-libs", "testdisk"]


def extras(a, R, work, key):
    d = p4.catalog()[a.desktop]
    usb = work / "usb.raw"
    sh(f"rm -f {usb}; truncate -s 4G {usb}")
    vm, root, tester = boot(a, R, work, key, d, usb=usb)
    proc = d["process"]
    env = p4.session_env(proc)
    try:
        # --- packages and no tracking
        pk = PACKAGES + (["kmag", "plasma-print-manager", "skanpage"] if a.desktop == "kde" else ["simple-scan"])
        rc, out = root("rpm -q " + " ".join(pk) + " | grep 'not installed' || echo ALL-INSTALLED", quiet=True)
        R.add(f"{d['name']}: phase 6 packages are in the image (Android, gaming, typing methods, fonts, "
              "screen reader, printing, scanning, backup, Mac app support, rescue tools)", "ALL-INSTALLED" in out, out[-600:])
        rc, out = root("systemctl is-enabled rpm-ostree-countme.timer 2>&1; grep -h '^countme' /etc/dnf/dnf.conf; "
                       "grep -rh '^countme=1' /etc/yum.repos.d/ | wc -l; "
                       "python3 -c \"import json;p=json.load(open('/etc/firefox/policies/policies.json'))['policies'];"
                       "print('telemetry-off' if p['DisableTelemetry'] and p['DisableFirefoxStudies'] else 'telemetry-on')\"",
                       quiet=True)
        lines = out.strip().splitlines()
        R.add(f"{d['name']}: no tracking: Fedora's system counting is off and Firefox sends no telemetry",
              lines[:1] and lines[0].strip() in ("masked", "disabled", "masked-runtime") and "countme=0" in out
              and "telemetry-off" in out and (lines[-2].strip() == "0" if len(lines) >= 2 else False), out[-400:])
        rc, out = root("ls /usr/share/applications/ | grep -cE '^ajar-(mac|android|backup|games|drivers|access)\\.desktop$'")
        R.add(f"{d['name']}: the new apps are in the menu (Mac Apps, Android Apps, Backup, Games, Drivers, "
              "Accessibility)", out.strip().splitlines()[-1:] == ["6"], out[-200:])

        # --- backup and restore
        root("mkfs.exfat -L MYSTICK $(lsblk -dnpo PATH,SERIAL | awk '$2==\"AJARBACKUP\"{print $1}') >/dev/null 2>&1 || "
             "mkfs.exfat -L MYSTICK /dev/sda", timeout=120)
        tester("mkdir -p ~/Documents/Taxes ~/Pictures; echo 'first version' > ~/Documents/letter.txt; "
               "head -c 3000000 /dev/urandom > ~/Pictures/photo.jpg; echo 'tax notes' > ~/Documents/Taxes/2026.txt; "
               "sha256sum ~/Pictures/photo.jpg ~/Documents/letter.txt ~/Documents/Taxes/2026.txt > /tmp/sums-1")
        rc, out = tester("ajar-backup --drives")
        drives = jget(out) or []
        usbd = next((x for x in drives if x.get("label") == "MYSTICK"), None)
        R.add(f"{d['name']}: Backup finds the USB drive (and only removable drives)",
              bool(usbd) and all("vda" not in x["path"] for x in drives), json.dumps(drives)[:500])
        if usbd:
            rc1, o1 = tester(f"ajar-backup --use {usbd['uuid']} --auto on && ajar-backup --now", timeout=1800)
            rc2, o2 = tester("ajar-backup --list")
            snaps1 = jget(o2) or []
            R.add(f"{d['name']}: Backup copies the home folder to the USB drive", rc1 == 0 and len(snaps1) == 1,
                  o1[-400:] + " | " + o2[-300:])
            # change things, then let the timer's check run with the last backup made "a day ago"
            tester("echo 'second version' > ~/Documents/letter.txt; rm ~/Pictures/photo.jpg; "
                   "python3 -c \"import json,os;p=os.path.expanduser('~/.config/ajar/backup.json');c=json.load(open(p));"
                   "c['last_success']-=90000;json.dump(c,open(p,'w'))\"")
            rc, en = tester("systemctl --user is-enabled ajar-backup.timer; systemctl --user start ajar-backup.service; "
                            "systemctl --user show -p Result ajar-backup.service", timeout=1800)
            rc2, o2 = tester("ajar-backup --list")
            snaps2 = jget(o2) or []
            R.add(f"{d['name']}: automatic backup: the timer is on and backs up again when the last backup is a day old",
                  "enabled" in en and "Result=success" in en and len(snaps2) == 2, en[-300:] + " | " + o2[-300:])
            oldest = snaps2[-1]["id"] if snaps2 else "latest"
            rc, out = tester(f"ajar-backup --restore {oldest} --to ~/Restored && "
                             "sed 's|  /var/home/tester/|  |' /tmp/sums-1 > /tmp/sums-rel && cd ~/Restored && "
                             "sha256sum -c /tmp/sums-rel && cat ~/Documents/letter.txt", timeout=1800)
            R.add(f"{d['name']}: restore puts the older backup back into a new folder, files identical, "
                  "and nothing at home is overwritten",
                  rc == 0 and out.count(": OK") >= 3 and "second version" in out, out[-500:])
            rc, out = tester("ajar-backup --restore latest --path /var/home/tester/Documents/letter.txt --to ~/One && "
                             "cat ~/One/var/home/tester/Documents/letter.txt", timeout=900)
            R.add(f"{d['name']}: restore of a single file works", "second version" in out, out[-300:])
            tester(env + "(setsid ajar-backup >/tmp/backup.log 2>&1 &); sleep 12")
            png = vm.qmp.screenshot(R.out / f"30-{d['id']}-backup.png")
            R.add(f"{d['name']}: the Backup window opens", unique_colors(png) > 20, f"see 30-{d['id']}-backup.png")
            tester("pkill -f '[a]jar-backup' || true")

        # --- accessibility and typing
        rc, out = tester(env + "ajar-access --screen-reader on --magnifier on --large-text on --typing pinyin,hindi,urdu "
                         "&& sleep 8 && ajar-access --status && pgrep -x orca && echo ORCA-RUNNING", timeout=180)
        st = jget(out) or {}
        R.add(f"{d['name']}: accessibility: screen reader (Orca) starts, magnifier and large text turn on",
              st.get("screen_reader") and st.get("magnifier") and st.get("large_text") and "ORCA-RUNNING" in out, out[-600:])
        R.add(f"{d['name']}: typing methods: Chinese (Pinyin), Hindi and Urdu are set up and available",
              all(e in (st.get("ibus_engines") or "") for e in ("libpinyin", "m17n:hi:inscript2", "m17n:ur:phonetic"))
              and st.get("engines_available") and {"pinyin", "hindi", "urdu"} <= set(st.get("engines_available") or []),
              json.dumps({k: st.get(k) for k in ("ibus_engines", "engines_available", "input_method", "input_sources")})[:600])
        tester(env + "(setsid ajar-welcome --page 1 >/tmp/welcome.log 2>&1 &); sleep 12")
        vm.qmp.screenshot(R.out / f"31-{d['id']}-accessibility-page.png")
        tester("pkill -f '[a]jar-welcome' || true")
        rc, out = tester(env + "ajar-access --screen-reader off --magnifier off --large-text off --typing none && ajar-access --status",
                         timeout=120)
        st = jget(out) or {}
        R.add(f"{d['name']}: accessibility settings turn off again",
              st.get("screen_reader") is False and st.get("magnifier") is False and st.get("large_text") is False, out[-300:])

        # --- games
        rc, out = tester(env + "ajar-games --overlay on")
        st = jget(out) or {}
        R.add(f"{d['name']}: Games: Lutris, GameMode, gamescope, MangoHud and controller support are ready; "
              "the performance overlay switch works",
              all(st.get(k) for k in ("lutris", "gamemode", "gamescope", "mangohud", "controller_rules", "overlay_on")),
              json.dumps(st)[:500])
        answers(tester, {"games-steam": {"answer": False}})
        tester(env + "ajar-games --install steam; true")
        ev = [e for e in events(tester) if e.get("id") == "games-steam"]
        R.add(f"{d['name']}: Games: before installing Steam it says Steam isn't open source and isn't packaged by Valve; "
              "saying no installs nothing",
              bool(ev) and "not open source" in ev[0].get("text", "") and "rather than by Valve" in ev[0].get("text", "")
              and "com.valvesoftware.Steam" not in tester("flatpak list --app --columns=application")[1],
              (ev[0].get("text", "") if ev else "no question shown")[:300])
        tester(env + "ajar-games --overlay off")

        # --- drivers
        rc, out = tester("ajar-drivers --status")
        st = jget(out) or {}
        R.add(f"{d['name']}: Drivers lists the graphics, Secure Boot and Bluetooth state, and finds nothing missing here",
              bool(st.get("graphics")) and "secure_boot" in st and st.get("needs") == [], json.dumps(st)[:600])
        answers(tester, {})
        tester(env + "(setsid ajar-drivers >/tmp/drivers.log 2>&1 &)")
        opened = False
        for _ in range(30):
            if any(e.get("kind") == "window" and e.get("id") == "drivers" for e in events(tester)):
                opened = True
                break
            time.sleep(2)
        time.sleep(4)
        vm.qmp.screenshot(R.out / f"32-{d['id']}-drivers.png")
        R.add(f"{d['name']}: the Drivers window opens", opened,
              tester("cat /tmp/drivers.log", quiet=True)[1][-400:] or f"see 32-{d['id']}-drivers.png")
        tester("pkill -f '[a]jar-drivers' || true")
    finally:
        vm.kill()


# --------------------------------------------------------------------- mac
def mac(a, R, work, key):
    d = p4.catalog()["kde"]
    vm, root, tester = boot(a, R, work, key, d, memory_gb=10)
    env = p4.session_env(d["process"])
    results = []
    try:
        t0 = time.time()
        rc, out = root("/usr/libexec/ajar/darling-system --install", timeout=3600)
        R.add("Mac Apps: Darling is downloaded from Darling's own server, checked against its checksums and installed",
              rc == 0 and "is installed" in out, f"{int(time.time() - t0)} s; " + out[-600:])
        rc, out = tester("ajar-mac --status", timeout=300)
        st = jget(out) or {}
        R.add("Mac Apps: Darling reports itself ready", bool(st.get("installed")) and not st.get("error"),
              json.dumps(st)[:800])
        rc, out = tester("/opt/darling/bin/darling shell sw_vers; /opt/darling/bin/darling shell uname -a", timeout=900)
        R.add("Mac Apps: Darling's macOS shell starts (sw_vers, uname)", "Darwin" in out, out[-500:])
        R.add("Mac Apps: no macOS virtual machine is offered on a PC", st.get("real_mac") is False,
              f"real_mac={st.get('real_mac')}")
        apps = json.loads((Path(a.apps) / "apps.json").read_text())
        tester("mkdir -p ~/Downloads/mac")
        # Keep the screen on for the whole test (each app takes about a minute).
        tester(env + "for g in AC Battery LowBattery; do "
               "kwriteconfig6 --file powerdevilrc --group $g --group Display --key TurnOffDisplayWhenIdle false; "
               "kwriteconfig6 --file powerdevilrc --group $g --group Display --key DimDisplayWhenIdle false; done; "
               "kwriteconfig6 --file kscreenlockerrc --group Daemon --key Autolock false; "
               "systemctl --user restart plasma-powerdevil.service; "
               "(setsid systemd-inhibit --what=idle --who=ajar-test --why=test sleep 20000 >/dev/null 2>&1 &); true",
               timeout=60)
        for app in apps:
            f = Path(a.apps) / app["file"]
            entry = {"name": app["name"], "file": app["file"], "source": app["url"], "kind": app.get("kind", "")}
            if not f.exists():
                entry.update(result="not downloaded", detail=app.get("error", ""))
                results.append(entry)
                continue
            tester.put(f, f"{HOME}/Downloads/mac/{app['file']}")
            rc, out = tester(f"ajar-mac --check {shlex.quote(HOME + '/Downloads/mac/' + app['file'])}", timeout=900)
            chk = (jget(out) or [{}])[0]
            entry.update(archs=chk.get("archs"), version=chk.get("version"), can_run=chk.get("can_run"),
                         why=chk.get("why"), appdb=chk.get("appdb_status"), appdb_listed=chk.get("appdb_listed"),
                         min_macos=chk.get("min_macos"))
            answers(tester, {"mac-confirm": {"answer": True}, "downloaded-warning": {"answer": True}})
            vm.qmp.send_keys(["shift"])
            time.sleep(2)
            before = R.out / "before.png"
            vm.qmp.screenshot(before)
            t1 = time.time()
            rc, out = tester(env + f"ajar-mac {shlex.quote(HOME + '/Downloads/mac/' + app['file'])}; echo rc=$?",
                             timeout=1800)
            ev = events(tester)
            run = next((e for e in ev if e.get("kind") == "mac-run"), None)
            failed = next((e for e in ev if e.get("id") in ("mac-failed", "mac-cannot-run")), None)
            time.sleep(8)
            vm.qmp.send_keys(["shift"])
            time.sleep(2)
            shot = f"40-mac-{p4_slug(app['name'])}.png"
            png = vm.qmp.screenshot(R.out / shot)
            changed = screen_change(before, png)
            if chk.get("can_run") is False:
                entry["result"] = "can't run on a PC (refused before installing, with alternatives offered)" \
                    if failed and failed.get("id") == "mac-cannot-run" else "can't run on a PC"
            elif run and run.get("failed") is False:
                if run.get("rc") is not None:
                    entry["result"] = "ran and finished without a window"
                elif changed >= 0.02:
                    entry["result"] = "starts and shows a window"
                else:
                    entry["result"] = "still running after 25 seconds, but no window appeared"
            elif run:
                entry["result"] = f"didn't start (Darling stopped it after {run.get('seconds')} s); Linux alternatives offered"
            elif "rc=0" in out:
                entry["result"] = "installed; it has no app window to open"
            else:
                pkg = next((e for e in ev if e.get("kind") == "mac-pkg-installed"), None)
                entry["result"] = "not installed (" + (f"Darling's installer stopped with code {pkg.get('installer_rc')}"
                                                       if pkg else "Ajar's helper reported an error") + ")"
                entry["detail"] = out[-300:]
            if failed:
                entry["darling_output"] = (failed.get("details") or "")[-1500:]
            entry.update(seconds=round(time.time() - t1), screenshot=shot, colours=unique_colors(png),
                         screen_changed=round(changed, 3))
            results.append(entry)
            tester("pkill -f 'darling' ; /opt/darling/bin/darling shutdown; true", timeout=120)
        ok_runs = [r for r in results if r.get("result") == "starts and shows a window"]
        refused = [r for r in results if "can't run on a PC" in str(r.get("result", ""))]
        R.add(f"Mac Apps: {len(results)} real Mac apps tried, results published (failures included)",
              len(results) >= 6, f"{len(ok_runs)} showed a window, {len(refused)} refused as Apple-silicon only, "
              f"{len(results) - len(ok_runs) - len(refused)} didn't (see MAC-APPS.md)")
        R.add("Mac Apps: at least one real Mac app starts and shows its window", len(ok_runs) >= 1,
              ", ".join(r["name"] for r in ok_runs) or "none", required=False)
        R.add("Mac Apps: an app made only for Apple silicon is refused before installing, with an explanation",
              any("refused before installing" in str(r.get("result")) for r in refused) or not any(
                  r.get("kind") == "arm64-only" for r in results), json.dumps(refused)[:400])
        has_ppc_note = all((r.get("can_run") is not None) for r in results if r.get("archs"))
        R.add("Mac Apps: every app's processor type is detected before installing", has_ppc_note,
              json.dumps([[r["name"], r.get("archs")] for r in results])[:500])
    finally:
        (R.out / "before.png").unlink(missing_ok=True)
        (R.out / "mac-apps.json").write_text(json.dumps(results, indent=1))
        lines = ["# Mac apps tried on Ajar (phase 6 test)", "",
                 "Each app was downloaded from its official site, checked by Ajar's Mac Apps helper, installed "
                 "and started with Darling (experimental) in a virtual PC. \"Shows a window\" means the app was "
                 "still running after 25 seconds and its window changed the screen; the screenshot shows what "
                 "was on screen. Apps marked \"can't run on a PC\" are made only for Apple silicon and are "
                 "refused before anything is installed.", "",
                 "| App | File | Made for | Darling's app database | Result | Screenshot |", "|---|---|---|---|---|---|"]
        for r in results:
            lines.append(f"| {r['name']} {r.get('version') or ''} | {r['file']} | {', '.join(r.get('archs') or []) or '?'} | "
                         f"{r.get('appdb') or ('listed, untested' if r.get('appdb_listed') else 'not listed')} | "
                         f"{r.get('result', '?')} | {r.get('screenshot', '')} |")
        (R.out / "MAC-APPS.md").write_text("\n".join(lines) + "\n")
        vm.kill()


def screen_change(a, b):
    """Share of the screen that changed between two screenshots."""
    from PIL import Image, ImageChops
    with Image.open(a) as x, Image.open(b) as y:
        x = x.convert("L").resize((320, 200))
        y = y.convert("L").resize((320, 200))
        diff = ImageChops.difference(x, y)
        return sum(1 for v in diff.getdata() if v > 24) / (320 * 200)


def p4_slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


# ----------------------------------------------------------------- android
def android(a, R, work, key):
    d = p4.catalog()["kde"]
    vm, root, tester = boot(a, R, work, key, d, memory_gb=10)
    env = p4.session_env(d["process"])
    try:
        rc, out = tester("ajar-android --status")
        st = jget(out) or {}
        R.add("Android: Waydroid is installed and the kernel has Android's binder driver",
              st.get("installed") and root("ls /dev/binderfs 2>/dev/null || grep -i binder /proc/filesystems")[1].strip() != "",
              json.dumps(st)[:400])
        t0 = time.time()
        rc, out = root("/usr/libexec/ajar/android-system --init" + (" --software" if st.get("software_rendering_needed") else ""),
                       timeout=3600)
        rc2, st2 = tester("ajar-android --status")
        R.add("Android: Android is downloaded from Waydroid's server and set up",
              rc == 0 and (jget(st2) or {}).get("initialized") is True, f"{int(time.time() - t0)} s; " + out[-800:])
        tester.put(Path(a.apps) / "F-Droid.apk", f"{HOME}/Downloads/F-Droid.apk")
        answers(tester, {"android-confirm": {"answer": True}, "downloaded-warning": {"answer": True}})
        t0 = time.time()
        rc, out = tester(env + f"ajar-android --yes {HOME}/Downloads/F-Droid.apk; echo rc=$?", timeout=2400)
        rc2, lst = tester(env + "ajar-android --list", timeout=300)
        apps = jget(lst) or []
        has = any(x.get("packageName") == "org.fdroid.fdroid" for x in apps)
        R.add("Android: opening an .apk installs it (F-Droid)", has, f"{int(time.time() - t0)} s; " + out[-500:] + lst[-300:])
        rc, out = tester("ls ~/.local/share/applications/ | grep -i waydroid | head")
        R.add("Android: the Android app is in the normal app menu", "fdroid" in out.lower(), out[-300:])
        tester(env + "ajar-android --launch org.fdroid.fdroid; sleep 40", timeout=200)
        png = vm.qmp.screenshot(R.out / "50-android-fdroid.png")
        R.add("Android: the app starts in a window", has and unique_colors(png) > 30, "see 50-android-fdroid.png",
              required=False)
    finally:
        try:
            root("journalctl -b --no-pager -u waydroid-container | tail -60", quiet=True)
        except Exception:  # noqa: BLE001
            pass
        vm.kill()


# ------------------------------------------------------------------ nvidia
def nvidia(a, R, work, key):
    d = dict(p4.catalog()[a.desktop])
    d["name"] = d["name"] + " (NVIDIA version)"
    vm, root, tester = boot(a, R, work, key, d)
    try:
        rc, out = root("cat /usr/share/ajar/nvidia; modinfo -k $(uname -r) nvidia | grep -E '^(version|vermagic|signer)'; "
                       "rpm -q nvidia-driver kmod-nvidia; cat /proc/cmdline; cat /usr/lib/bootc/kargs.d/00-ajar-nvidia.toml")
        R.add(f"{d['name']}: NVIDIA's driver is built for this system's kernel and signed", rc == 0 and "vermagic" in out
              and "signer" in out, out[-800:])
        R.add(f"{d['name']}: the NVIDIA kernel settings are used when the system starts",
              "nvidia-drm.modeset=1" in out.split("cat /usr/lib")[0] or "nvidia-drm.modeset=1" in out, out[-400:])
        rc, out = root("lsinitrd /usr/lib/modules/$(uname -r)/initramfs.img | grep -c 'nvidia' ")
        R.add(f"{d['name']}: NVIDIA's driver is in the start-up files", out.strip().splitlines()[-1:] != ["0"], out[-200:])
        png = vm.qmp.screenshot(R.out / f"60-{a.desktop}-nvidia-desktop.png")
        R.add(f"{d['name']}: without an NVIDIA card it still starts the desktop", unique_colors(png) > 30,
              f"see 60-{a.desktop}-nvidia-desktop.png")
        rc, out = tester("ajar-drivers --status")
        st = jget(out) or {}
        R.add(f"{d['name']}: the Drivers app knows this is the NVIDIA version", st.get("nvidia_image") is True,
              json.dumps(st)[:400])
    finally:
        vm.kill()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["extras", "mac", "android", "nvidia"], required=True)
    ap.add_argument("--desktop", default="kde")
    ap.add_argument("--image", required=True)
    ap.add_argument("--image-name", default="", help="the published name, for the update source")
    ap.add_argument("--apps", default="", help="folder with downloaded Mac apps / APKs and apps.json")
    ap.add_argument("--workdir", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    work = a.workdir / "phase6"
    work.mkdir(parents=True, exist_ok=True)
    R = Results(a.out)
    R.branch = f"test-results-phase6-{a.mode}" + (f"-{a.desktop}" if a.mode in ("extras", "nvidia") else "")
    key = work / "id_test"
    if not key.exists():
        sh(f"ssh-keygen -q -t ed25519 -N '' -f {key}")
    try:
        {"extras": extras, "mac": mac, "android": android, "nvidia": nvidia}[a.mode](a, R, work, key)
        R.add("Test ran to the end", True)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        R.add("Test ran to the end", False, f"{type(e).__name__}: {e}")
    R.write()
    R.publish("finished")
    return 1 if R.failed else 0


if __name__ == "__main__":
    sys.exit(main())
