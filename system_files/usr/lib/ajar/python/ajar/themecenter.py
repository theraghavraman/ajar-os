"""Theme Center (phase 5): change the whole look at once, and undo it.

One choice changes the colours of KDE (Qt) and GTK apps, the icons, the
cursor, the fonts, the wallpaper, the panel layout (KDE Plasma) and the
login screen wallpaper (KDE Plasma's login screen, after the administrator
password). Light, dark and automatic (light by day, dark by night) modes.

Before every change the current settings are saved, so "Undo" can put back
exactly what was there, also the user's own look from before Ajar's Theme
Center was ever used. Themes downloaded from the KDE Store or GNOME-Look can
be installed from their file; a theme that contains scripts is shown with a
warning first, because scripts can run anything.
"""
import argparse
import configparser
import datetime
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import time
import zipfile

from . import themedata as td
from . import ui

HOME = os.path.expanduser("~")
STATE = os.path.join(HOME, ".config/ajar/theme.json")
UNDO = os.path.join(HOME, ".local/share/ajar/theme-undo")
DESKTOP_CONF = "/usr/share/ajar/desktop.conf"
SYSTEM_HELPER = "/usr/libexec/ajar/theme-system"
LOGIN_CONF = "/etc/plasmalogin.conf.d/90-ajar-theme.conf"
STORES = {"KDE Store": "https://store.kde.org/", "GNOME-Look": "https://www.gnome-look.org/"}
LAYOUTS = {"default": "Ajar (panel at the bottom)",
           "windows": "Familiar to Windows users (taskbar)",
           "mac": "Familiar to Mac users (top bar and dock)"}
DAY = ("07:00", "19:00")   # automatic mode: light from 07:00, dark from 19:00

KDE_FILES = [".config/kdeglobals", ".config/plasmarc", ".config/kcminputrc", ".config/kwinrc",
             ".config/plasma-org.kde.plasma.desktop-appletsrc", ".config/plasmashellrc",
             ".config/gtk-3.0/settings.ini", ".config/gtk-3.0/gtk.css", ".config/gtk-3.0/colors.css",
             ".config/gtk-4.0/settings.ini", ".config/gtk-4.0/gtk.css", ".config/gtk-4.0/colors.css",
             ".gtkrc-2.0", ".config/xsettingsd/xsettingsd.conf", ".config/ajar/theme.json"]
GTK_FILES = [".config/gtk-3.0/settings.ini", ".config/gtk-3.0/gtk.css", ".config/gtk-4.0/settings.ini",
             ".config/gtk-4.0/gtk.css", ".config/ajar/theme.json"]

# gsettings keys per desktop family: role -> (schema, key)
GSETTINGS = {
    "gnome": {"scheme": ("org.gnome.desktop.interface", "color-scheme"),
              "gtk": ("org.gnome.desktop.interface", "gtk-theme"),
              "icons": ("org.gnome.desktop.interface", "icon-theme"),
              "cursor": ("org.gnome.desktop.interface", "cursor-theme"),
              "font": ("org.gnome.desktop.interface", "font-name"),
              "mono": ("org.gnome.desktop.interface", "monospace-font-name"),
              "accent": ("org.gnome.desktop.interface", "accent-color"),
              "wallpaper": ("org.gnome.desktop.background", "picture-uri"),
              "wallpaper_dark": ("org.gnome.desktop.background", "picture-uri-dark"),
              "lock": ("org.gnome.desktop.screensaver", "picture-uri")},
    "cinnamon": {"gtk": ("org.cinnamon.desktop.interface", "gtk-theme"),
                 "icons": ("org.cinnamon.desktop.interface", "icon-theme"),
                 "cursor": ("org.cinnamon.desktop.interface", "cursor-theme"),
                 "font": ("org.cinnamon.desktop.interface", "font-name"),
                 "scheme": ("org.gnome.desktop.interface", "color-scheme"),
                 "wallpaper": ("org.cinnamon.desktop.background", "picture-uri")},
    "mate": {"gtk": ("org.mate.interface", "gtk-theme"), "icons": ("org.mate.interface", "icon-theme"),
             "cursor": ("org.mate.peripherals-mouse", "cursor-theme"), "font": ("org.mate.interface", "font-name"),
             "mono": ("org.mate.interface", "monospace-font-name"),
             "wallpaper_file": ("org.mate.background", "picture-filename")},
}
GSETTINGS["budgie"] = dict(GSETTINGS["gnome"])
for _k in ("accent", "lock"):
    GSETTINGS["budgie"].pop(_k, None)


# ------------------------------------------------------------------ helpers
def run(cmd, **kw):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=kw.pop("timeout", 60), **kw)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(cmd, 127, "", str(e))


def desktop_id():
    try:
        with open(DESKTOP_CONF) as f:
            for line in f:
                if line.startswith("ID="):
                    return line.split("=", 1)[1].strip()
    except OSError:
        pass
    cur = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    for d in ("kde", "gnome", "cinnamon", "mate", "budgie", "xfce"):
        if d in cur:
            return d
    return "other"


def family(desk=None):
    desk = desk or desktop_id()
    if desk == "kde":
        return "kde"
    if desk in GSETTINGS:
        return desk
    if desk == "xfce":
        return "xfce"
    return "gtk"


def load_state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(state):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w") as f:
        json.dump(state, f, indent=1)


def effective_mode(theme, mode, now=None):
    avail = td.modes(theme)
    if mode == "auto":
        now = now or datetime.datetime.now().strftime("%H:%M")
        mode = "light" if DAY[0] <= now < DAY[1] else "dark"
    return mode if mode in avail else avail[0]


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def ini_set(path, section, values):
    cp = configparser.RawConfigParser()
    cp.optionxform = str
    try:
        cp.read(path)
    except configparser.Error:
        cp = configparser.RawConfigParser()
        cp.optionxform = str
    if not cp.has_section(section):
        cp.add_section(section)
    for k, v in values.items():
        cp.set(section, k, v)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        cp.write(f, space_around_delimiters=False)


# --------------------------------------------------------------- KDE Plasma
def plasma_script(js):
    r = run(["busctl", "--user", "--json=short", "call", "org.kde.plasmashell", "/PlasmaShell",
             "org.kde.PlasmaShell", "evaluateScript", "s", js], timeout=60)
    if r.returncode != 0:
        raise RuntimeError("Plasma didn't accept the change: " + (r.stderr or r.stdout).strip()[:300])
    try:
        return json.loads(r.stdout)["data"][0]
    except (ValueError, KeyError, IndexError):
        return r.stdout


def kread(file, group, key, default=""):
    r = run(["kreadconfig6", "--file", file, "--group", group, "--key", key, "--default", default])
    return r.stdout.strip() if r.returncode == 0 else default


def kwrite(file, group, key, value):
    run(["kwriteconfig6", "--file", file, "--group", group, "--key", key, value])


def kde_read():
    try:
        wall = plasma_script('var d=desktops()[0]; d.currentConfigGroup=["Wallpaper","org.kde.image","General"];'
                             'print(d.readConfig("Image",""));').strip()
    except RuntimeError:
        wall = ""
    return {"scheme": kread("kdeglobals", "General", "ColorScheme", "BreezeLight"),
            "icons": kread("kdeglobals", "Icons", "Theme", "breeze"),
            "cursor": kread("kcminputrc", "Mouse", "cursorTheme", "breeze_cursors"),
            "plasma": kread("plasmarc", "Theme", "name", "default"),
            "font": kread("kdeglobals", "General", "font", ""),
            "fixed": kread("kdeglobals", "General", "fixed", ""),
            "wallpaper": wall}


def kde_font(family_name, size=10):
    return f"{family_name},{size},-1,5,400,0,0,0,0,0,0,0,0,0,0,1"


def kde_apply_values(v):
    errors = []
    for cmd in (["plasma-apply-colorscheme", v["scheme"]],
                ["plasma-apply-desktoptheme", v["plasma"]],
                ["/usr/libexec/plasma-changeicons", v["icons"]],
                ["plasma-apply-cursortheme", v["cursor"]]):
        r = run(cmd)
        # plasma-apply-* exit non-zero when the value is already in use
        if r.returncode not in (0, 1):
            errors.append(f"{os.path.basename(cmd[0])}: {(r.stderr or r.stdout).strip()[:200]}")
    for key in ("font", "fixed"):
        if v.get(key):
            kwrite("kdeglobals", "General", key, v[key])
            if key == "font":
                for k2 in ("menuFont", "toolBarFont", "smallestReadableFont"):
                    kwrite("kdeglobals", "General", k2, v[key])
                kwrite("kdeglobals", "WM", "activeFont", v[key])
    wall = (v.get("wallpaper") or "").replace("file://", "")
    if wall and os.path.exists(wall):
        r = run(["plasma-apply-wallpaperimage", wall])
        if r.returncode != 0:
            errors.append("wallpaper: " + (r.stderr or r.stdout).strip()[:200])
    return errors


def kde_values(theme, mode, font):
    sans, mono = td.FONTS.get(font, td.FONTS["noto"])
    icons = td.ICONS_AJAR if theme == "ajar" else td.ICONS
    return {"scheme": td.scheme_name(theme, mode), "icons": icons[mode], "cursor": td.CURSORS[mode],
            "plasma": "breeze-dark" if mode == "dark" else "breeze-light",
            "font": kde_font(sans), "fixed": kde_font(mono), "wallpaper": td.wallpaper_path(theme, mode)}


LAYOUT_JS = {
    "windows": """
var bar = new Panel; bar.location = "bottom"; bar.height = Math.round(gridUnit * 2.6); bar.floating = false;
var k = bar.addWidget("org.kde.plasma.kickoff"); k.currentConfigGroup = ["General"]; k.writeConfig("icon", "ajar-logo-icon");
var t = bar.addWidget("org.kde.plasma.icontasks"); t.currentConfigGroup = ["General"];
t.writeConfig("launchers", LAUNCHERS);
bar.addWidget("org.kde.plasma.marginsseparator");
bar.addWidget("org.kde.plasma.systemtray");
bar.addWidget("org.kde.plasma.digitalclock");
bar.addWidget("org.kde.plasma.showdesktop");
""",
    "mac": """
var top = new Panel; top.location = "top"; top.height = Math.round(gridUnit * 1.6); top.floating = false;
var k = top.addWidget("org.kde.plasma.kickoff"); k.currentConfigGroup = ["General"]; k.writeConfig("icon", "ajar-logo-icon");
top.addWidget("org.kde.plasma.appmenu");
top.addWidget("org.kde.plasma.panelspacer");
top.addWidget("org.kde.plasma.systemtray");
top.addWidget("org.kde.plasma.digitalclock");
var dock = new Panel; dock.location = "bottom"; dock.height = Math.round(gridUnit * 3.2);
dock.alignment = "center"; dock.lengthMode = "fit"; dock.hiding = "dodgewindows"; dock.floating = true;
var t = dock.addWidget("org.kde.plasma.icontasks"); t.currentConfigGroup = ["General"];
t.writeConfig("launchers", LAUNCHERS);
""",
}
# Pinned apps on the old task bar carry over to the new one.
KEEP_LAUNCHERS_JS = """
var LAUNCHERS = [];
panels().forEach(function (p) { p.widgets().forEach(function (w) {
    if (w.type != "org.kde.plasma.icontasks" && w.type != "org.kde.plasma.taskmanager") return;
    w.currentConfigGroup = ["General"];
    var l = w.readConfig("launchers", []);
    if (typeof l === "string") l = l.length ? l.split(",") : [];
    for (var i = 0; i < l.length; i++) if (LAUNCHERS.indexOf(l[i]) < 0) LAUNCHERS.push(l[i]);
}); });
if (LAUNCHERS.length == 0) LAUNCHERS = ["preferred://filemanager", "preferred://browser",
    "applications:org.kde.discover.desktop", "applications:systemsettings.desktop"];
"""
BREEZE_LAYOUT = "/usr/share/plasma/look-and-feel/org.kde.breeze.desktop/contents/layouts/org.kde.plasma.desktop-layout.js"


def kde_layout(name):
    if name == "default":
        try:
            with open(BREEZE_LAYOUT) as f:
                body = f.read()
        except OSError:
            body = LAYOUT_JS["windows"]
    else:
        body = LAYOUT_JS[name]
    js = KEEP_LAUNCHERS_JS + "panels().forEach(function (p) { p.remove(); });\n" + body + \
         '\nprint(panels().map(function (p) { return p.location + ":" + p.widgets().map(function (w) { return w.type; }).join(","); }).join(";"));'
    return plasma_script(js)


def kde_panels():
    try:
        return plasma_script('print(panels().map(function (p) { return p.location + ":" + '
                             'p.widgets().map(function (w) { return w.type; }).join(","); }).join(";"));').strip()
    except RuntimeError as e:
        return f"error: {e}"


def kde_pinned():
    """The apps pinned on the task bars, for the test and --dump."""
    try:
        return plasma_script(
            'var n = []; panels().forEach(function (p) { p.widgets().forEach(function (w) {'
            ' if (w.type != "org.kde.plasma.icontasks") return; w.currentConfigGroup = ["General"];'
            ' var l = w.readConfig("launchers", []); if (typeof l === "string") l = l.split(",");'
            ' n = n.concat(l); }); }); print(n.join(","));').strip()
    except RuntimeError as e:
        return f"error: {e}"


def restart_plasmashell(restore):
    """Stop Plasma's shell, put saved panel files back, start it again
    (the shell writes its panels to disk when it stops)."""
    run(["systemctl", "--user", "stop", "plasma-plasmashell.service"], timeout=60)
    restore()
    r = run(["systemctl", "--user", "start", "plasma-plasmashell.service"], timeout=60)
    if r.returncode != 0:
        subprocess.Popen(["setsid", "plasmashell"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ----------------------------------------------------------- GTK and others
def gs_get(schema, key):
    r = run(["gsettings", "get", schema, key])
    return r.stdout.strip() if r.returncode == 0 else None


def gs_set(schema, key, value):
    """value is GVariant text (as gsettings get prints it)."""
    return run(["gsettings", "set", schema, key, value])


def gvar(s):
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"


def gtk_files(theme, mode, sans):
    css = td.gtk_css(theme, mode)
    for v in ("3.0", "4.0"):
        write(os.path.join(HOME, f".config/gtk-{v}/gtk.css"), css)
        ini_set(os.path.join(HOME, f".config/gtk-{v}/settings.ini"), "Settings", {
            "gtk-application-prefer-dark-theme": "true" if mode == "dark" else "false",
            "gtk-icon-theme-name": td.ICONS[mode], "gtk-cursor-theme-name": td.CURSORS[mode],
            "gtk-font-name": f"{sans} 11"} | ({"gtk-theme-name": "adw-gtk3-dark" if mode == "dark" else "adw-gtk3"}
                                              if v == "3.0" else {}))


def gs_read(fam):
    return {role: gs_get(*sk) for role, sk in GSETTINGS.get(fam, {}).items()}


def gs_apply_values(fam, values):
    errors = []
    for role, val in values.items():
        sk = GSETTINGS.get(fam, {}).get(role)
        if sk and val is not None:
            r = gs_set(sk[0], sk[1], val)
            if r.returncode != 0 and role != "accent":
                errors.append(f"{sk[0]} {sk[1]}: {r.stderr.strip()[:200]}")
    return errors


def gs_values(fam, theme, mode, font):
    sans, mono = td.FONTS.get(font, td.FONTS["noto"])
    p = td.palette(theme, mode)
    uri = "file://" + td.wallpaper_path(theme, mode)
    vals = {"scheme": gvar("prefer-dark" if mode == "dark" else "default"),
            "gtk": gvar("adw-gtk3-dark" if mode == "dark" else "adw-gtk3"),
            "icons": gvar(td.ICONS[mode]), "cursor": gvar(td.CURSORS[mode]),
            "font": gvar(f"{sans} 11"), "mono": gvar(f"{mono} 11"), "accent": gvar(p["gnome"]),
            "wallpaper": gvar(uri), "wallpaper_dark": gvar(uri), "lock": gvar(uri),
            "wallpaper_file": gvar(td.wallpaper_path(theme, mode))}
    return {k: v for k, v in vals.items() if k in GSETTINGS.get(fam, {})}


XFCONF = {"gtk": ("/Net/ThemeName", lambda m: "adw-gtk3-dark" if m == "dark" else "adw-gtk3"),
          "icons": ("/Net/IconThemeName", lambda m: td.ICONS[m]),
          "cursor": ("/Gtk/CursorThemeName", lambda m: td.CURSORS[m])}


def xfce_read():
    out = {}
    for role, (prop, _) in XFCONF.items():
        r = run(["xfconf-query", "-c", "xsettings", "-p", prop])
        out[role] = r.stdout.strip() if r.returncode == 0 else None
    return out


def xfce_apply_values(values):
    for role, val in values.items():
        if role in XFCONF and val:
            run(["xfconf-query", "-c", "xsettings", "-p", XFCONF[role][0], "-n", "-t", "string", "-s", val])
    return []


# ------------------------------------------------------------ login screen
def login_read():
    try:
        with open(LOGIN_CONF) as f:
            return f.read()
    except OSError:
        return None


def login_set(wallpaper):
    """KDE Plasma's login screen; needs the administrator password."""
    cmd = [SYSTEM_HELPER, "--login-wallpaper", wallpaper] if wallpaper else [SYSTEM_HELPER, "--login-reset"]
    if os.geteuid() != 0:
        cmd = ["pkexec"] + cmd
    r = run(cmd, timeout=300)
    return r.returncode == 0, (r.stderr or r.stdout).strip()


# --------------------------------------------------------------- undo stack
def _files_for(fam):
    return KDE_FILES if fam == "kde" else GTK_FILES


def snapshot(fam, reason, login=False, layout=False):
    os.makedirs(UNDO, exist_ok=True)
    n = max([int(x) for x in os.listdir(UNDO) if x.isdigit()] + [0]) + 1
    d = os.path.join(UNDO, str(n))
    os.makedirs(os.path.join(d, "files"))
    files = {}
    for rel in _files_for(fam):
        src = os.path.join(HOME, rel)
        if os.path.exists(src):
            dst = os.path.join(d, "files", rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            files[rel] = "saved"
        else:
            files[rel] = "absent"
    settings = {}
    if fam == "kde":
        settings = kde_read()
        settings["panels"] = kde_panels()
    elif fam in GSETTINGS:
        settings = gs_read(fam)
    elif fam == "xfce":
        settings = xfce_read()
    man = {"desktop": desktop_id(), "family": fam, "reason": reason, "time": datetime.datetime.now().isoformat(),
           "files": files, "settings": settings, "state": load_state() or None,
           "login": {"changed": login, "before": login_read()}, "layout": layout, "installed": []}
    with open(os.path.join(d, "manifest.json"), "w") as f:
        json.dump(man, f, indent=1)
    return d


def undo_entries():
    if not os.path.isdir(UNDO):
        return []
    return sorted((int(x) for x in os.listdir(UNDO) if x.isdigit()), reverse=True)


def undo():
    """Put back what the most recent change replaced."""
    entries = undo_entries()
    if not entries:
        return False, "There is nothing to undo."
    d = os.path.join(UNDO, str(entries[0]))
    with open(os.path.join(d, "manifest.json")) as f:
        man = json.load(f)
    fam = man["family"]
    errors = []
    for kind, ident in man.get("kpackages", []):
        run(["kpackagetool6", "-t", kind, "-r", ident])
    for path in man.get("installed", []):
        if path.startswith(HOME + "/") and os.path.lexists(path):
            shutil.rmtree(path) if os.path.isdir(path) and not os.path.islink(path) else os.remove(path)

    def restore_files():
        for rel, how in man["files"].items():
            dst = os.path.join(HOME, rel)
            if how == "saved":
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(os.path.join(d, "files", rel), dst)
            elif os.path.exists(dst):
                os.remove(dst)

    if man.get("reason") != "install":
        if fam == "kde":
            if man.get("layout"):
                restart_plasmashell(restore_files)
                time.sleep(8)
            else:
                restore_files()
            errors += kde_apply_values(man["settings"])
        else:
            restore_files()
            if fam in GSETTINGS:
                errors += gs_apply_values(fam, man["settings"])
            elif fam == "xfce":
                xfce_apply_values(man["settings"])
        if man.get("login", {}).get("changed"):
            before = man["login"].get("before")
            wall = None
            for line in (before or "").splitlines():
                if line.startswith("Image="):
                    wall = line.split("=", 1)[1].replace("file://", "")
            ok, msg = login_set(wall)
            if not ok:
                errors.append("login screen: " + msg)
    if man.get("state"):
        save_state(man["state"])
    elif man.get("reason") != "install" and os.path.exists(STATE):
        os.remove(STATE)
    shutil.rmtree(d)
    ui.log_event("theme-undo", "theme-center", reason=man.get("reason"), errors=errors)
    return not errors, ("Put back the look from before. " + "; ".join(errors)).strip()


# ------------------------------------------------------------------- apply
def apply(theme, mode="dark", layout=None, font="noto", login=False, record=True, now=None):
    if theme not in td.THEMES:
        raise ValueError(f"Unknown theme: {theme}")
    fam = family()
    eff = effective_mode(theme, mode, now)
    layout = layout if fam == "kde" else None
    old = load_state()
    layout_change = bool(layout) and layout != old.get("layout")
    if record:
        snapshot(fam, "apply", login=login, layout=layout_change)
    errors = []
    sans = td.FONTS.get(font, td.FONTS["noto"])[0]
    if fam == "kde":
        errors += kde_apply_values(kde_values(theme, eff, font))
        if layout_change:
            try:
                kde_layout(layout)
            except (RuntimeError, KeyError) as e:
                errors.append(str(e))
    else:
        gtk_files(theme, eff, sans)
        if fam in GSETTINGS:
            errors += gs_apply_values(fam, gs_values(fam, theme, eff, font))
        elif fam == "xfce":
            xfce_apply_values({r: fn(eff) for r, (_, fn) in XFCONF.items()})
    if login:
        ok, msg = login_set(td.wallpaper_path(theme, eff))
        if not ok:
            errors.append("login screen: " + (msg or "not changed"))
    state = {"theme": theme, "mode": mode, "applied_mode": eff, "font": font,
             "layout": layout or old.get("layout"), "login": login}
    save_state(state)
    ui.log_event("theme-apply", "theme-center", theme=theme, mode=mode, applied=eff, layout=layout,
                 font=font, login=login, errors=errors)
    return errors


def auto_tick(now=None):
    """Called by a timer every 15 minutes: switch light/dark in automatic mode."""
    st = load_state()
    if st.get("mode") != "auto" or st.get("theme") not in td.THEMES:
        return "automatic mode is off"
    eff = effective_mode(st["theme"], "auto", now)
    if eff == st.get("applied_mode"):
        return f"already {eff}"
    apply(st["theme"], "auto", None, st.get("font", "noto"), login=False, record=False, now=now)
    return f"switched to {eff}"


# ------------------------------------------------- themes from the stores
SCRIPT_EXT = (".sh", ".bash", ".py", ".pl", ".rb", ".js", ".bat", ".exe", ".run")


def _members(path):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            return [(i.filename, (i.external_attr >> 16) & 0o111 != 0, i.is_dir()) for i in z.infolist()]
    with tarfile.open(path) as t:
        return [(m.name, bool(m.mode & 0o111) and m.isfile(), m.isdir()) for m in t.getmembers()]


def inspect_theme_file(path):
    """What a downloaded theme file contains, and which parts are scripts."""
    if path.endswith(".colors"):
        return {"kind": "colors", "scripts": [], "names": [os.path.basename(path)]}
    members = _members(path)
    scripts = []
    for name, executable, is_dir in members:
        base = name.rsplit("/", 1)[-1]
        if is_dir or not base:
            continue
        if base.lower().endswith(SCRIPT_EXT) or executable or base.lower() in ("install", "install.sh", "makefile"):
            scripts.append(name)
    return {"kind": "archive", "scripts": scripts, "names": [m[0] for m in members]}


def _safe_extract(path, dest):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for i in z.infolist():
                target = os.path.realpath(os.path.join(dest, i.filename))
                if not target.startswith(os.path.realpath(dest) + os.sep):
                    raise ValueError(f"unsafe path in the file: {i.filename}")
            z.extractall(dest)
    else:
        with tarfile.open(path) as t:
            t.extractall(dest, filter="data")


def _classify(root):
    """Find theme parts inside an unpacked file: [(kind, path, name)]."""
    found = []
    for dirpath, dirs, files in os.walk(root):
        if "metadata.json" in files or "metadata.desktop" in files:
            meta = ""
            for m in ("metadata.json", "metadata.desktop"):
                if m in files:
                    with open(os.path.join(dirpath, m), errors="replace") as f:
                        meta = f.read()
            for kind in ("Plasma/LookAndFeel", "Plasma/Theme", "Plasma/Applet", "KWin/Script"):
                if kind in meta:
                    found.append(("kpackage:" + kind, dirpath, os.path.basename(dirpath)))
                    dirs[:] = []
                    break
            continue
        if "index.theme" in files:
            with open(os.path.join(dirpath, "index.theme"), errors="replace") as f:
                idx = f.read()
            if "cursors" in dirs:
                found.append(("cursor", dirpath, os.path.basename(dirpath)))
                dirs[:] = []
            elif "[Icon Theme]" in idx:
                found.append(("icons", dirpath, os.path.basename(dirpath)))
                dirs[:] = []
            elif any(x in dirs for x in ("gtk-3.0", "gtk-4.0", "gnome-shell", "gtk-2.0")):
                found.append(("gtk", dirpath, os.path.basename(dirpath)))
                dirs[:] = []
            continue
        if any(x in dirs for x in ("gtk-3.0", "gtk-4.0")):
            found.append(("gtk", dirpath, os.path.basename(dirpath)))
            dirs[:] = []
            continue
        for fn in files:
            if fn.endswith(".colors"):
                found.append(("colors", os.path.join(dirpath, fn), fn[:-7]))
    return found


def install_theme_file(path, use=False):
    """Install a theme downloaded from the KDE Store or GNOME-Look.
    Returns (ok, message)."""
    path = os.path.abspath(path)
    if not os.path.isfile(path):
        return False, "The file isn't there."
    try:
        info = inspect_theme_file(path)
    except (tarfile.TarError, zipfile.BadZipFile, OSError) as e:
        return False, f"Ajar couldn't open this theme file: {e}"
    if info["scripts"]:
        shown = "\n".join(info["scripts"][:8]) + ("\n…" if len(info["scripts"]) > 8 else "")
        ok, _ = ui.ask("theme-scripts", "This theme contains scripts",
                       "This theme contains scripts or programs. A theme only needs pictures and settings, "
                       "so scripts are unusual: they can run anything on your computer, with your files. "
                       "Install it only if you trust where it came from.",
                       details="Scripts in the theme:\n" + shown, yes="Install anyway", no="Don't install",
                       warning=True)
        if not ok:
            return False, "Not installed."
    fam = family()
    d = snapshot(fam, "install")
    installed, kpackages, names = [], [], []
    with tempfile.TemporaryDirectory() as tmp:
        if info["kind"] == "colors":
            parts = [("colors", path, os.path.basename(path)[:-7])]
        else:
            try:
                _safe_extract(path, tmp)
            except (ValueError, tarfile.TarError, zipfile.BadZipFile, OSError) as e:
                shutil.rmtree(d)
                return False, f"Ajar couldn't unpack this theme file: {e}"
            parts = _classify(tmp)
        if not parts:
            shutil.rmtree(d)
            return False, "Ajar didn't find a theme it knows in this file (Plasma theme, colour scheme, GTK theme, icons or cursors)."
        for kind, src, name in parts:
            if kind.startswith("kpackage:"):
                ktype = kind.split(":", 1)[1]
                r = run(["kpackagetool6", "-t", ktype, "-i", src], timeout=120)
                if r.returncode != 0:
                    r = run(["kpackagetool6", "-t", ktype, "-u", src], timeout=120)
                if r.returncode == 0:
                    ident = name
                    try:
                        with open(os.path.join(src, "metadata.json")) as f:
                            ident = json.load(f)["KPlugin"]["Id"]
                    except (OSError, ValueError, KeyError):
                        pass
                    kpackages.append([ktype, ident])
                    names.append(f"{ident} ({ktype})")
                continue
            dest_dir = {"colors": ".local/share/color-schemes", "icons": ".local/share/icons",
                        "cursor": ".local/share/icons", "gtk": ".local/share/themes"}[kind]
            dest = os.path.join(HOME, dest_dir, os.path.basename(src))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            if os.path.lexists(dest):
                continue
            (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, dest)
            installed.append(dest)
            names.append(f"{name} ({kind})")
    with open(os.path.join(d, "manifest.json")) as f:
        man = json.load(f)
    man["installed"], man["kpackages"] = installed, kpackages
    with open(os.path.join(d, "manifest.json"), "w") as f:
        json.dump(man, f, indent=1)
    ui.log_event("theme-install", "theme-center", file=path, parts=names, scripts=info["scripts"])
    if use and parts:
        kind, src, name = parts[0]
        if kind == "kpackage:Plasma/LookAndFeel" and kpackages:
            run(["plasma-apply-lookandfeel", "-a", kpackages[0][1]])
        elif kind == "colors" and fam == "kde":
            run(["plasma-apply-colorscheme", name])
    return True, "Installed: " + ", ".join(names) + ". Undo removes it again."


# ---------------------------------------------------------------- the window
def window():
    qw = ui._qt()
    if qw is None:
        print("No display: use --help for the command-line options.")
        return 1
    from PyQt6 import QtCore, QtGui
    st = load_state()
    fam = family()
    win = qw.QWidget()
    win.setWindowTitle("Theme Center")
    win.setWindowIcon(QtGui.QIcon.fromTheme("preferences-desktop-theme"))
    win.resize(980, 680)
    lay = qw.QVBoxLayout(win)
    intro = qw.QLabel("Pick a theme. It changes app colours, icons, cursor, fonts and wallpaper together"
                      + (", and the panel layout if you choose one." if fam == "kde" else ".")
                      + " Undo puts back what was there before.")
    intro.setWordWrap(True)
    lay.addWidget(intro)
    grid_box = qw.QWidget()
    grid = qw.QGridLayout(grid_box)
    group = qw.QButtonGroup(win)
    for i, (tid, t) in enumerate(td.THEMES.items()):
        p = td.palette(tid, "dark" if "dark" in t else "light")
        q = td.palette(tid, "light" if "light" in t else "dark")
        btn = qw.QToolButton()
        btn.setCheckable(True)
        btn.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        pm = QtGui.QPixmap(200, 90)
        pm.fill(QtGui.QColor(q["bg"]))
        painter = QtGui.QPainter(pm)
        painter.fillRect(100, 0, 100, 90, QtGui.QColor(p["bg"]))
        for j, key in enumerate(("surface", "accent", "green", "red")):
            painter.fillRect(12 + j * 46, 56, 38, 22, QtGui.QColor(p[key] if j % 2 else q[key]))
        painter.setPen(QtGui.QColor(q["fg"]))
        painter.drawText(12, 30, "Aa")
        painter.setPen(QtGui.QColor(p["fg"]))
        painter.drawText(112, 30, "Aa")
        painter.end()
        btn.setIcon(QtGui.QIcon(pm))
        btn.setIconSize(QtCore.QSize(200, 90))
        btn.setText(t["name"] + ("" if "light" in t else " (dark only)"))
        btn.setToolTip(t["credit"])
        btn.setProperty("theme", tid)
        if tid == st.get("theme", "ajar"):
            btn.setChecked(True)
        group.addButton(btn)
        grid.addWidget(btn, i // 4, i % 4)
    lay.addWidget(grid_box)
    form = qw.QFormLayout()
    mode = qw.QComboBox()
    for key, label in (("light", "Light"), ("dark", "Dark"), ("auto", f"Automatic (light {DAY[0]}–{DAY[1]})")):
        mode.addItem(label, key)
    mode.setCurrentIndex(max(0, mode.findData(st.get("mode", "dark"))))
    form.addRow("Mode", mode)
    font = qw.QComboBox()
    for key, (sans, _) in td.FONTS.items():
        font.addItem(sans, key)
    font.setCurrentIndex(max(0, font.findData(st.get("font", "noto"))))
    form.addRow("Font", font)
    layout = qw.QComboBox()
    layout.addItem("Keep my panels", None)
    for key, label in LAYOUTS.items():
        layout.addItem(label, key)
    layout.setEnabled(fam == "kde")
    if fam != "kde":
        layout.setToolTip("Panel layouts are available on KDE Plasma.")
    form.addRow("Layout", layout)
    login = qw.QCheckBox("Also use the wallpaper on the login screen (asks for your password)")
    login.setEnabled(fam == "kde")
    form.addRow("", login)
    lay.addLayout(form)
    status = qw.QLabel("")
    status.setWordWrap(True)
    row = qw.QHBoxLayout()
    apply_btn = qw.QPushButton("Apply")
    undo_btn = qw.QPushButton("Undo")
    file_btn = qw.QPushButton("Install a theme file…")
    row.addWidget(apply_btn)
    row.addWidget(undo_btn)
    row.addStretch(1)
    for label, url in STORES.items():
        b = qw.QPushButton(f"Get themes: {label}")
        b.clicked.connect(lambda _=False, u=url: ui.open_url(u))
        row.addWidget(b)
    row.addWidget(file_btn)
    lay.addLayout(row)
    lay.addWidget(status)

    def refresh():
        undo_btn.setEnabled(bool(undo_entries()))

    def do_apply():
        b = group.checkedButton()
        if not b:
            status.setText("Pick a theme first.")
            return
        win.setCursor(QtCore.Qt.CursorShape.WaitCursor)
        try:
            errs = apply(b.property("theme"), mode.currentData(), layout.currentData(), font.currentData(),
                         login.isChecked())
        finally:
            win.unsetCursor()
        status.setText("Done." if not errs else "Done, with problems: " + "; ".join(errs))
        refresh()

    def do_undo():
        ok, msg = undo()
        status.setText(msg)
        refresh()

    def do_file():
        path, _ = qw.QFileDialog.getOpenFileName(win, "Theme file from the KDE Store or GNOME-Look",
                                                 os.path.join(HOME, "Downloads"),
                                                 "Themes (*.tar.gz *.tar.xz *.tar.bz2 *.tgz *.zip *.colors);;All files (*)")
        if path:
            ok, msg = install_theme_file(path, use=False)
            status.setText(msg)
            refresh()

    apply_btn.clicked.connect(do_apply)
    undo_btn.clicked.connect(do_undo)
    file_btn.clicked.connect(do_file)
    refresh()
    win.show()
    ui.log_event("window", "theme-center", desktop=desktop_id())
    return qw.QApplication.instance().exec()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Ajar Theme Center: change the whole look at once, and undo it.")
    ap.add_argument("--list", action="store_true", help="list the themes")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--status", action="store_true", help="show the current theme and what Undo would do")
    ap.add_argument("--apply", metavar="THEME")
    ap.add_argument("--mode", choices=["light", "dark", "auto"], default="dark")
    ap.add_argument("--layout", choices=list(LAYOUTS))
    ap.add_argument("--font", choices=list(td.FONTS), default="noto")
    ap.add_argument("--login", action="store_true", help="also set the login screen wallpaper (KDE Plasma)")
    ap.add_argument("--undo", action="store_true")
    ap.add_argument("--auto-tick", action="store_true", help="for the timer: switch light/dark in automatic mode")
    ap.add_argument("--now", help="time of day for --auto-tick or --apply --mode auto, HH:MM (for tests)")
    ap.add_argument("--install-file", metavar="FILE")
    ap.add_argument("--use", action="store_true", help="with --install-file: use the theme right away")
    ap.add_argument("--dump", action="store_true", help="print the current look settings as JSON (for tests)")
    a = ap.parse_args(argv)
    if a.list:
        rows = [{"id": k, "name": t["name"], "modes": td.modes(k), "credit": t["credit"]} for k, t in td.THEMES.items()]
        print(json.dumps(rows, indent=1) if a.json else "\n".join(
            f"{r['id']:<12} {r['name']:<12} {'/'.join(r['modes']):<11} {r['credit']}" for r in rows))
        return 0
    if a.status:
        out = {"desktop": desktop_id(), "family": family(), "state": load_state(), "undo_steps": len(undo_entries())}
        print(json.dumps(out, indent=1))
        return 0
    if a.dump:
        fam = family()
        out = {"family": fam}
        if fam == "kde":
            out.update(kde_read())
            out["panels"] = kde_panels()
            out["pinned"] = kde_pinned()
        elif fam in GSETTINGS:
            out.update(gs_read(fam))
        out["login"] = login_read()
        print(json.dumps(out, indent=1))
        return 0
    if a.undo:
        ok, msg = undo()
        print(msg)
        return 0 if ok else 1
    if a.auto_tick:
        print(auto_tick(a.now))
        return 0
    if a.install_file:
        ok, msg = install_theme_file(a.install_file, a.use)
        print(msg)
        return 0 if ok else 1
    if a.apply:
        errs = apply(a.apply, a.mode, a.layout, a.font, a.login, now=a.now)
        print("Applied." if not errs else "Applied with problems:\n" + "\n".join(errs))
        return 0 if not errs else 2
    return window()
