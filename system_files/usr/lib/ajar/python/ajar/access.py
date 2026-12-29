"""Accessibility and typing methods: screen reader, magnifier, large text,
and input methods for languages that need more than a keyboard layout.

Used by the welcome app and by `ajar-access` on the command line. Works on
KDE Plasma (kwriteconfig6) and on GTK desktops (gsettings).
"""
import argparse
import glob
import json
import re
import os
import shutil
import subprocess
import sys

from . import ui

HOME = os.path.realpath(os.path.expanduser("~"))

# Typing methods (IBus engines), with plain names.
ENGINES = {
    "pinyin": ("libpinyin", "Chinese (Pinyin)"),
    "japanese": ("anthy", "Japanese"),
    "korean": ("hangul", "Korean"),
    "hindi": ("m17n:hi:inscript2", "Hindi (Devanagari, InScript)"),
    "hindi-phonetic": ("m17n:hi:itrans", "Hindi (phonetic, ITRANS)"),
    "bengali": ("m17n:bn:inscript2", "Bengali (InScript)"),
    "tamil": ("m17n:ta:inscript2", "Tamil (InScript)"),
    "telugu": ("m17n:te:inscript2", "Telugu (InScript)"),
    "gujarati": ("m17n:gu:inscript2", "Gujarati (InScript)"),
    "punjabi": ("m17n:pa:inscript2", "Punjabi (InScript)"),
    "kannada": ("m17n:kn:inscript2", "Kannada (InScript)"),
    "malayalam": ("m17n:ml:inscript2", "Malayalam (InScript)"),
    "urdu": ("m17n:ur:phonetic", "Urdu (phonetic)"),
    "arabic": ("m17n:ar:kbd", "Arabic"),
    "persian": ("m17n:fa:isiri", "Persian (ISIRI)"),
    "amharic": ("m17n:am:sera", "Amharic"),
    "vietnamese": ("m17n:vi:telex", "Vietnamese (Telex)"),
    "thai": ("m17n:th:kesmanee", "Thai"),
    "suggestions": ("typing-booster", "Word suggestions while typing (any language)"),
}
IBUS_WAYLAND = "/usr/share/applications/org.freedesktop.IBus.Panel.Wayland.Gtk3.desktop"


def run(cmd, timeout=60):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(cmd, 1, "", str(e))


def family():
    d = (os.environ.get("XDG_CURRENT_DESKTOP") or "").lower()
    if "kde" in d or shutil.which("plasmashell") and not d:
        return "kde"
    return "gtk"


def kw(file, group, key, value):
    args = ["kwriteconfig6", "--file", file]
    for g in group if isinstance(group, (list, tuple)) else [group]:
        args += ["--group", g]
    return run(args + ["--key", key, "--type", "bool" if isinstance(value, bool) else "string",
                       str(value).lower() if isinstance(value, bool) else str(value)])


def kr(file, group, key, default=""):
    args = ["kreadconfig6", "--file", file]
    for g in group if isinstance(group, (list, tuple)) else [group]:
        args += ["--group", g]
    return run(args + ["--key", key, "--default", default]).stdout.strip()


def gs(schema, key, value):
    return run(["gsettings", "set", schema, key, value])


def gg(schema, key):
    return run(["gsettings", "get", schema, key]).stdout.strip()


def kwin_reconfigure():
    run(["busctl", "--user", "call", "org.kde.KWin", "/KWin", "org.kde.KWin", "reconfigure"])


# ----------------------------------------------------------------- helpers
def screen_reader(on):
    if family() == "kde":
        kw("kaccessrc", "ScreenReader", "Enabled", bool(on))
        if on and shutil.which("orca"):
            subprocess.Popen(["orca", "--replace"], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif not on:
            run(["pkill", "-x", "orca"])
    gs("org.gnome.desktop.a11y.applications", "screen-reader-enabled", "true" if on else "false")
    gs("org.gnome.desktop.interface", "toolkit-accessibility", "true" if on else "false")


def magnifier(on):
    if family() == "kde":
        kw("kwinrc", "Plugins", "zoomEnabled", bool(on))
        kwin_reconfigure()
    else:
        gs("org.gnome.desktop.a11y.applications", "screen-magnifier-enabled", "true" if on else "false")


LARGE = {"font": "Noto Sans,13,-1,5,400,0,0,0,0,0,0,0,0,0,0,1", "menuFont": "Noto Sans,13,-1,5,400,0,0,0,0,0,0,0,0,0,0,1",
         "toolBarFont": "Noto Sans,12,-1,5,400,0,0,0,0,0,0,0,0,0,0,1",
         "smallestReadableFont": "Noto Sans,11,-1,5,400,0,0,0,0,0,0,0,0,0,0,1",
         "fixed": "Noto Sans Mono,13,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"}
NORMAL = {"font": "Noto Sans,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1", "menuFont": "Noto Sans,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1",
          "toolBarFont": "Noto Sans,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1",
          "smallestReadableFont": "Noto Sans,8,-1,5,400,0,0,0,0,0,0,0,0,0,0,1",
          "fixed": "Noto Sans Mono,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"}


def large_text(on):
    """Bigger text everywhere: KDE's fonts, and GTK's text scaling."""
    if family() == "kde":
        for k, v in (LARGE if on else NORMAL).items():
            kw("kdeglobals", "General", k, v)
        kw("kdeglobals", ["WM"], "activeFont", (LARGE if on else NORMAL)["font"])
    gs("org.gnome.desktop.interface", "text-scaling-factor", "1.3" if on else "1.0")
    gs("org.gnome.desktop.interface", "font-name", "'Noto Sans 13'" if on else "'Noto Sans 11'")


def typing(methods):
    """Turn on IBus with these typing methods (keys of ENGINES). [] turns them off."""
    engines = [ENGINES[m][0] for m in methods if m in ENGINES]
    layout = "xkb:us::eng"
    srcs = gg("org.gnome.desktop.input-sources", "sources")
    if family() == "kde":
        layout = "xkb:" + (kr("kxkbrc", "Layout", "LayoutList", "us").split(",")[0] or "us") + "::"
    gs("org.freedesktop.ibus.general", "preload-engines", json.dumps([layout] + engines).replace('"', "'"))
    gs("org.freedesktop.ibus.general", "engines-order", json.dumps([layout] + engines).replace('"', "'"))
    if family() == "kde":
        # Plasma on Wayland starts the input method set as its "virtual keyboard"
        kw("kwinrc", "Wayland", "InputMethod", IBUS_WAYLAND if engines and os.path.exists(IBUS_WAYLAND) else "")
        kwin_reconfigure()
        if engines:
            subprocess.Popen(["ibus", "restart"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        xkb = [s for s in (srcs.strip("@a(ss) []") or "").split("), (") if "xkb" in s]
        base = "('xkb', 'us')" if not xkb else "(" + xkb[0].strip("()") + ")"
        val = "[" + ", ".join([base] + [f"('ibus', '{e}')" for e in engines]) + "]"
        gs("org.gnome.desktop.input-sources", "sources", val)
    return engines


def engine_installed(engine):
    """Whether an IBus typing method is installed. Asks IBus when it is
    running; otherwise looks at the installed files (m17n methods are .mim
    files, the others are listed in IBus's component files)."""
    global _ibus_list
    if _ibus_list is None:
        _ibus_list = run(["ibus", "list-engine", "--name-only"]).stdout.split()
    if _ibus_list:
        return engine in _ibus_list
    if engine.startswith("m17n:"):
        _, lang, name = engine.split(":", 2)
        return os.path.exists(f"/usr/share/m17n/{lang}-{name}.mim")
    for comp in glob.glob("/usr/share/ibus/component/*.xml"):
        # A component lists its engines by name, or names a program that lists
        # them when IBus starts (then the file is usually named after it).
        if os.path.basename(comp)[:-4] == engine:
            return True
        try:
            with open(comp, errors="replace") as f:
                text = f.read()
        except OSError:
            continue
        if re.search(r"<name>\s*" + re.escape(engine) + r"\s*</name>", text) or \
                re.search(r"ibus-engine-" + re.escape(engine) + r"\b", text):
            return True
    return False


_ibus_list = None


def status():
    fam = family()
    st = {"desktop": fam}
    if fam == "kde":
        st["screen_reader"] = kr("kaccessrc", "ScreenReader", "Enabled", "false") == "true"
        st["magnifier"] = kr("kwinrc", "Plugins", "zoomEnabled", "false") == "true"
        st["large_text"] = ",13," in kr("kdeglobals", "General", "font")
        st["input_method"] = kr("kwinrc", "Wayland", "InputMethod")
    else:
        st["screen_reader"] = gg("org.gnome.desktop.a11y.applications", "screen-reader-enabled") == "true"
        st["magnifier"] = gg("org.gnome.desktop.a11y.applications", "screen-magnifier-enabled") == "true"
        st["large_text"] = gg("org.gnome.desktop.interface", "text-scaling-factor") not in ("1.0", "")
        st["input_sources"] = gg("org.gnome.desktop.input-sources", "sources")
    st["ibus_engines"] = gg("org.freedesktop.ibus.general", "preload-engines")
    st["engines_available"] = sorted(k for k, (e, _) in ENGINES.items() if engine_installed(e))
    st["orca"] = bool(shutil.which("orca"))
    return st


def main(argv=None):
    ap = argparse.ArgumentParser(description="Accessibility and typing methods.")
    ap.add_argument("--screen-reader", choices=["on", "off"])
    ap.add_argument("--magnifier", choices=["on", "off"])
    ap.add_argument("--large-text", choices=["on", "off"])
    ap.add_argument("--typing", metavar="LIST", help="comma-separated: " + ",".join(ENGINES) + " (or 'none')")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args(argv)
    if a.screen_reader:
        screen_reader(a.screen_reader == "on")
    if a.magnifier:
        magnifier(a.magnifier == "on")
    if a.large_text:
        large_text(a.large_text == "on")
    if a.typing:
        print("Typing methods:", typing([] if a.typing == "none" else a.typing.split(",")))
    ui.log_event("access", "access", **{k: v for k, v in vars(a).items() if v})
    if a.status or not any((a.screen_reader, a.magnifier, a.large_text, a.typing)):
        print(json.dumps(status(), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
