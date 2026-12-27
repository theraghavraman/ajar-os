"""Shared helpers: where things live, the downloaded-file warning,
menu entries and the list of apps Ajar installed."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import time

HOME = os.path.realpath(os.path.expanduser("~"))
DATA = os.path.join(HOME, ".local/share/ajar")
APPS_MENU = os.path.join(HOME, ".local/share/applications")
ICONS = os.path.join(DATA, "icons")
REGISTRY = os.path.join(DATA, "installed.json")
TRUSTED = os.path.join(DATA, "trusted.json")


def ensure_dirs():
    for d in (DATA, APPS_MENU, ICONS):
        os.makedirs(d, exist_ok=True)


def slugify(text, fallback="app"):
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s[:40] or fallback


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def human_size(n):
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
        n /= 1024
    return str(n)


# --- Downloaded-file warning -------------------------------------------

def origin_url(path):
    for attr in ("user.xdg.origin.url", "user.xdg.referrer.url"):
        try:
            return os.getxattr(path, attr).decode(errors="replace")
        except OSError:
            continue
    return None


def downloads_dir():
    try:
        out = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True,
                             text=True, timeout=5).stdout.strip()
        if out and out != HOME:
            return os.path.realpath(out)
    except (OSError, subprocess.SubprocessError):
        pass
    return os.path.join(HOME, "Downloads")


def is_downloaded(path):
    """A file counts as downloaded when the browser marked where it came
    from, or when it sits in the Downloads folder."""
    if origin_url(path):
        return True
    real = os.path.realpath(path)
    dl = downloads_dir()
    return real == dl or real.startswith(dl + os.sep)


def _load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _save_json(path, data):
    ensure_dirs()
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, path)


def is_trusted(path):
    return sha256(path) in _load_json(TRUSTED, {})


def mark_trusted(path):
    data = _load_json(TRUSTED, {})
    data[sha256(path)] = {"path": os.path.realpath(path), "time": int(time.time())}
    _save_json(TRUSTED, data)


def needs_warning(path):
    return is_downloaded(path) and not is_trusted(path)


def warning_text(path):
    origin = origin_url(path)
    where = f"from {origin}" if origin else "from the internet (it is in your Downloads folder)"
    return (f"This file came {where}. Files from the internet can harm your computer "
            "or steal your information. Only continue if you trust where it came from.")


# --- Menu entries --------------------------------------------------------

def _desktop_quote(arg):
    # Desktop Entry spec: quote each argument, escape " ` $ \ inside quotes,
    # then escape backslashes again because Exec is a string value.
    if re.fullmatch(r"[A-Za-z0-9_./:=+,@%-]+", arg) and "%" not in arg:
        return arg
    inner = re.sub(r'(["`$\\])', r"\\\1", arg)
    return '"' + inner.replace("\\", "\\\\") + '"'


def exec_line(args):
    return " ".join(_desktop_quote(a) for a in args)


def write_menu_entry(entry_id, name, args, icon=None, comment=None,
                     categories="Utility;", extra=None):
    """Write ~/.local/share/applications/<entry_id>.desktop and return its path."""
    ensure_dirs()
    path = os.path.join(APPS_MENU, entry_id + ".desktop")
    lines = ["[Desktop Entry]", "Type=Application", f"Name={name}",
             f"Exec={exec_line(args)}", f"Categories={categories}",
             "X-Ajar-Installed=true"]
    if icon:
        lines.append(f"Icon={icon}")
    if comment:
        lines.append(f"Comment={comment}")
    for k, v in (extra or {}).items():
        lines.append(f"{k}={v}")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    refresh_menu()
    return path


def refresh_menu():
    for cmd in (["update-desktop-database", "-q", APPS_MENU], ["kbuildsycoca6", "--noincremental"]):
        if shutil.which(cmd[0]):
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def read_desktop(path):
    """Minimal parser for the [Desktop Entry] group."""
    out = {}
    group = None
    try:
        with open(path, errors="replace") as f:
            for line in f:
                line = line.rstrip("\n")
                if line.startswith("["):
                    group = line.strip("[]")
                    continue
                if group == "Desktop Entry" and "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    out.setdefault(k.strip(), v.strip())
    except OSError:
        pass
    return out


def _unescape_string(value):
    """Undo the string-level escapes of a desktop file value."""
    out, i = [], 0
    while i < len(value):
        c = value[i]
        if c == "\\" and i + 1 < len(value):
            n = value[i + 1]
            out.append({"s": " ", "n": "\n", "t": "\t", "r": "\r", "\\": "\\"}.get(n, "\\" + n))
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def tokenize_exec(exec_value):
    """Split an Exec value the way the Desktop Entry spec says: arguments are
    separated by spaces; inside double quotes a backslash escapes " ` $ and
    backslash.  Outside quotes, a backslash before a space keeps the space
    (written by some programs, e.g. Wine), other backslashes are literal."""
    value = _unescape_string(exec_value)
    args, cur, i, quoted, have = [], [], 0, False, False
    while i < len(value):
        c = value[i]
        if quoted:
            if c == "\\" and i + 1 < len(value) and value[i + 1] in '"`$\\':
                cur.append(value[i + 1]); i += 2; continue
            if c == '"':
                quoted = False; i += 1; continue
            cur.append(c); i += 1; continue
        if c == '"':
            quoted, have = True, True; i += 1; continue
        if c == "\\" and i + 1 < len(value) and value[i + 1] == " ":
            cur.append(" "); have = True; i += 2; continue
        if c in " \t":
            if cur or have:
                args.append("".join(cur))
            cur, have = [], False
            i += 1
            continue
        cur.append(c); have = True; i += 1
    if cur or have:
        args.append("".join(cur))
    return args


def split_exec(exec_value):
    """Arguments of an Exec value, without field codes such as %f."""
    return [p for p in tokenize_exec(exec_value) if not re.fullmatch(r"%[fFuUdDnNickvm]", p)]


def exec_with_file(exec_value, path):
    args = []
    parts = tokenize_exec(exec_value)
    used = False
    for p in parts:
        if p in ("%f", "%F", "%u", "%U"):
            args.append(path)
            used = True
        elif re.fullmatch(r"%[dDnNickvm]", p):
            continue
        else:
            args.append(p.replace("%%", "%"))
    if not used:
        args.append(path)
    return args


# --- Installed apps --------------------------------------------------------

def load_registry():
    return _load_json(REGISTRY, [])


def save_registry(items):
    _save_json(REGISTRY, items)


def add_to_registry(item):
    items = [i for i in load_registry() if i.get("id") != item["id"]]
    item.setdefault("time", int(time.time()))
    items.append(item)
    save_registry(items)


def remove_from_registry(item_id):
    save_registry([i for i in load_registry() if i.get("id") != item_id])


def unique_id(prefix, name):
    base = f"{prefix}-{slugify(name)}"
    taken = {i.get("id") for i in load_registry()}
    if base not in taken:
        return base
    n = 2
    while f"{base}-{n}" in taken:
        n += 1
    return f"{base}-{n}"


def terminal_command(workdir, argv):
    """A command that runs argv in a terminal window on whichever desktop is
    in use (phase 4: not every desktop has Konsole), keeping the window open
    afterwards so the output can be read."""
    import shlex
    import shutil
    held = ["sh", "-c", 'cd "$1" && shift && "$@"; echo; printf "Press Enter to close. "; read _', "sh", workdir, *argv]
    for exe, prefix in (("konsole", ["--hold", "--workdir", workdir, "-e"]),
                        ("ptyxis", ["--"]), ("gnome-terminal", ["--"]), ("kgx", ["--"]),
                        ("cosmic-term", ["-e"]), ("xfce4-terminal", ["-x"]), ("mate-terminal", ["-x"]),
                        ("tilix", ["-e"]), ("qterminal", ["-e"]), ("lxterminal", ["-e"]),
                        ("terminology", ["-e"]), ("alacritty", ["-e"]), ("foot", []),
                        ("xterm", ["-e"])):
        if shutil.which(exe):
            if exe == "konsole":
                return [exe, *prefix, *argv]
            if exe in ("lxterminal", "terminology", "qterminal"):
                return [exe, *prefix, " ".join(shlex.quote(a) for a in held)]
            return [exe, *prefix, *held]
    return held
