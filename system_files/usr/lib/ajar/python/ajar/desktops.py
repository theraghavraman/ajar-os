"""Desktop Switcher (phase 4).

Every Ajar desktop is its own system image built from the same Ajar layer.
Switching runs `bootc switch` to the other desktop's image: it is downloaded
in the background and used after one restart. Files, apps and accounts stay,
because they live outside the system image. Each desktop keeps its own look
settings (see /usr/libexec/ajar/desktop-settings). Going back uses
`bootc rollback`, which needs no download, or a switch when the previous
system isn't the one wanted.
"""
import argparse
import json
import os
import subprocess
import sys

from . import ui

CATALOG = "/usr/share/ajar/desktops.json"
OVERRIDE = "/etc/ajar/desktops-override.json"   # tests: a local registry
CURRENT = "/usr/share/ajar/desktop.conf"
PREVIEWS = "/usr/share/ajar/desktop-previews"


def load_catalog():
    with open(CATALOG) as f:
        cat = json.load(f)
    registry = cat.get("registry", "ghcr.io/theraghavraman")
    tag = "latest"
    try:
        with open(OVERRIDE) as f:
            ov = json.load(f)
        registry = ov.get("registry", registry)
        tag = ov.get("tag", tag)
    except (OSError, ValueError):
        pass
    nv = {n["desktop"]: n["image"] for n in cat.get("nvidia_images", [])}
    for d in cat["desktops"]:
        d["ref"] = f"{registry}/{d['image']}:{tag}"
        if d["id"] in nv:
            d["nvidia_image"] = nv[d["id"]]
            d["nvidia_ref"] = f"{registry}/{nv[d['id']]}:{tag}"
    return cat


NVIDIA_MARK = "/usr/share/ajar/nvidia"


def on_nvidia_image():
    """True when this system is one of the NVIDIA versions (phase 6)."""
    return os.path.exists(NVIDIA_MARK)


def current_id():
    try:
        with open(CURRENT) as f:
            for line in f:
                if line.startswith("ID="):
                    return line.split("=", 1)[1].strip()
    except OSError:
        pass
    return "kde"


def image_name(ref):
    """'ostree-unverified-registry:ghcr.io/x/ajar-os-gnome:latest' -> 'ajar-os-gnome'"""
    if not ref:
        return ""
    ref = ref.split("@", 1)[0]
    last = ref.rsplit("/", 1)[-1]
    return last.split(":", 1)[0]


def deployments():
    """The system's deployments from rpm-ostree (works without administrator rights)."""
    try:
        out = subprocess.run(["rpm-ostree", "status", "--json"], capture_output=True, text=True, timeout=60)
        data = json.loads(out.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    deps = []
    for d in data.get("deployments", []):
        ref = d.get("container-image-reference") or d.get("origin") or ""
        deps.append({"ref": ref, "image": image_name(ref), "booted": bool(d.get("booted")),
                     "staged": bool(d.get("staged")), "pinned": bool(d.get("pinned"))})
    return deps


def by_image(cat):
    m = {d["image"]: d for d in cat["desktops"]}
    m.update({d["nvidia_image"]: d for d in cat["desktops"] if d.get("nvidia_image")})
    return m


def state(cat=None):
    cat = cat or load_catalog()
    imgs = by_image(cat)
    deps = deployments()
    staged = next((imgs.get(d["image"]) for d in deps if d["staged"]), None)
    booted_i = next((i for i, d in enumerate(deps) if d["booted"]), None)
    # rpm-ostree lists the staged one first, then booted, then the previous system
    rollback = None
    if booted_i is not None:
        for d in deps[booted_i + 1:]:
            if not d["staged"]:
                rollback = imgs.get(d["image"])
                break
    return {"current": current_id(), "staged": staged["id"] if staged else None,
            "previous": rollback["id"] if rollback else None, "deployments": deps}


def _root(cmd):
    if os.geteuid() == 0:
        return cmd
    return ["pkexec", *cmd]


def switch(desktop, cat=None, assume_yes=False):
    """Download the desktop's image and use it after the next restart.
    Returns True when it is ready (staged)."""
    cat = cat or load_catalog()
    d = next((x for x in cat["desktops"] if x["id"] == desktop), None)
    if d is None:
        ui.message("desktop-unknown", "Desktops", f"Ajar has no desktop called “{desktop}”.", level="error")
        return False
    if desktop == current_id():
        ui.message("desktop-current", "Desktops", f"{d['name']} is the desktop you're using now.")
        return False
    warn = ""
    if d.get("status") == "experimental":
        warn = f"{d['name']} is experimental: {d.get('note', '')}\n\n"
    ref = d["ref"]
    if on_nvidia_image():
        if d.get("nvidia_ref"):
            ref = d["nvidia_ref"]
        else:
            warn += (f"{d['name']} has no NVIDIA version yet, so it will use the basic open driver for "
                     "your NVIDIA graphics card, which is slower and can't run most games well.\n\n")
    if not assume_yes:
        ok, _ = ui.ask("desktop-switch-confirm", f"Switch to {d['name']}?", warn +
                       f"Ajar will download the {d['name']} version of the system (usually 2 to 4 GB) "
                       f"and start it after a restart.\n\n"
                       "Your files, apps and accounts stay as they are. Each desktop keeps its own "
                       "look settings, so your current ones are kept for when you come back.\n\n"
                       "You can come back here and press “Go back”, or pick the previous system "
                       "in the startup menu.",
                       yes=f"Download {d['name']}", no="Cancel")
        if not ok:
            ui.log_event("desktop-switch", "desktop-switch-cancelled", desktop=desktop)
            return False
    rc, out = ui.run_with_progress("desktop-switch-progress", f"Getting {d['name']}",
                                   f"Downloading {d['name']}. You can keep working; this can take a while.",
                                   _root(["bootc", "switch", ref]))
    ui.log_event("desktop-switch", "desktop-switch-done", desktop=desktop, ref=ref, rc=rc, output=out[-3000:])
    if rc != 0:
        ui.message("desktop-switch-failed", "Desktops",
                   f"Ajar couldn't get {d['name']}. Check the internet connection and try again.",
                   details=out[-3000:], level="error")
        return False
    return True


def back(cat=None, assume_yes=False):
    """Go back to the system that ran before the last switch (no download)."""
    cat = cat or load_catalog()
    st = state(cat)
    prev = next((x for x in cat["desktops"] if x["id"] == st["previous"]), None)
    if prev is None:
        ui.message("desktop-no-previous", "Desktops", "There is no earlier desktop to go back to.")
        return False
    if not assume_yes:
        ok, _ = ui.ask("desktop-back-confirm", f"Go back to {prev['name']}?",
                       f"After a restart you'll be back in {prev['name']}, with its look settings. "
                       "Nothing needs to be downloaded.", yes="Go back", no="Cancel")
        if not ok:
            return False
    rc, out = ui.run_with_progress("desktop-back-progress", "Going back", f"Getting {prev['name']} ready.",
                                   _root(["bootc", "rollback"]))
    ui.log_event("desktop-back", "desktop-back-done", desktop=prev["id"], rc=rc, output=out[-3000:])
    if rc != 0:
        ui.message("desktop-back-failed", "Desktops", "Ajar couldn't go back.", details=out[-3000:], level="error")
        return False
    return True


def offer_restart():
    ok, _ = ui.ask("desktop-restart", "Restart now?",
                   "The new desktop starts after a restart. Save your work first.",
                   yes="Restart now", no="Later")
    if ok and not ui.test_mode():
        subprocess.run(["systemctl", "reboot"])


# ----------------------------------------------------------------- window
def window():
    qw = ui._qt()
    if qw is None:
        print("The Desktop Switcher needs a desktop session. Try: ajar-desktops --list", file=sys.stderr)
        return 1
    from PyQt6 import QtCore, QtGui

    cat = load_catalog()
    win = qw.QWidget()
    win.setWindowTitle("Desktops")
    win.resize(980, 720)
    outer = qw.QVBoxLayout(win)
    title = qw.QLabel("<h2>Choose your desktop</h2>")
    outer.addWidget(title)
    intro = qw.QLabel("Your files, apps and accounts stay the same on every desktop. Each desktop keeps "
                      "its own look settings. A new desktop is downloaded (usually 2 to 4 GB) and starts "
                      "after one restart.")
    intro.setWordWrap(True)
    outer.addWidget(intro)
    banner = qw.QLabel()
    banner.setWordWrap(True)
    outer.addWidget(banner)
    bar = qw.QHBoxLayout()
    back_btn = qw.QPushButton()
    restart_btn = qw.QPushButton(QtGui.QIcon.fromTheme("system-reboot"), "Restart now")
    bar.addWidget(back_btn)
    bar.addStretch(1)
    bar.addWidget(restart_btn)
    outer.addLayout(bar)
    scroll = qw.QScrollArea()
    scroll.setWidgetResizable(True)
    holder = qw.QWidget()
    grid = qw.QGridLayout(holder)
    scroll.setWidget(holder)
    outer.addWidget(scroll, 1)

    cards = {}

    def refresh():
        st = state(cat)
        names = {d["id"]: d["name"] for d in cat["desktops"]}
        cur = names.get(st["current"], st["current"])
        if st["staged"]:
            banner.setText(f"<b>{names.get(st['staged'], st['staged'])}</b> is ready and starts after a restart. "
                           f"You're using {cur} now.")
        else:
            banner.setText(f"You're using <b>{cur}</b>.")
        restart_btn.setVisible(bool(st["staged"]))
        if st["previous"] and st["previous"] != st["current"]:
            back_btn.setText(f"Go back to {names.get(st['previous'], st['previous'])}")
            back_btn.setVisible(True)
        else:
            back_btn.setVisible(False)
        for did, (btn, badge) in cards.items():
            if did == st["current"]:
                btn.setText("Using now")
                btn.setEnabled(False)
            elif did == st["staged"]:
                btn.setText("Starts after restart")
                btn.setEnabled(False)
            else:
                btn.setText("Switch")
                btn.setEnabled(True)

    cols = 3
    for i, d in enumerate(cat["desktops"]):
        card = qw.QFrame()
        card.setFrameShape(qw.QFrame.Shape.StyledPanel)
        lay = qw.QVBoxLayout(card)
        pic = qw.QLabel()
        pic.setFixedSize(280, 175)
        pic.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        path = os.path.join(PREVIEWS, f"{d['id']}.png")
        if os.path.exists(path):
            pic.setPixmap(QtGui.QPixmap(path).scaled(280, 175, QtCore.Qt.AspectRatioMode.KeepAspectRatio,
                                                     QtCore.Qt.TransformationMode.SmoothTransformation))
        else:
            pic.setText("No preview yet")
        lay.addWidget(pic)
        name = qw.QLabel(f"<b>{d['name']}</b>")
        lay.addWidget(name)
        about = qw.QLabel(d.get("about", ""))
        about.setWordWrap(True)
        lay.addWidget(about, 1)
        badge = qw.QLabel(("⚠ Experimental: " if d.get("status") == "experimental" else "") + d.get("note", ""))
        badge.setWordWrap(True)
        lay.addWidget(badge)
        btn = qw.QPushButton("Switch")
        btn.clicked.connect(lambda _=False, did=d["id"]: (switch(did, cat) and offer_restart(), refresh()))
        lay.addWidget(btn)
        cards[d["id"]] = (btn, badge)
        grid.addWidget(card, i // cols, i % cols)

    back_btn.clicked.connect(lambda: (back(cat) and offer_restart(), refresh()))
    restart_btn.clicked.connect(lambda: subprocess.run(["systemctl", "reboot"]))
    refresh()
    win.show()
    return ui._app.exec()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Switch between Ajar's desktops.")
    ap.add_argument("--list", action="store_true", help="list the desktops")
    ap.add_argument("--json", action="store_true", help="with --list or --status: print JSON")
    ap.add_argument("--status", action="store_true", help="the current, waiting and previous desktop")
    ap.add_argument("--switch", metavar="ID", help="switch to this desktop after the next restart")
    ap.add_argument("--back", action="store_true", help="go back to the previous desktop after the next restart")
    ap.add_argument("--yes", action="store_true", help="don't ask before downloading")
    ap.add_argument("--restart", action="store_true", help="restart when ready")
    a = ap.parse_args(argv)
    if a.list:
        cat = load_catalog()
        cur = current_id()
        if a.json:
            print(json.dumps(cat["desktops"], indent=1))
        else:
            for d in cat["desktops"]:
                print(f"{'*' if d['id'] == cur else ' '} {d['id']:14} {d['name']:16} {d['ref']}")
        return 0
    if a.status:
        st = state()
        print(json.dumps(st, indent=1) if a.json else
              f"Using: {st['current']}\nAfter restart: {st['staged'] or '-'}\nPrevious: {st['previous'] or '-'}")
        return 0
    if a.switch or a.back:
        ok = switch(a.switch, assume_yes=a.yes) if a.switch else back(assume_yes=a.yes)
        if ok and a.restart and not ui.test_mode():
            subprocess.run(["systemctl", "reboot"])
        return 0 if ok else 1
    return window()
