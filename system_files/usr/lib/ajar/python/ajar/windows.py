"""ajar-windows: run and install Windows programs (.exe, .msi, .bat, .lnk).

Each app gets its own Wine prefix and runs inside a bubblewrap sandbox
that hides the user's home folder, other drives and the session bus.
The user can allow access to their personal folders per app.
"""
import argparse
import glob
import json
import os
import re
import shutil
import struct
import subprocess
import time

from . import common, ui

WIN_DIR = os.path.join(common.DATA, "windows")
PERSONAL = ["Documents", "Downloads", "Pictures", "Music", "Videos", "Desktop"]
INSTALLER_WORDS = re.compile(r"setup|install|installer|unins", re.I)
INSTALLER_MARKERS = [b"Inno Setup", b"Nullsoft", b"NullsoftInst", b"InstallShield",
                     b"WiseMain", b"7zS.sfx", b"Squirrel", b"InstallAware"]
UMU = shutil.which("umu-run") or "/usr/bin/umu-run"


# --- Inspecting Windows files ----------------------------------------------

def pe_info(path):
    info = {"arch": None, "dotnet": False, "product": None, "company": None,
            "description": None, "version": None}
    try:
        import pefile
        pe = pefile.PE(path, fast_load=True)
        info["arch"] = {0x14c: "32-bit", 0x8664: "64-bit", 0xaa64: "ARM64"}.get(
            pe.FILE_HEADER.Machine, "unknown")
        pe.parse_data_directories(directories=[
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"],
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_COM_DESCRIPTOR"]])
        info["dotnet"] = hasattr(pe, "DIRECTORY_ENTRY_COM_DESCRIPTOR")
        for fileinfo in getattr(pe, "FileInfo", []) or []:
            for entry in fileinfo:
                for table in getattr(entry, "StringTable", []) or []:
                    for k, v in table.entries.items():
                        key, val = k.decode(errors="ignore"), v.decode(errors="ignore").strip()
                        if key == "ProductName" and val:
                            info["product"] = val
                        elif key == "CompanyName" and val:
                            info["company"] = val
                        elif key == "FileDescription" and val:
                            info["description"] = val
                        elif key in ("ProductVersion", "FileVersion") and val and not info["version"]:
                            info["version"] = val
        pe.close()
    except Exception:  # not a PE file or pefile missing: fall back to the header
        try:
            with open(path, "rb") as f:
                head = f.read(4096)
            if head[:2] == b"MZ":
                off = struct.unpack_from("<I", head, 0x3C)[0]
                if off + 6 <= len(head) and head[off:off + 4] == b"PE\0\0":
                    machine = struct.unpack_from("<H", head, off + 4)[0]
                    info["arch"] = {0x14c: "32-bit", 0x8664: "64-bit"}.get(machine, "unknown")
        except OSError:
            pass
    return info


def looks_like_installer(path, info):
    if path.lower().endswith(".msi"):
        return True
    text = " ".join(filter(None, [os.path.basename(path), info.get("description"), info.get("product")]))
    if INSTALLER_WORDS.search(text):
        return True
    try:
        with open(path, "rb") as f:
            blob = f.read(8 << 20)
        return any(m in blob for m in INSTALLER_MARKERS)
    except OSError:
        return False


def parse_lnk_target(path):
    """Return the local path stored in a Windows .lnk file, or None."""
    try:
        with open(path, "rb") as f:
            data = f.read(1 << 16)
        if len(data) < 0x4C or struct.unpack_from("<I", data, 0)[0] != 0x4C:
            return None
        flags = struct.unpack_from("<I", data, 0x14)[0]
        pos = 0x4C
        if flags & 0x01:  # HasLinkTargetIDList
            pos += 2 + struct.unpack_from("<H", data, pos)[0]
        if flags & 0x02:  # HasLinkInfo
            start = pos
            header_size = struct.unpack_from("<I", data, start + 4)[0]
            base_off = struct.unpack_from("<I", data, start + 16)[0]
            if header_size >= 0x24:
                uoff = struct.unpack_from("<I", data, start + 28)[0]
                end = data.find(b"\0\0", start + uoff)
                return data[start + uoff:end + 1].decode("utf-16-le", errors="ignore")
            end = data.find(b"\0", start + base_off)
            return data[start + base_off:end].decode("cp1252", errors="ignore")
    except (OSError, struct.error):
        return None
    return None


# --- App records -------------------------------------------------------------

def app_dir(slug):
    return os.path.join(WIN_DIR, slug)


def load_app(slug):
    try:
        with open(os.path.join(app_dir(slug), "app.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def save_app(app):
    d = app_dir(app["slug"])
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "app.json"), "w") as f:
        json.dump(app, f, indent=1)


def all_apps():
    out = []
    for p in sorted(glob.glob(os.path.join(WIN_DIR, "*", "app.json"))):
        try:
            with open(p) as f:
                out.append(json.load(f))
        except (OSError, ValueError):
            pass
    return out


def find_app_for_source(path):
    real = os.path.realpath(path)
    for app in all_apps():
        if app.get("source") == real:
            return app
    return None


def new_slug(name):
    base = common.slugify(name, "windows-app")
    slug, n = base, 2
    while os.path.exists(app_dir(slug)):
        slug = f"{base}-{n}"
        n += 1
    return slug


# --- Sandbox -------------------------------------------------------------------

def _real(p):
    return os.path.realpath(p)


def sandbox_args(app, extra_ro=()):
    d = app_dir(app["slug"])
    home = os.path.join(d, "home")
    tmp = os.path.join(d, "tmp")
    for sub in (home, tmp, os.path.join(home, ".cache"), os.path.join(home, ".config"),
                os.path.join(home, ".local/share")):
        os.makedirs(sub, exist_ok=True)
    runtime = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    args = ["bwrap", "--die-with-parent", "--new-session",
            "--ro-bind", "/", "/", "--dev-bind", "/dev", "/dev", "--proc", "/proc"]
    hidden = set()
    for p in ("/home", "/var/home", "/root", "/var/roothome", "/mnt", "/var/mnt",
              "/media", "/run/media", "/srv", "/var/srv"):
        rp = _real(p)
        if os.path.isdir(rp) and rp not in hidden:
            hidden.add(rp)
            args += ["--tmpfs", rp]
    args += ["--tmpfs", runtime, "--bind", d, d, "--bind", tmp, "/tmp"]
    if os.path.isdir("/tmp/.X11-unix"):
        args += ["--ro-bind", "/tmp/.X11-unix", "/tmp/.X11-unix"]
    sockets = [os.environ.get("XAUTHORITY", ""), os.path.join(runtime, os.environ.get("WAYLAND_DISPLAY", "wayland-0")),
               os.path.join(runtime, "pulse"), os.path.join(runtime, "pipewire-0")]
    for s in sockets:
        if s and os.path.exists(s):
            args += ["--ro-bind", s, s]
    if app.get("allow_files"):
        for name in PERSONAL:
            p = os.path.join(common.HOME, name)
            if os.path.isdir(p):
                args += ["--bind", p, p]
    for p in extra_ro:
        if p and os.path.exists(p):
            args += ["--ro-bind", p, p]
    env = {
        "HOME": home,
        "WINEPREFIX": os.path.join(d, "prefix"),
        "XDG_CONFIG_HOME": os.path.join(home, ".config"),
        "XDG_DATA_HOME": os.path.join(home, ".local/share"),
        "XDG_CACHE_HOME": os.path.join(home, ".cache"),
        "WINEDEBUG": os.environ.get("WINEDEBUG", "err+all,fixme-all"),
        # No Wine crash dialog: Ajar shows its own help when a program fails
        "WINEDLLOVERRIDES": "winedbg.exe=d",
    }
    for k, v in env.items():
        args += ["--setenv", k, v]
    args += ["--unsetenv", "DBUS_SESSION_BUS_ADDRESS", "--unsetenv", "SSH_AUTH_SOCK"]
    if app.get("arch") == "32-bit" and not app.get("game"):
        args += ["--setenv", "WINEARCH", "win64"]
    return args


def wine_user_dir(app):
    users = glob.glob(os.path.join(app_dir(app["slug"]), "prefix/drive_c/users/*"))
    users = [u for u in users if os.path.basename(u) not in ("Public", "public")]
    return users[0] if users else None


def link_personal_folders(app):
    """When the user allowed it, make the app's Documents etc. point at the
    real folders (which are mounted into the sandbox)."""
    udir = wine_user_dir(app)
    if not udir:
        return
    for name in PERSONAL:
        target = os.path.join(common.HOME, name)
        link = os.path.join(udir, name)
        if not app.get("allow_files"):
            if os.path.islink(link) and os.path.realpath(link).startswith(common.HOME + os.sep) \
                    and not os.path.realpath(link).startswith(app_dir(app["slug"])):
                os.unlink(link)
                os.makedirs(link, exist_ok=True)
            continue
        if not os.path.isdir(target):
            continue
        if os.path.islink(link):
            os.unlink(link)
        elif os.path.isdir(link):
            try:
                os.rmdir(link)
            except OSError:
                continue  # not empty: keep the app's own files
        os.symlink(target, link)


def prepare_prefix(app):
    prefix = os.path.join(app_dir(app["slug"]), "prefix")
    if os.path.exists(os.path.join(prefix, "system.reg")):
        return True
    cmd = sandbox_args(app) + ["wineboot", "--init"]
    rc, out = ui.run_with_progress(
        "windows-prepare", "Getting ready",
        f"Preparing a private space for {app['name']}. This takes a minute the first time.",
        cmd)
    subprocess.run(sandbox_args(app) + ["wineserver", "-w"])
    ok = os.path.exists(os.path.join(prefix, "system.reg"))
    if not ok:
        ui.message("windows-prepare-failed", "Couldn't prepare Wine",
                   "Ajar couldn't set up Wine for this app.", details=out[-4000:], level="error")
    return ok


# --- Running ---------------------------------------------------------------------

def proton_ready():
    paths = glob.glob(os.path.join(common.HOME, ".local/share/Steam/compatibilitytools.d/UMU-Proton*")) + \
        glob.glob(os.path.join(common.HOME, ".local/share/umu/steamrt*"))
    return bool(paths)


def wine_command(app, target, kind):
    if kind == "msi":
        return ["wine", "msiexec", "/i", target]
    if kind == "bat":
        return ["wine", "cmd", "/c", target]
    if kind == "lnk":
        return ["wine", "start", "/wait", "/unix", target]
    if kind == "winpath":
        return ["wine", "start", "/wait", target]
    return ["wine", target]


def run_game(app, target):
    """Games use Proton through umu-launcher. Proton brings DXVK and
    VKD3D-Proton.  umu runs the game in the Steam Linux Runtime container;
    we ask it not to share the real home folder."""
    if not proton_ready():
        ok, _ = ui.ask("proton-download", "Download Proton?",
                       "Games run best with Proton, which is not included in Ajar. "
                       "It is a one-time download of about 1 GB from its official "
                       "sources (Open Wine Components and Valve's Steam Runtime).",
                       yes="Download and run", no="Cancel")
        if not ok:
            return None, "", 0
    d = app_dir(app["slug"])
    env = dict(os.environ)
    env.update({
        "WINEPREFIX": os.path.join(d, "prefix"),
        "GAMEID": app.get("gameid", "umu-default"),
        "PROTONPATH": app.get("protonpath", "UMU-Proton"),
        "PRESSURE_VESSEL_SHARE_HOME": "1" if app.get("allow_files") else "0",
        "PRESSURE_VESSEL_HOME": os.path.join(d, "home"),
        "UMU_LOG": "1",
        "PRESSURE_VESSEL_VERBOSE": "1",
    })
    # Without the real home folder, the game's container only sees what is
    # listed here: Proton, the runtime, this app's own folder and the
    # folder the game is in.
    shared = [os.path.join(common.HOME, ".local/share/umu"),
              os.path.join(common.HOME, ".local/share/Steam/compatibilitytools.d"),
              d, os.path.dirname(os.path.abspath(target))]
    # (Proton and the runtime may not be downloaded yet; umu fetches them
    # after this, so list the folders whether or not they exist now.)
    if not app.get("allow_files"):
        env["PRESSURE_VESSEL_FILESYSTEMS_RW"] = ":".join(shared)
    os.makedirs(os.path.join(d, "home"), exist_ok=True)
    start = time.time()
    proc = subprocess.run([UMU, target], env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, errors="replace")
    with open(os.path.join(d, "last-run.log"), "w") as f:
        f.write(proc.stdout)
    ui.log_event("windows-run", "windows-run", slug=app["slug"], mode="proton",
                 rc=proc.returncode, seconds=round(time.time() - start, 1))
    return proc.returncode, proc.stdout, time.time() - start


def run_in_sandbox(app, target, kind, extra_ro=()):
    if app.get("game") and kind in ("exe", "winpath"):
        return run_game(app, target)
    cmd = sandbox_args(app, extra_ro) + wine_command(app, target, kind)
    start = time.time()
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors="replace")
    subprocess.run(sandbox_args(app, extra_ro) + ["wineserver", "-w"])
    seconds = time.time() - start
    log_path = os.path.join(app_dir(app["slug"]), "last-run.log")
    with open(log_path, "w") as f:
        f.write(proc.stdout)
    ui.log_event("windows-run", "windows-run", slug=app["slug"], kind=kind,
                 rc=proc.returncode, seconds=round(seconds, 1))
    return proc.returncode, proc.stdout, seconds


FAIL_PATTERNS = re.compile(r"Unhandled exception|could not load|err:module:import_dll|"
                           r"Bad EXE format|is not a valid|starting .* failed", re.I)


def looks_failed(rc, output, seconds):
    if rc is None:
        return False
    return (rc != 0 and seconds < 20) or bool(FAIL_PATTERNS.search(output or ""))


def offer_alternatives(app, output):
    name = app["name"]
    choice = ui.choose(
        "windows-failed", f"{name} didn't start",
        f"{name} didn't start with Wine. Not every Windows program works on Linux. "
        "You can look for a Linux version, use a web version, or run Windows itself "
        "in a virtual machine with your own Windows licence.",
        [("linux", "Look for a Linux version"), ("web", "Look for a web version"),
         ("vm", "Use a Windows virtual machine")],
        details=(output or "")[-4000:])
    if choice == "linux":
        subprocess.Popen(["ajar-apps", "--search", name], start_new_session=True)
    elif choice == "web":
        from urllib.parse import quote_plus
        ui.open_url("https://duckduckgo.com/?q=" + quote_plus(f"{name} online web app"))
    elif choice == "vm":
        sub = ui.choose(
            "windows-vm", "Windows in a virtual machine",
            "A virtual machine runs a full copy of Windows in a window. You need your own "
            "Windows licence. Ajar can install GNOME Boxes from Flathub to run it, and open "
            "Microsoft's official page to download Windows.",
            [("boxes", "Install GNOME Boxes"), ("download", "Open Microsoft's download page")])
        if sub == "boxes":
            ui.run_with_progress("install-boxes", "Installing GNOME Boxes",
                                 "Downloading GNOME Boxes from Flathub.",
                                 ["flatpak", "install", "--user", "-y", "--noninteractive",
                                  "flathub", "org.gnome.Boxes"])
        elif sub == "download":
            ui.open_url("https://www.microsoft.com/software-download/windows11")
    return choice


# --- Menu entries ------------------------------------------------------------------

def extract_exe_icon(exe, dest_png):
    tmp = dest_png + ".d"
    os.makedirs(tmp, exist_ok=True)
    try:
        subprocess.run(["wrestool", "-x", "-t", "14", "-o", tmp, exe],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        icos = glob.glob(os.path.join(tmp, "*.ico"))
        if not icos:
            return None
        subprocess.run(["icotool", "-x", "-o", tmp, icos[0]],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        pngs = glob.glob(os.path.join(tmp, "*.png"))
        if not pngs:
            return None
        best = max(pngs, key=lambda p: (int((re.search(r"_(\d+)x\d+x(\d+)", p) or [0, 0, 0])[1] or 0),
                                         int((re.search(r"_(\d+)x\d+x(\d+)", p) or [0, 0, 0])[2] or 0)))
        shutil.copy(best, dest_png)
        return dest_png
    except (OSError, subprocess.SubprocessError, ValueError, TypeError):
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def harvest_menu_entries(app):
    """Turn the shortcuts a Windows installer created into Ajar menu entries."""
    home = os.path.join(app_dir(app["slug"]), "home")
    wine_apps = os.path.join(home, ".local/share/applications/wine")
    entries = app.setdefault("entries", [])
    known = {e["source"] for e in entries}
    for path in sorted(glob.glob(os.path.join(wine_apps, "**", "*.desktop"), recursive=True)):
        if path in known:
            continue
        de = common.read_desktop(path)
        if de.get("NoDisplay", "").lower() == "true":
            continue
        name = de.get("Name") or os.path.splitext(os.path.basename(path))[0]
        if re.search(r"^uninstall|uninstall$|^remove ", name, re.I):
            continue
        # The shortcut (.lnk) the installer made sits at the same place in the
        # Start menu folder as this file does in wine's applications folder.
        rel = os.path.relpath(path, wine_apps)
        rel = rel.split(os.sep, 1)[1] if rel.startswith("Programs" + os.sep) else rel
        lnk_rel = os.path.splitext(rel)[0] + ".lnk"
        prefix = os.path.join(app_dir(app["slug"]), "prefix", "drive_c")
        lnk = None
        for start in glob.glob(os.path.join(prefix, "ProgramData/Microsoft/Windows/Start Menu/Programs")) + \
                glob.glob(os.path.join(prefix, "users/*/AppData/Roaming/Microsoft/Windows/Start Menu/Programs")) + \
                glob.glob(os.path.join(prefix, "users/*/Desktop")) + glob.glob(os.path.join(prefix, "users/Public/Desktop")):
            cand = os.path.join(start, lnk_rel)
            if os.path.exists(cand):
                lnk = cand
                break
        if lnk:
            win_args = ["unix-lnk", lnk]
        else:
            exec_args = common.split_exec(de.get("Exec", ""))
            try:
                wine_i = next(i for i, a in enumerate(exec_args) if os.path.basename(a) in ("wine", "wine64"))
            except StopIteration:
                continue
            win_args = exec_args[wine_i + 1:]
            if not win_args:
                continue
        idx = len(entries)
        icon = None
        src_icon = de.get("Icon", "")
        candidates = glob.glob(os.path.join(home, ".local/share/icons/hicolor/*/apps", src_icon + ".png"))
        if os.path.isabs(src_icon) and os.path.exists(src_icon):
            candidates.append(src_icon)
        if candidates:
            def size(p):
                m = re.search(r"/(\d+)x\d+/", p)
                return int(m.group(1)) if m else 0
            icon = os.path.join(common.ICONS, f"win-{app['slug']}-{idx}.png")
            common.ensure_dirs()
            shutil.copy(max(candidates, key=size), icon)
        entry_id = f"ajar-win-{app['slug']}-{idx}"
        desktop = common.write_menu_entry(
            entry_id, name, ["ajar-windows", "--app", app["slug"], "--entry", str(idx)],
            icon=icon or "wine", comment=f"Windows app ({app['name']})",
            categories="Wine;X-Ajar-Windows;")
        entries.append({"source": path, "name": name, "args": win_args,
                        "desktop": desktop, "icon": icon})
    save_app(app)
    return entries


def add_portable_entry(app):
    icon = extract_exe_icon(app["source"], os.path.join(common.ICONS, f"win-{app['slug']}.png"))
    desktop = common.write_menu_entry(
        f"ajar-win-{app['slug']}", app["name"], ["ajar-windows", "--app", app["slug"]],
        icon=icon or "wine", comment="Windows app", categories="Wine;X-Ajar-Windows;")
    app.setdefault("entries", []).append({"source": app["source"], "name": app["name"],
                                          "args": None, "desktop": desktop, "icon": icon})
    save_app(app)


def register(app):
    common.add_to_registry({
        "id": f"windows-{app['slug']}", "name": app["name"], "kind": "windows",
        "slug": app["slug"], "desktop_files": [e["desktop"] for e in app.get("entries", [])],
        "source_file": app.get("source"), "version": app.get("version")})


# --- Commands ------------------------------------------------------------------

def kind_of(path):
    low = path.lower()
    if low.endswith(".msi"):
        return "msi"
    if low.endswith((".bat", ".cmd")):
        return "bat"
    if low.endswith(".lnk"):
        return "lnk"
    return "exe"


def open_file(path):
    path = os.path.realpath(path)
    if not os.path.exists(path):
        ui.message("windows-missing", "File not found", f"{path} doesn't exist.", level="error")
        return 1
    kind = kind_of(path)

    if kind == "lnk":
        owner = next((a for a in all_apps() if path.startswith(app_dir(a["slug"]) + os.sep)), None)
        if owner:
            run_in_sandbox(owner, path, "lnk")
            return 0
        target = parse_lnk_target(path) or "an unknown place"
        ui.message("windows-lnk", "This is a Windows shortcut",
                   f"This shortcut points to {target} on a Windows computer. That program "
                   "isn't installed here. If you have its installer, open the installer "
                   "to install it in Ajar.", level="info")
        return 0

    info = pe_info(path) if kind == "exe" else {"arch": None}
    existing = find_app_for_source(path)
    if existing and existing.get("kind") == "portable" and existing.get("sha256") == common.sha256(path):
        return run_app(existing["slug"])

    installer = kind == "msi" or (kind == "exe" and looks_like_installer(path, info))
    name = info.get("product") or info.get("description") or \
        os.path.splitext(os.path.basename(path))[0]
    name = re.sub(r"\s+(setup|installer)$", "", name, flags=re.I).strip() or name
    downloaded = common.needs_warning(path)
    what = "installer" if installer else ("batch file" if kind == "bat" else "program")
    bits = f" ({info['arch']})" if info.get("arch") in ("32-bit", "64-bit") else ""
    text = ""
    if downloaded:
        text += common.warning_text(path) + "\n\n"
    text += (f"{name} is a Windows {what}{bits}. Ajar will run it with Wine in its own private "
             "space, which can't see your personal files unless you allow it.")
    details = "\n".join(filter(None, [
        f"File: {path}",
        f"Publisher: {info['company']}" if info.get("company") else "Publisher: not stated",
        f"Version: {info['version']}" if info.get("version") else None,
        "Uses .NET (handled by Wine Mono)" if info.get("dotnet") else None,
        f"Downloaded from: {common.origin_url(path)}" if common.origin_url(path) else None,
        f"SHA-256: {common.sha256(path)}"]))
    checks = [("allow_files", "Let it see my Documents, Downloads, Pictures, Music and Videos", False)]
    if not installer and kind == "exe":
        checks.append(("add_menu", "Add it to the app menu", True))
    if kind == "exe":
        checks.append(("game", "It's a game (use Proton for better graphics)", False))
    ok, opts = ui.ask("windows-first-run", f"Open {name}?", text, details=details,
                      yes="Install" if installer else "Run", no="Cancel",
                      checkboxes=checks, warning=downloaded)
    if not ok:
        return 1
    if downloaded:
        common.mark_trusted(path)

    slug = existing["slug"] if existing else new_slug(name)
    app = existing or {"slug": slug}
    app.update({"name": name, "source": path, "sha256": common.sha256(path),
                "kind": "installer" if installer else ("portable" if kind == "exe" else kind),
                "arch": info.get("arch"), "version": info.get("version"),
                "allow_files": bool(opts.get("allow_files")), "game": bool(opts.get("game")),
                "created": app.get("created", int(time.time()))})
    save_app(app)
    if not app["game"] and not prepare_prefix(app):
        return 1
    link_personal_folders(app)
    rc, out, secs = run_in_sandbox(app, path, kind, extra_ro=[os.path.dirname(path)])
    if rc is None:
        return 1
    if installer:
        entries = harvest_menu_entries(app)
        if looks_failed(rc, out, secs) and not entries:
            offer_alternatives(app, out)
        elif entries:
            ui.message("windows-installed", f"{name} is installed",
                       f"{name} is in your app menu: " + ", ".join(e["name"] for e in entries) + ".")
    else:
        if opts.get("add_menu"):
            add_portable_entry(app)
        if looks_failed(rc, out, secs):
            offer_alternatives(app, out)
    register(app)
    return 0


def run_app(slug, entry=None):
    app = load_app(slug)
    if not app:
        ui.message("windows-missing-app", "App not found",
                   "This Windows app isn't installed any more.", level="error")
        return 1
    if entry is not None:
        try:
            e = app["entries"][int(entry)]
        except (IndexError, ValueError, KeyError):
            return 1
        if e.get("args"):
            if e["args"][0] == "unix-lnk":
                rc, out, secs = run_in_sandbox(app, e["args"][1], "lnk")
            else:
                rc, out, secs = run_in_sandbox(app, e["args"][-1], "winpath")
            if looks_failed(rc, out, secs):
                offer_alternatives(app, out)
            return 0
    src = app.get("source")
    if not src or not os.path.exists(src):
        ui.message("windows-moved", "Program not found",
                   f"Ajar can't find {app['name']} at {src}. It may have been moved or deleted.",
                   level="error")
        return 1
    rc, out, secs = run_in_sandbox(app, src, kind_of(src), extra_ro=[os.path.dirname(src)])
    if looks_failed(rc, out, secs):
        offer_alternatives(app, out)
    return 0


def remove_app(slug, assume_yes=False):
    app = load_app(slug)
    if not app:
        return 1
    if not assume_yes:
        ok, _ = ui.ask("windows-remove", f"Remove {app['name']}?",
                       f"This deletes {app['name']} and its private Wine space, including any "
                       "settings or files it saved there. Your personal files are not touched.",
                       yes="Remove", no="Cancel", warning=True)
        if not ok:
            return 1
    for e in app.get("entries", []):
        for p in (e.get("desktop"), e.get("icon")):
            if p and os.path.exists(p):
                os.unlink(p)
    subprocess.run(sandbox_args(app) + ["wineserver", "-k"], stderr=subprocess.DEVNULL)
    shutil.rmtree(app_dir(slug), ignore_errors=True)
    common.remove_from_registry(f"windows-{slug}")
    common.refresh_menu()
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="ajar-windows", description="Run Windows programs with Wine.")
    p.add_argument("file", nargs="?")
    p.add_argument("--app")
    p.add_argument("--entry")
    p.add_argument("--remove")
    p.add_argument("--yes", action="store_true")
    p.add_argument("--list", action="store_true")
    a = p.parse_args(argv)
    os.makedirs(WIN_DIR, exist_ok=True)
    if a.list:
        print(json.dumps(all_apps(), indent=1))
        return 0
    if a.remove:
        return remove_app(a.remove, a.yes)
    if a.app:
        return run_app(a.app, a.entry)
    if a.file:
        return open_file(a.file)
    p.print_help()
    return 2
