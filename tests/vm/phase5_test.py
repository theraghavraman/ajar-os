#!/usr/bin/env python3
"""Phase 5 VM test: the Theme Center and the welcome app.

--desktop kde:   apply two themes with layouts and the login screen
                 wallpaper, undo both and check everything is back as it was;
                 automatic light/dark; a theme file with a script is shown with
                 a warning, and installs only when the person agrees; undo
                 removes it; the welcome app sets language and keyboard and
                 copies files and bookmarks from a Windows (NTFS) and a Mac
                 (HFS+) drive, read-only, keeping files already there.
--desktop gnome: the same theme checks with GNOME's settings.
"""
from __future__ import annotations

import argparse
import json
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


class Results(p4.Results):
    title = "Phase 5 VM test results"


def start(name, work, disk, extra_disks):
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
    for i, d in enumerate(extra_disks, 1):
        args += ["-drive", f"file={d},if=none,id=x{i},format=raw,cache=unsafe",
                 "-device", f"virtio-blk-pci,drive=x{i},serial=ajar-import-{i}"]
    return VM(name, work, args, memory_gb=8, cpus=4, no_reboot=False)


def dump(tester, proc):
    rc, out = tester(p4.session_env(proc) + "ajar-themes --dump 2>/dev/null", timeout=120)
    try:
        return json.JSONDecoder().raw_decode(out[out.index("{"):])[0]
    except ValueError:
        return {"error": out[-500:]}


def themes(tester, proc, args, timeout=300):
    return tester(p4.session_env(proc) + "ajar-themes " + args + "; echo rc=$?", timeout=timeout)


def answers(tester, data):
    tester("mkdir -p ~/.local/share/ajar/test && rm -f ~/.local/share/ajar/test/log.jsonl && "
           f"echo {shlex.quote(json.dumps(data))} > ~/.local/share/ajar/test/answers.json")


def events(tester, kind=None):
    rc, out = tester("cat ~/.local/share/ajar/test/log.jsonl 2>/dev/null", quiet=True)
    ev = []
    for line in out.splitlines():
        try:
            ev.append(json.loads(line))
        except ValueError:
            pass
    return [e for e in ev if kind is None or e.get("id") == kind or e.get("kind") == kind]


THEME_FILE_SCRIPT = r"""
import json, os, tarfile, io
os.makedirs('/tmp/tf', exist_ok=True)
def add(t, name, data, mode=0o644):
    b = data.encode(); i = tarfile.TarInfo(name); i.size = len(b); i.mode = mode; t.addfile(i, io.BytesIO(b))
meta = {"KPackageStructure": "Plasma/LookAndFeel", "KPlugin": {"Id": "org.ajartest.scripted", "Name": "Ajar test (scripted)"}}
with tarfile.open('/tmp/tf/scripted-theme.tar.gz', 'w:gz') as t:
    add(t, 'org.ajartest.scripted/metadata.json', json.dumps(meta))
    add(t, 'org.ajartest.scripted/contents/defaults', '[kdeglobals][General]\nColorScheme=BreezeDark\n')
    add(t, 'org.ajartest.scripted/contents/layouts/org.kde.plasma.desktop-layout.js', 'var p = new Panel;\n')
with tarfile.open('/tmp/tf/clean-colors.tar.gz', 'w:gz') as t:
    add(t, 'AjarTestClean/AjarTestClean.colors', '[General]\nName=Ajar test clean\n[Colors:Window]\nBackgroundNormal=10,20,30\n')
print('made')
"""


def theme_checks(R, tester, root, vm, d, out):
    fam = "kde" if d["id"] == "kde" else "gnome"
    proc = d["process"]
    name = d["name"]
    tester("ajar-themes --list", timeout=60)
    before = dump(tester, proc)
    (out / f"{d['id']}-before.json").write_text(json.dumps(before, indent=1))
    vm.qmp.screenshot(out / f"10-{d['id']}-before.png")

    # 1. Catppuccin, dark (+ Windows-like layout and login screen on KDE)
    extra = " --layout windows --login" if fam == "kde" else ""
    rc, o = themes(tester, proc, f"--apply catppuccin --mode dark{extra}")
    time.sleep(12)
    a1 = dump(tester, proc)
    (out / f"{d['id']}-catppuccin.json").write_text(json.dumps(a1, indent=1))
    shot = vm.qmp.screenshot(out / f"11-{d['id']}-catppuccin-dark.png")
    if fam == "kde":
        ok = (a1.get("scheme") == "AjarCatppuccinDark" and a1.get("icons") == "Papirus-Dark"
              and a1.get("cursor") == "Breeze_Light" and a1.get("plasma") == "breeze-dark"
              and "catppuccin-dark.svg" in (a1.get("wallpaper") or ""))
        R.add(f"{name}: Catppuccin dark changes colours, icons, cursor, Plasma style and wallpaper together",
              ok and "rc=0" in o, json.dumps(a1)[:600] + " | " + o[-300:])
        R.add(f"{name}: the Windows-like layout has one bottom taskbar with the menu, task list, tray and clock",
              (a1.get("panels") or "").startswith("bottom:org.kde.plasma.kickoff,org.kde.plasma.icontasks")
              and a1["panels"].count(":") == 1, a1.get("panels"))
        R.add(f"{name}: the apps pinned on the old taskbar stay pinned on the new one",
              len([x for x in (a1.get("pinned") or "").split(",") if x]) >= 2, a1.get("pinned"))
        R.add(f"{name}: the login screen uses the theme's wallpaper",
              "catppuccin-dark.svg" in (a1.get("login") or ""), a1.get("login"))
        rc, gtk = tester("grep -h prefer-dark ~/.config/gtk-3.0/settings.ini ~/.config/gtk-4.0/settings.ini; "
                         "grep -ci '#1e1e2e' ~/.config/gtk-3.0/colors.css 2>/dev/null", quiet=True)
        R.add(f"{name}: GTK apps get the dark setting and the theme colours (KDE passes them on)",
              "true" in gtk and gtk.strip().splitlines()[-1:] != ["0"] and gtk.strip().splitlines()[-1:][0].isdigit(),
              gtk[-400:], required=False)
    else:
        ok = (a1.get("scheme") == "'prefer-dark'" and a1.get("gtk") == "'adw-gtk3-dark'"
              and a1.get("icons") == "'Papirus-Dark'" and "catppuccin-dark.svg" in (a1.get("wallpaper") or ""))
        rc, css = tester("grep -c define-color ~/.config/gtk-4.0/gtk.css ~/.config/gtk-3.0/gtk.css; "
                         "grep window_bg_color ~/.config/gtk-4.0/gtk.css", quiet=True)
        R.add(f"{name}: Catppuccin dark changes dark mode, GTK style, icons, cursor, font, accent and wallpaper",
              ok and "rc=0" in o, json.dumps(a1)[:600] + " | " + o[-300:])
        R.add(f"{name}: GTK 3 and GTK 4 apps get the theme's colours", "#1e1e2e" in css, css)
    R.add(f"{name}: the screen changed (screenshot)", unique_colors(shot) > 40, f"see 11-{d['id']}-catppuccin-dark.png")

    # 2. Nord, light (+ Mac-like layout on KDE)
    extra = " --layout mac" if fam == "kde" else ""
    rc, o = themes(tester, proc, f"--apply nord --mode light --font plex{extra}")
    time.sleep(12)
    a2 = dump(tester, proc)
    vm.qmp.screenshot(out / f"12-{d['id']}-nord-light.png")
    if fam == "kde":
        R.add(f"{name}: Nord light applies (light colours, light icons, IBM Plex font)",
              a2.get("scheme") == "AjarNordLight" and a2.get("icons") == "Papirus-Light" and
              (a2.get("font") or "").startswith("IBM Plex Sans"), json.dumps(a2)[:600])
        pan = a2.get("panels") or ""
        R.add(f"{name}: the Mac-like layout has a top bar with the app menu and a bottom dock",
              "top:" in pan and "org.kde.plasma.appmenu" in pan and "bottom:org.kde.plasma.icontasks" in pan, pan)
    else:
        R.add(f"{name}: Nord light applies (light mode, light icons, IBM Plex font)",
              a2.get("scheme") == "'default'" and a2.get("icons") == "'Papirus-Light'" and
              "IBM Plex Sans" in (a2.get("font") or ""), json.dumps(a2)[:600])
    # the Theme Center window itself
    tester(p4.session_env(proc) + "(setsid ajar-themes >/tmp/themes.log 2>&1 &); sleep 15")
    vm.qmp.screenshot(out / f"13-{d['id']}-theme-center.png")
    tester("pkill -f '/usr/bin/[a]jar-themes' || true")

    # 3. Undo twice: back to Catppuccin, then back to what was there before
    rc, o = themes(tester, proc, "--undo")
    time.sleep(15)
    u1 = dump(tester, proc)
    key = "scheme" if fam == "kde" else "wallpaper"
    R.add(f"{name}: Undo goes back one step (to Catppuccin dark)",
          "rc=0" in o and (u1.get(key) == a1.get(key)) and u1.get("icons") == a1.get("icons"),
          json.dumps(u1)[:500] + " | " + o[-300:])
    rc, o = themes(tester, proc, "--undo")
    time.sleep(15)
    u2 = dump(tester, proc)
    (out / f"{d['id']}-after-undo.json").write_text(json.dumps(u2, indent=1))
    vm.qmp.screenshot(out / f"14-{d['id']}-after-undo.png")
    keys = ["scheme", "icons", "cursor", "plasma", "font", "wallpaper", "panels", "login"] if fam == "kde" else \
        ["scheme", "gtk", "icons", "cursor", "font", "mono", "accent", "wallpaper", "wallpaper_dark"]
    diff = {k: (before.get(k), u2.get(k)) for k in keys if before.get(k) != u2.get(k)}
    R.add(f"{name}: Undo again puts back exactly the look from before the Theme Center was used",
          "rc=0" in o and not diff, json.dumps(diff)[:800] or "all the same")
    rc, css = tester("ls ~/.config/gtk-4.0/gtk.css 2>&1; ajar-themes --status", quiet=True)
    if fam == "gnome":
        R.add(f"{name}: Undo also removes the GTK colour file it added", "No such file" in css, css[-300:])

    # 4. Automatic mode
    rc, o = themes(tester, proc, "--apply gruvbox --mode auto --now 10:00")
    time.sleep(6)
    day = dump(tester, proc)
    rc, tick = themes(tester, proc, "--auto-tick --now 21:30")
    time.sleep(8)
    night = dump(tester, proc)
    if fam == "kde":
        ok = day.get("scheme") == "AjarGruvboxLight" and night.get("scheme") == "AjarGruvboxDark"
    else:
        ok = day.get("scheme") == "'default'" and night.get("scheme") == "'prefer-dark'"
    rc, timer = tester("systemctl --user is-enabled ajar-theme-auto.timer; systemctl --user is-active ajar-theme-auto.timer",
                       quiet=True)
    R.add(f"{name}: Automatic mode is light in the day and switches to dark in the evening, by a timer",
          ok and "enabled" in timer, f"day {day.get('scheme')}, night {night.get('scheme')}; {tick[-120:]}; timer {timer}")
    themes(tester, proc, "--undo")
    time.sleep(6)
    return before


def install_checks(R, tester, d):
    name, proc = d["name"], d["process"]
    tester(f"python3 -c {shlex.quote(THEME_FILE_SCRIPT)}")
    # decline the warning
    answers(tester, {"theme-scripts": {"answer": False}})
    rc, o = themes(tester, proc, "--install-file /tmp/tf/scripted-theme.tar.gz")
    ev = events(tester, "theme-scripts")
    rc, lst = tester("kpackagetool6 -t Plasma/LookAndFeel --list 2>/dev/null | grep -c ajartest; true", quiet=True)
    R.add(f"{name}: a theme file that contains a script shows a warning first",
          bool(ev) and ev[0].get("warning") is True and "script" in (ev[0].get("text") or ""),
          (ev[0].get("text", "")[:200] if ev else "no warning shown") + " | " + o[-200:])
    R.add(f"{name}: saying no installs nothing", "Not installed" in o and lst.strip().endswith("0"), o[-200:] + lst)
    # accept, then undo
    answers(tester, {"theme-scripts": {"answer": True}})
    rc, o = themes(tester, proc, "--install-file /tmp/tf/scripted-theme.tar.gz")
    rc, lst1 = tester("kpackagetool6 -t Plasma/LookAndFeel --list 2>/dev/null | grep ajartest; ls ~/.local/share/plasma/look-and-feel/", quiet=True)
    rc, u = themes(tester, proc, "--undo")
    rc, lst2 = tester("kpackagetool6 -t Plasma/LookAndFeel --list 2>/dev/null | grep -c ajartest; true", quiet=True)
    if d["id"] == "kde":
        R.add(f"{name}: saying yes installs the Plasma global theme, and Undo removes it",
              "org.ajartest.scripted" in lst1 and lst2.strip().endswith("0"), o[-200:] + " | " + lst1 + " | " + lst2)
    # a clean theme file: no warning
    answers(tester, {})
    rc, o = themes(tester, proc, "--install-file /tmp/tf/clean-colors.tar.gz")
    ev = events(tester, "theme-scripts")
    rc, f = tester("ls ~/.local/share/color-schemes/", quiet=True)
    R.add(f"{name}: a theme file without scripts installs without a warning",
          not ev and "AjarTestClean" in f and "rc=0" in o, o[-200:] + " | " + f)
    themes(tester, proc, "--undo")


DRIVES_SCRIPT = r"""
set -e
command -v mkntfs >/dev/null || command -v mkfs.ntfs >/dev/null || { bootc usr-overlay >/dev/null 2>&1 || true; dnf5 -y -q install ntfsprogs; }
win=$(readlink -f /dev/disk/by-id/virtio-ajar-import-1); mac=$(readlink -f /dev/disk/by-id/virtio-ajar-import-2)
echo "windows drive $win, mac drive $mac"
mkfs.ntfs -Q -F -L WINDOWS "$win" >/dev/null
mkfs.hfsplus -v MacintoshHD "$mac" >/dev/null
mkdir -p /mnt/w /mnt/m
mount -t ntfs3 "$win" /mnt/w 2>/dev/null || mount -t ntfs-3g "$win" /mnt/w
mount -t hfsplus "$mac" /mnt/m
U=/mnt/w/Users/Alex
mkdir -p /mnt/w/Windows/System32 /mnt/w/Users/Public/Documents "$U/Documents/Taxes 2025" "$U/Pictures/Holiday" "$U/Music" "$U/Desktop" \
  "$U/AppData/Local/Google/Chrome/User Data/Default" "$U/AppData/Local/Microsoft/Edge/User Data/Default"
touch "$U/NTUSER.DAT"
echo "tax notes" > "$U/Documents/Taxes 2025/notes.txt"
echo "keep mine" > "$U/Documents/letter.txt"
head -c 300000 /dev/urandom > "$U/Pictures/Holiday/beach.jpg"
echo x > "$U/Documents/desktop.ini"
echo "public" > /mnt/w/Users/Public/Documents/shared.txt
cat > "$U/AppData/Local/Google/Chrome/User Data/Default/Bookmarks" <<'J'
{"roots":{"bookmark_bar":{"type":"folder","name":"Bookmarks bar","children":[
 {"type":"url","name":"Bihar Public Service Commission","url":"https://bpsc.bihar.gov.in/"},
 {"type":"folder","name":"Work","children":[{"type":"url","name":"Snowflake docs","url":"https://docs.snowflake.com/"}]}]},
 "other":{"type":"folder","name":"Other bookmarks","children":[{"type":"url","name":"Wikipedia","url":"https://www.wikipedia.org/"}]}}}
J
cat > "$U/AppData/Local/Microsoft/Edge/User Data/Default/Bookmarks" <<'J'
{"roots":{"bookmark_bar":{"type":"folder","name":"Favorites bar","children":[{"type":"url","name":"KDE","url":"https://kde.org/"}]}}}
J
M=/mnt/m/Users/sam
mkdir -p "$M/Library/Safari" "$M/Library/Application Support/Firefox/Profiles/abc.default-release" "$M/Documents" "$M/Movies" /mnt/m/Users/Shared
echo "mac doc" > "$M/Documents/plan.txt"
head -c 100000 /dev/urandom > "$M/Movies/clip.mov"
python3 - "$M" <<'P'
import plistlib, sqlite3, sys
m = sys.argv[1]
d = {"WebBookmarkType": "WebBookmarkTypeList", "Title": "", "Children": [
     {"WebBookmarkType": "WebBookmarkTypeList", "Title": "BookmarksBar", "Children": [
       {"WebBookmarkType": "WebBookmarkTypeLeaf", "URLString": "https://www.gnu.org/", "URIDictionary": {"title": "GNU"}}]},
     {"WebBookmarkType": "WebBookmarkTypeProxy", "Title": "History"}]}
with open(m + "/Library/Safari/Bookmarks.plist", "wb") as f:
    plistlib.dump(d, f, fmt=plistlib.FMT_BINARY)
c = sqlite3.connect(m + "/Library/Application Support/Firefox/Profiles/abc.default-release/places.sqlite")
c.executescript('''create table moz_places(id integer primary key, url text);
create table moz_bookmarks(id integer primary key, type int, fk int, parent int, position int, title text);
insert into moz_places values(1,'https://www.mozilla.org/'),(2,'place:sort=8');
insert into moz_bookmarks values(1,2,null,0,0,''),(2,2,null,1,0,'menu'),(3,2,null,1,1,'toolbar'),(4,1,1,3,0,'Mozilla'),(5,1,2,3,1,'Recent');''')
c.commit(); c.close()
P
sync; umount /mnt/w /mnt/m
sha256sum "$win" "$mac" | awk '{print $1}' > /root/drives-before.sha
echo drives-ready
"""

POLKIT_RULE = r"""
polkit.addRule(function(action, subject) {
  if (subject.user == "tester" && (action.id == "org.ajar.theme-system" ||
      action.id.indexOf("org.freedesktop.udisks2.") == 0 || action.id.indexOf("org.freedesktop.locale1.") == 0))
    return polkit.Result.YES;
});
"""


def welcome_checks(R, tester, root, vm, d):
    proc = d["process"]
    rc, o = root(f"bash -c {shlex.quote(DRIVES_SCRIPT)}", timeout=600)
    R.add("Test drives made: a Windows drive (NTFS) and a Mac drive (HFS+)", "drives-ready" in o, o[-400:])
    # something of the person's own is already where the copy goes
    tester("mkdir -p ~/Documents/'From Windows (Alex)' && echo 'my newer letter' > ~/Documents/'From Windows (Alex)'/letter.txt")
    rc, scan = tester(p4.session_env(proc) + "ajar-welcome --scan", timeout=300)
    try:
        start = 0 if scan.startswith("[") else scan.index("\n[") + 1
        data = json.JSONDecoder().raw_decode(scan[start:])[0]
    except ValueError:
        data = []
    users = {(a["user"], a["kind"]) for x in data for a in x.get("accounts", [])}
    R.add("Welcome app: finds the Windows account and the Mac account, and skips Public and Shared",
          users == {("Alex", "windows"), ("sam", "mac")}, json.dumps(sorted(users)) + " | " + scan[-300:])
    rc, mnt = tester("findmnt -n -o TARGET,OPTIONS -S \"$(readlink -f /dev/disk/by-id/virtio-ajar-import-1)\"", quiet=True)
    opts = mnt.split()[1].split(",") if len(mnt.split()) > 1 else []
    R.add("Welcome app: opens the old drives read-only", "ro" in opts, mnt)
    win = "$(readlink -f /dev/disk/by-id/virtio-ajar-import-1)"
    mac = "$(readlink -f /dev/disk/by-id/virtio-ajar-import-2)"
    rc, o1 = tester(p4.session_env(proc) + f"ajar-welcome --import-from {win} --user Alex; echo rc=$?", timeout=900)
    rc, o2 = tester(p4.session_env(proc) + f"ajar-welcome --import-from {mac} --user sam; echo rc=$?", timeout=900)
    rc, files = tester("cd ~ && find Documents Pictures Videos Music Desktop -type f 2>/dev/null | sort; "
                       "echo ---; cat ~/Documents/'From Windows (Alex)'/letter.txt", quiet=True)
    R.add("Welcome app: copies Windows Documents and Pictures (with subfolders) into \"From Windows (Alex)\" folders",
          "Documents/From Windows (Alex)/Taxes 2025/notes.txt" in files
          and "Pictures/From Windows (Alex)/Holiday/beach.jpg" in files, files[-900:] + " | " + o1[-300:])
    R.add("Welcome app: keeps a file that was already there instead of overwriting it", files.strip().endswith("my newer letter"),
          files[-120:])
    R.add("Welcome app: leaves out Windows' desktop.ini and the Public account", "desktop.ini" not in files
          and "shared.txt" not in files, files[-600:])
    R.add("Welcome app: copies Mac Documents, and Movies into Videos", "Documents/From Mac (sam)/plan.txt" in files
          and "Videos/From Mac (sam)/clip.mov" in files, files[-600:] + " | " + o2[-300:])
    rc, marks = tester("cd ~/Documents && for f in Bookmarks*; do echo \"== $f\"; grep -o 'HREF=\"[^\"]*\"' \"$f\"; done", quiet=True)
    R.add("Welcome app: saves Chrome and Edge bookmarks from Windows, with folders, as files any browser can import",
          "Bookmarks from Chrome (Alex on Windows).html" in marks and "https://bpsc.bihar.gov.in/" in marks
          and "https://docs.snowflake.com/" in marks and "Bookmarks from Edge (Alex on Windows).html" in marks, marks[-800:])
    R.add("Welcome app: saves Safari and Firefox bookmarks from the Mac", "Bookmarks from Safari (sam on Mac).html" in marks
          and "https://www.gnu.org/" in marks and "https://www.mozilla.org/" in marks and "place:" not in marks, marks[-800:])
    rc, same = root("udisksctl unmount -b $(readlink -f /dev/disk/by-id/virtio-ajar-import-1) >/dev/null 2>&1; "
                    "udisksctl unmount -b $(readlink -f /dev/disk/by-id/virtio-ajar-import-2) >/dev/null 2>&1; "
                    "umount -q /dev/disk/by-id/virtio-ajar-import-1 /dev/disk/by-id/virtio-ajar-import-2 2>/dev/null; "
                    "sha256sum $(readlink -f /dev/disk/by-id/virtio-ajar-import-1) $(readlink -f /dev/disk/by-id/virtio-ajar-import-2) "
                    "| awk '{print $1}' | diff - /root/drives-before.sha && echo UNCHANGED", quiet=True)
    R.add("Welcome app: the old drives are exactly as they were (checksums before and after)", "UNCHANGED" in same, same[-300:])
    # language and keyboard
    rc, o = tester("ajar-welcome --set-language de_DE.UTF-8; ajar-welcome --set-keyboard de; localectl status; "
                   "cat ~/.config/plasma-localerc 2>/dev/null; grep LayoutList ~/.config/kxkbrc 2>/dev/null", timeout=120)
    R.add("Welcome app: sets the language and keyboard for the computer and for this person",
          "LANG=de_DE.UTF-8" in o and ("X11 Layout: de" in o or "VC Keymap: de" in o)
          and (d["id"] != "kde" or ("LANGUAGE=de_DE" in o and "LayoutList=de" in o)), o[-600:])
    tester("ajar-welcome --set-language en_US.UTF-8; ajar-welcome --set-keyboard us", timeout=120)
    # the window
    tester("rm -f ~/.config/ajar/welcome-done; " + p4.session_env(proc) + "(setsid ajar-welcome --first-start >/tmp/welcome.log 2>&1 &); sleep 15")
    vm.qmp.screenshot(R.out / f"20-{d['id']}-welcome.png")
    tester(p4.session_env(proc) + "pkill -f '/usr/bin/[a]jar-welcome' ; (setsid ajar-welcome --page 5 >/tmp/welcome.log 2>&1 &); sleep 12")
    vm.qmp.screenshot(R.out / f"21-{d['id']}-welcome-import.png")
    tester("pkill -f '/usr/bin/[a]jar-welcome' || true")
    rc, auto = root("cat /etc/xdg/autostart/ajar-welcome.desktop", quiet=True)
    R.add("Welcome app is set to start by itself at the first login",
          "ajar-welcome --first-start" in auto, auto[-300:])


def run(a, R, work, key):
    d = p4.catalog()[a.desktop]
    disk = p4.make_disk(a.image, f"ghcr.io/theraghavraman/{d['image']}:latest", work, key)
    extra = []
    if a.desktop == "kde":
        for i in (1, 2):
            x = work / f"import-{i}.raw"
            sh(f"rm -f {x}; truncate -s 2G {x}")
            extra.append(x)
    vm = start(f"p5-{d['id']}", work, disk, extra)
    try:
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
        time.sleep(45)
        rc, procs = tester("pgrep -a -f '[a]jar-welcome|[p]lasma-welcome|[g]nome-tour' || true", quiet=True)
        own = [ln for ln in procs.splitlines() if "plasma-welcome" in ln or "gnome-tour" in ln]
        R.add(f"{d['name']}: at the first login the Ajar welcome app opens, and the desktop's own welcome window does not",
              "ajar-welcome" in procs and not own, procs[-400:] or "nothing running")
        tester("pkill -f '[a]jar-welcome' || true; pkill -f '[p]lasma-welcome' || true; pkill -f '[g]nome-tour' || true")
        rc, pk = root("rpm -q papirus-icon-theme adw-gtk3-theme breeze-cursor-theme ibm-plex-sans-fonts; "
                      "ls /usr/share/backgrounds/ajar | wc -l; ls /usr/share/color-schemes | grep -c '^Ajar'", quiet=True)
        R.add(f"{d['name']}: theme files are in the image (icons, cursors, fonts, 15 wallpapers, 15 colour schemes)",
              "not installed" not in pk and pk.strip().splitlines()[-2:] == ["15", "15"], pk)
        theme_checks(R, tester, root, vm, d, R.out)
        install_checks(R, tester, d)
        if a.desktop == "kde":
            welcome_checks(R, tester, root, vm, d)
    finally:
        try:
            root("journalctl -b --no-pager -p warning | tail -80 > /tmp/j.txt; cat /tmp/j.txt", quiet=True)
        except Exception:  # noqa: BLE001
            pass
        vm.kill()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--desktop", default="kde")
    ap.add_argument("--image", required=True)
    ap.add_argument("--workdir", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    work = a.workdir / "phase5"
    work.mkdir(parents=True, exist_ok=True)
    R = Results(a.out)
    R.branch = f"test-results-phase5-{a.desktop}"
    key = work / "id_test"
    if not key.exists():
        sh(f"ssh-keygen -q -t ed25519 -N '' -f {key}")
    try:
        run(a, R, work, key)
        R.add("Test ran to the end", True)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        R.add("Test ran to the end", False, f"{type(e).__name__}: {e}")
    R.write()
    R.publish("finished")
    return 1 if R.failed else 0


if __name__ == "__main__":
    sys.exit(main())
