"""Games: what is ready for gaming on Ajar, and the launchers to add.

Included in Ajar (Fedora packages): Lutris, MangoHud (the performance
overlay), GameMode, gamescope, and the rules that make game controllers work.
Steam and Heroic come from Flathub, only when the person asks: Heroic is
published there by its own makers; Steam on Flathub is packaged by the
Flathub community, not by Valve, and Steam itself is not open source.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

from . import ui

HOME = os.path.realpath(os.path.expanduser("~"))
ENV_FILE = os.path.join(HOME, ".config/environment.d/60-ajar-mangohud.conf")
MANGO_CONF = os.path.join(HOME, ".config/MangoHud/MangoHud.conf")
FLATPAKS = {
    "steam": ("com.valvesoftware.Steam", "Steam",
              "Steam is Valve's game store. It is not open source. Ajar installs it from Flathub, where "
              "it is packaged by the Flathub community rather than by Valve. The first time it starts, "
              "Steam asks you to accept Valve's Steam Subscriber Agreement."),
    "heroic": ("com.heroicgameslauncher.hgl", "Heroic Games Launcher",
               "Heroic plays games from the Epic Games Store, GOG and Amazon Prime Gaming. It is open "
               "source (GPL 3.0) and published on Flathub by its own makers."),
}
OVERLAY_LAYER = "org.freedesktop.Platform.VulkanLayer.MangoHud"


def run(cmd, timeout=600):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def flatpak_installed(app_id):
    return run(["flatpak", "info", app_id], timeout=30).returncode == 0


def status():
    controllers = []
    try:
        with open("/proc/bus/input/devices") as f:
            for block in f.read().split("\n\n"):
                if "js" in block and "N: Name=" in block:
                    controllers.append(block.split('N: Name="', 1)[1].split('"', 1)[0])
    except OSError:
        pass
    return {
        "lutris": bool(shutil.which("lutris")),
        "mangohud": bool(shutil.which("mangohud")),
        "gamemode": bool(shutil.which("gamemoderun")),
        "gamescope": bool(shutil.which("gamescope")),
        "controller_rules": os.path.exists("/usr/lib/udev/rules.d/60-steam-input.rules") or
        any(f.startswith("60-steam") for f in os.listdir("/usr/lib/udev/rules.d")),
        "steam": flatpak_installed(FLATPAKS["steam"][0]),
        "heroic": flatpak_installed(FLATPAKS["heroic"][0]),
        "overlay_on": overlay_on(),
        "controllers": controllers,
    }


def overlay_on():
    try:
        with open(ENV_FILE) as f:
            return "MANGOHUD=1" in f.read()
    except OSError:
        return False


def set_overlay(on):
    """Show the performance overlay (frame rate, CPU and GPU use) in every game.
    Right Shift + F12 hides or shows it while playing."""
    os.makedirs(os.path.dirname(ENV_FILE), exist_ok=True)
    if on:
        with open(ENV_FILE, "w") as f:
            f.write("# Written by Ajar's Games app: MangoHud's overlay in every game.\nMANGOHUD=1\n")
        os.makedirs(os.path.dirname(MANGO_CONF), exist_ok=True)
        if not os.path.exists(MANGO_CONF):
            with open(MANGO_CONF, "w") as f:
                f.write("# Ajar's starting point; see MangoHud's documentation for more.\n"
                        "fps\nframetime\ncpu_stats\ngpu_stats\nram\nposition=top-left\n"
                        "toggle_hud=Shift_R+F12\nfont_size=20\n")
    elif os.path.exists(ENV_FILE):
        os.remove(ENV_FILE)
    # Flatpak games (Steam, Heroic) see the setting through an override
    for app_id, _name, _t in FLATPAKS.values():
        if flatpak_installed(app_id):
            run(["flatpak", "override", "--user", f"--env=MANGOHUD={'1' if on else '0'}", app_id], timeout=60)
    ui.log_event("games-overlay", "games-overlay", on=on)
    return overlay_on()


def install(which, assume_yes=False):
    app_id, name, text = FLATPAKS[which]
    if flatpak_installed(app_id):
        return 0
    if not assume_yes and not ui.ask(f"games-{which}", f"Install {name}?", text + "\n\nDownload size: "
                                     "several hundred MB.", yes=f"Install {name}", no="Cancel")[0]:
        return 1
    rc, _out = ui.run_with_progress(f"games-{which}-install", f"Installing {name}",
                                    f"Downloading {name} from Flathub.",
                                    ["flatpak", "install", "--user", "-y", "--noninteractive", "flathub", app_id])
    if rc == 0 and overlay_on():
        run(["flatpak", "install", "--user", "-y", "--noninteractive", "flathub", OVERLAY_LAYER], timeout=1800)
        run(["flatpak", "override", "--user", "--env=MANGOHUD=1", app_id])
    return rc


def window():
    from PyQt6 import QtWidgets
    ui._qt()
    st = status()
    w = QtWidgets.QWidget()
    w.setWindowTitle("Games")
    w.resize(620, 420)
    lay = QtWidgets.QVBoxLayout(w)

    def yes(v):
        return "ready" if v else "not installed"
    lines = [f"Lutris (games from many stores, and Windows games): {yes(st['lutris'])}",
             f"GameMode (more speed while a game runs): {yes(st['gamemode'])}",
             f"Game controllers (Xbox, PlayStation, Switch, Steam): {'ready' if st['controller_rules'] else 'basic'}"
             + (f"; connected: {', '.join(st['controllers'])}" if st["controllers"] else ""),
             f"Steam: {yes(st['steam'])}", f"Heroic: {yes(st['heroic'])}"]
    lab = QtWidgets.QLabel("\n".join(lines))
    lab.setWordWrap(True)
    lay.addWidget(lab)
    ov = QtWidgets.QCheckBox("Show the performance overlay in games (frame rate, CPU and graphics use). "
                             "Right Shift + F12 hides it while playing. Takes effect after you log in again.")
    ov.setChecked(st["overlay_on"])
    ov.toggled.connect(set_overlay)
    lay.addWidget(ov)
    row = QtWidgets.QHBoxLayout()
    for key in ("steam", "heroic"):
        b = QtWidgets.QPushButton(f"Install {FLATPAKS[key][1]}…")
        b.setEnabled(not st[key])
        b.clicked.connect(lambda _=False, k=key: install(k))
        row.addWidget(b)
    lb = QtWidgets.QPushButton("Open Lutris")
    lb.clicked.connect(lambda: subprocess.Popen(["lutris"], start_new_session=True))
    row.addWidget(lb)
    lay.addLayout(row)
    lay.addStretch(1)
    ui.log_event("window", "games")
    w.show()
    return QtWidgets.QApplication.instance().exec()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Games: launchers, controllers and the performance overlay.")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--overlay", choices=["on", "off"])
    ap.add_argument("--install", choices=list(FLATPAKS))
    ap.add_argument("--yes", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.overlay:
        set_overlay(a.overlay == "on")
    if a.install:
        return install(a.install, a.yes and ui.test_mode())
    if a.status or a.overlay:
        print(json.dumps(status(), indent=1))
        return 0
    return window()


if __name__ == "__main__":
    sys.exit(main())
