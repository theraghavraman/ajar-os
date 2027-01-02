"""ajar-install: the Universal Installer.

Opens .deb, .rpm, Arch (.pkg.tar.*), .xbps, Alpine and Android .apk,
.AppImage, .flatpak, .flatpakref, .snap, .run, .sh and .tar.* files.
Distro packages go into the matching Distrobox box and their apps are
added to the normal menu.  Before anything is installed the user sees the
source, the signature (if any) and what will be added.
"""
import argparse
import configparser
import glob
import os
import re
import shlex
import shutil
import struct
import subprocess
import tempfile

from . import boxes, common, ui

TAR_RE = re.compile(r"\.(tar\.(gz|bz2|xz|zst|lz|lzma|Z)|tgz|tbz2?|txz|tzst|tar)$", re.I)
ARCH_RE = re.compile(r"\.pkg\.tar(\.(zst|xz|gz|bz2))?$", re.I)
CACHE = os.path.join(common.HOME, ".cache/ajar/packages")


def detect(path):
    low = os.path.basename(path).lower()
    try:
        with open(path, "rb") as f:
            head = f.read(64)
    except OSError:
        head = b""
    if low.endswith(".deb") or head.startswith(b"!<arch>\ndebian"):
        return "deb"
    if head[:4] == b"\xed\xab\xee\xdb" or low.endswith(".rpm"):
        return "rpm"
    if ARCH_RE.search(low):
        return "arch"
    if low.endswith(".xbps"):
        return "xbps"
    if low.endswith(".apk"):
        if head[:2] == b"PK":
            return "android"
        return "alpine"
    if low.endswith(".appimage") or (head[:4] == b"\x7fELF" and head[8:11] == b"AI\x02"):
        return "appimage"
    if low.endswith(".flatpakref"):
        return "flatpakref"
    if low.endswith((".flatpak", ".xdgapp")):
        return "flatpak"
    if low.endswith(".snap"):
        return "snap"
    if low.endswith(".run"):
        return "run"
    if low.endswith(".sh"):
        return "sh"
    if TAR_RE.search(low):
        return "tar"
    return None


# --- Reading package metadata --------------------------------------------------

def _out(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, errors="replace",
                              timeout=120).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _tar_member(path, member):
    return _out(["tar", "-xOf", path, member])


def _tar_list(path):
    return [l for l in _out(["tar", "-tf", path]).splitlines() if l]


def _size_field(value):
    """A package's size field as a number; digit grouping (12,345 or 12 345)
    is allowed, anything else unreadable counts as 0 (unknown)."""
    text = re.sub(r"[\s,.'_]", "", str(value or ""))
    return int(text) if text.isdigit() else 0


def deb_info(path):
    raw = _out(["dpkg-deb", "-f", path])
    fields = {}
    key = None
    for line in raw.splitlines():
        if line.startswith((" ", "\t")) and key:
            fields[key] += "\n" + line.strip()
        elif ":" in line:
            key, v = line.split(":", 1)
            fields[key.strip()] = v.strip()
    files = [l.split()[-1].lstrip(".") for l in _out(["dpkg-deb", "-c", path]).splitlines() if l]
    members = _out(["ar", "t", path]).split()
    signed = any(m.startswith("_gpg") for m in members)
    family = "ubuntu"
    hint = (fields.get("Version", "") + fields.get("Maintainer", "")).lower()
    if "+deb" in hint or "~deb" in hint or "debian.org" in hint:
        family = "debian"
    return {
        "name": fields.get("Package", os.path.basename(path)),
        "version": fields.get("Version"),
        "summary": (fields.get("Description", "").splitlines() or [""])[0],
        "depends": fields.get("Depends", ""),
        "size": _size_field(fields.get("Installed-Size")) * 1024,
        "files": [f for f in files if f and not f.endswith("/")],
        "signature": "Signed with debsigs" if signed else
                     "Not signed (normal for single .deb files; apt only checks signatures of repositories)",
        "family": family,
    }


def rpm_info(path):
    q = _out(["rpm", "-qp", "--nosignature", "--qf",
              "%{NAME}\n%{VERSION}-%{RELEASE}\n%{SUMMARY}\n%{SIZE}\n%{VENDOR} %{DISTRIBUTION}\n", path]).splitlines()
    q += [""] * (5 - len(q))
    deps = _out(["rpm", "-qpR", "--nosignature", path]).split("\n")
    deps = [d for d in deps if d and not d.startswith(("rpmlib(", "/"))]
    files = _out(["rpm", "-qpl", "--nosignature", path]).split()
    sig = _out(["rpm", "-qp", "--qf", "%{SIGPGP:pgpsig}%{RSAHEADER:pgpsig}\n", path]).strip()
    sig = sig.replace("(none)", "").strip()
    family = "opensuse" if "suse" in q[4].lower() else "fedora"
    return {"name": q[0], "version": q[1], "summary": q[2],
            "size": int(q[3]) if q[3].isdigit() else 0,
            "depends": ", ".join(deps[:30]), "files": files,
            "signature": f"Signed: {sig}" if sig else "Not signed", "family": family}


def pkginfo_fields(text):
    out = {}
    for line in text.splitlines():
        if " = " in line and not line.startswith("#"):
            k, v = line.split(" = ", 1)
            out.setdefault(k.strip(), []).append(v.strip())
    return out


def arch_info(path):
    f = pkginfo_fields(_tar_member(path, ".PKGINFO"))
    get = lambda k: (f.get(k) or [""])[0]
    files = [m for m in _tar_list(path) if not m.startswith(".") and not m.endswith("/")]
    sig = path + ".sig"
    return {"name": get("pkgname") or os.path.basename(path), "version": get("pkgver"),
            "summary": get("pkgdesc"), "size": _size_field(get("size")),
            "depends": ", ".join(f.get("depend", [])), "files": files,
            "signature": "Has a separate signature file (.sig), checked by pacman" if os.path.exists(sig)
                         else "Not signed (no .sig file next to it)",
            "family": "arch"}


def alpine_info(path):
    with open(path, "rb") as fh:
        magic = fh.read(4)
    if magic[:3] == b"ADB":
        return {"name": os.path.basename(path), "version": None,
                "summary": "Alpine package (apk version 3 format)", "size": 0, "depends": "",
                "files": [], "signature": "Checked by apk if signed", "family": "alpine"}
    f = pkginfo_fields(_out(["tar", "-xzOf", path, ".PKGINFO"]))
    get = lambda k: (f.get(k) or [""])[0]
    members = _out(["tar", "-tzf", path]).split()
    signed = any(m.startswith(".SIGN.") for m in members)
    return {"name": get("pkgname") or os.path.basename(path), "version": get("pkgver"),
            "summary": get("pkgdesc"), "size": _size_field(get("size")),
            "depends": ", ".join(f.get("depend", [])),
            "files": [m for m in members if not m.startswith(".") and not m.endswith("/")],
            "signature": "Signed (apk checks the key)" if signed else "Not signed",
            "family": "alpine"}


def xbps_info(path):
    plist = _tar_member(path, "./props.plist") or _tar_member(path, "props.plist")

    def key(k):
        m = re.search(rf"<key>{k}</key>\s*<string>([^<]*)</string>", plist)
        return m.group(1) if m else ""
    deps = re.findall(r"<key>run_depends</key>\s*<array>(.*?)</array>", plist, re.S)
    deps = re.findall(r"<string>([^<]*)</string>", deps[0]) if deps else []
    files = [m.lstrip(".") for m in _tar_list(path) if not m.endswith(("/", "props.plist", "files.plist"))]
    return {"name": key("pkgname") or os.path.basename(path), "version": key("version"),
            "summary": key("short_desc"), "size": _size_field(key("installed_size")),
            "depends": ", ".join(deps), "files": files,
            "signature": "Signature is checked by xbps only for repositories", "family": "void"}


# --- AppImage without running it -------------------------------------------

def _elf_section_end(path):
    """(end, broken): where the ELF part of an AppImage ends (its squashfs
    starts there), or end None.  broken is True when the file is not a
    complete ELF file at all: too short, not ELF, a damaged header, or cut
    off before its section table ends."""
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            h = f.read(64)
    except OSError:
        return None, True
    if len(h) < 0x34 or h[:4] != b"\x7fELF" or h[4] not in (1, 2) or h[5] not in (1, 2):
        return None, True
    endian = "<" if h[5] == 1 else ">"
    try:
        if h[4] == 2:  # 64-bit
            shoff = struct.unpack_from(endian + "Q", h, 0x28)[0]
            shentsize, shnum = struct.unpack_from(endian + "HH", h, 0x3A)
        else:
            shoff = struct.unpack_from(endian + "I", h, 0x20)[0]
            shentsize, shnum = struct.unpack_from(endian + "HH", h, 0x2E)
    except struct.error:
        return None, True
    end = shoff + shentsize * shnum
    if end > size:
        return None, True
    if not shoff:
        return None, False      # no section table: can't find the squashfs this way
    return end, False


def elf_end(path):
    return _elf_section_end(path)[0]


def elf_sections(path):
    out = _out(["readelf", "-S", "-W", path])
    return set(re.findall(r"\]\s+(\.\S+)", out))


def appimage_info(path):
    off, broken = _elf_section_end(path)
    info = {"name": os.path.splitext(os.path.basename(path))[0], "version": None,
            "summary": "", "files": [], "depends": "", "size": os.path.getsize(path),
            "offset": None, "desktop": None, "icon_data": None, "broken": broken}
    if broken:
        # an AppImage is always an ELF program; this one is damaged or cut off
        info["signature"], info["updates"] = "Not signed", False
        return info
    secs = elf_sections(path)
    info["signature"] = ("Has a signature embedded by its developer" if ".sha256_sig" in secs and
                         _has_nonzero_section(path, ".sha256_sig") else "Not signed")
    info["updates"] = ".upd_info" in secs and _has_nonzero_section(path, ".upd_info")
    if off is None:
        return info
    with open(path, "rb") as f:
        f.seek(off)
        if f.read(4) != b"hsqs":
            return info
    info["offset"] = off
    listing = _out(["unsquashfs", "-o", str(off), "-l", path])
    root = [l.split("squashfs-root/", 1)[-1] for l in listing.splitlines() if "squashfs-root/" in l]
    top = [r for r in root if "/" not in r]
    info["files"] = root
    desktop = next((t for t in top if t.endswith(".desktop")), None)
    if desktop:
        tmp = tempfile.mkdtemp(prefix="ajar-ai-")
        try:
            subprocess.run(["unsquashfs", "-o", str(off), "-q", "-n", "-d", os.path.join(tmp, "r"),
                            path, desktop], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            de = common.read_desktop(os.path.join(tmp, "r", desktop))
            info["desktop"] = de
            info["name"] = de.get("Name", info["name"])
            info["summary"] = de.get("Comment", "")
            icon = de.get("Icon", "")
            for cand in [t for t in top if os.path.splitext(t)[0] == icon] + [".DirIcon"]:
                subprocess.run(["unsquashfs", "-o", str(off), "-q", "-n", "-f", "-d",
                                os.path.join(tmp, "i"), path, cand],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                p = os.path.join(tmp, "i", cand)
                if os.path.isfile(p) and not os.path.islink(p):
                    with open(p, "rb") as fh:
                        info["icon_data"] = (os.path.splitext(cand)[1] or ".png", fh.read())
                    break
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return info


def _has_nonzero_section(path, name):
    out = _out(["readelf", "-x", name, "-W", path])
    hexes = re.findall(r"0x[0-9a-f]+ ((?:[0-9a-f]{8} ?){1,4})", out)
    return any(h.replace(" ", "").strip("0") for h in hexes)


# --- Confirmation -----------------------------------------------------------------

def confirm(path, info, where_text, yes="Install"):
    downloaded = common.needs_warning(path)
    text = ""
    if downloaded:
        text += common.warning_text(path) + "\n\n"
    name = info.get("name")
    ver = f" {info['version']}" if info.get("version") else ""
    if info.get("summary"):
        text += f"{name}{ver}: {info['summary']}\n\n"
    text += where_text
    origin = common.origin_url(path)
    files = info.get("files") or []
    lines = [
        f"Package: {name}{ver}",
        f"File: {path}",
        f"Downloaded from: {origin}" if origin else "Source: a file on this computer",
        f"Signature: {info.get('signature', 'unknown')}",
        f"Also needs: {info['depends']}" if info.get("depends") else None,
        f"Installed size: {common.human_size(info['size'])}" if info.get("size") else None,
        f"Adds {len(files)} files:" if files else None,
    ] + [f"  {f}" for f in files[:40]] + (["  ..."] if len(files) > 40 else [])
    ok, _ = ui.ask("install-confirm", f"Install {name}?", text,
                   details="\n".join(l for l in lines if l), yes=yes, no="Cancel",
                   warning=downloaded)
    ui.log_event("install-info", "install-info", name=name, downloaded=downloaded,
                 signature=info.get("signature"), family=info.get("family"), answer=ok)
    if ok and downloaded:
        common.mark_trusted(path)
    return ok


def copy_to_cache(path):
    """Boxes can only see the home folder; copy packages from elsewhere."""
    os.makedirs(CACHE, exist_ok=True)
    real = os.path.realpath(path)
    if real.startswith(common.HOME + os.sep) and not real.startswith(os.path.join(common.HOME, ".")):
        return real
    dest = os.path.join(CACHE, os.path.basename(path))
    shutil.copy2(real, dest)
    return dest


# --- Installing distro packages ----------------------------------------------------

def install_command(kind, path, info):
    q = shlex.quote(path)
    if kind == "deb":
        return ("sudo apt-get update -qq && sudo DEBIAN_FRONTEND=noninteractive "
                f"apt-get install -y {q}")
    if kind == "rpm" and info["family"] == "opensuse":
        return f"sudo zypper --non-interactive install --allow-unsigned-rpm {q}"
    if kind == "rpm":
        return f"sudo dnf install -y {q}"
    if kind == "arch":
        return f"sudo pacman -Sy --noconfirm && sudo pacman -U --noconfirm {q}"
    if kind == "alpine":
        return f"sudo apk update && sudo apk add --allow-untrusted {q}"
    if kind == "xbps":
        d = shlex.quote(os.path.dirname(path))
        n = shlex.quote(info["name"])
        return (f"cd {d} && xbps-rindex -a {q} && sudo xbps-install -Sy && "
                f"sudo xbps-install -y --repository={d} {n}")
    raise ValueError(kind)


def install_package(path, kind, assume_yes=False):
    reader = {"deb": deb_info, "rpm": rpm_info, "arch": arch_info,
              "alpine": alpine_info, "xbps": xbps_info}[kind]
    info = reader(path)
    family = info["family"]
    label = boxes.info(family)[2]
    if not assume_yes and not confirm(
            path, info, f"It will be installed in the {label} box, kept apart from the "
                        "system, and added to your app menu."):
        return 1
    if not boxes.ensure(family):
        return 1
    src = copy_to_cache(path)
    if kind == "xbps":
        work = tempfile.mkdtemp(prefix="xbps-", dir=CACHE)
        shutil.copy2(src, work)
        src = os.path.join(work, os.path.basename(src))
    before = boxes.snapshot(family)
    rc, out = boxes.run_with_progress(family, "install-run", f"Installing {info['name']}",
                                      f"Installing {info['name']} in the {label} box.",
                                      install_command(kind, src, info))
    if rc != 0:
        ui.message("install-failed", f"{info['name']} wasn't installed",
                   f"The {label} package manager couldn't install {info['name']}. Often this "
                   "means the package was made for a different version of the system.",
                   details=out[-4000:], level="error")
        return 1
    desktops, bins = boxes.export_new(family, before)
    pkg = info["name"]
    if kind == "alpine" and info.get("version") is None:
        pkg = None
    common.add_to_registry({
        "id": common.unique_id(family, info["name"]), "name": info["name"], "kind": "box",
        "box": family, "package": pkg, "version": info.get("version"),
        "desktop_files": desktops, "bins": bins, "source_file": os.path.realpath(path)})
    if desktops:
        names = [common.read_desktop(d).get("Name", os.path.basename(d)) for d in desktops]
        ui.message("install-done", f"{info['name']} is installed",
                   "It's in your app menu: " + ", ".join(names) + ".")
    elif bins:
        ui.message("install-done", f"{info['name']} is installed",
                   "It has no menu entry. You can run it in a terminal: " +
                   ", ".join(os.path.basename(b) for b in bins[:5]) + ".")
    else:
        ui.message("install-done", f"{info['name']} is installed",
                   f"It was installed in the {label} box.")
    return 0


# --- AppImage ------------------------------------------------------------------------

def install_appimage(path, assume_yes=False):
    info = appimage_info(path)
    if info["broken"]:
        ui.message("install-failed", f"{info['name']} can't be installed",
                   "This file is not a complete AppImage: it is damaged or cut off, perhaps because "
                   "the download didn't finish. Download it again, then try once more.", level="error")
        return 1
    if not assume_yes and not confirm(
            path, info, "It will be copied to the Applications folder in your home folder "
                        "and added to your app menu. AppImages run with your normal permissions."):
        return 1
    apps_dir = os.path.join(common.HOME, "Applications")
    os.makedirs(apps_dir, exist_ok=True)
    safe = re.sub(r"[^\w.+-]+", "-", info["name"]).strip("-") or "app"
    dest = os.path.join(apps_dir, f"{safe}.AppImage")
    if os.path.realpath(path) != os.path.realpath(dest):
        shutil.copy2(path, dest)
    os.chmod(dest, 0o755)
    entry_id = common.unique_id("appimage", info["name"])
    icon = None
    if info.get("icon_data"):
        ext, data = info["icon_data"]
        icon = os.path.join(common.ICONS, entry_id + (ext if ext in (".png", ".svg") else ".png"))
        common.ensure_dirs()
        with open(icon, "wb") as f:
            f.write(data)
    de = info.get("desktop") or {}
    args = [dest] + common.split_exec(de.get("Exec", ""))[1:]
    desktop = common.write_menu_entry(
        entry_id, info["name"], args, icon=icon or "application-x-executable",
        comment=info.get("summary") or "AppImage", categories=de.get("Categories", "Utility;"),
        extra={"X-AppImage-Path": dest})
    common.mark_trusted(dest)
    common.add_to_registry({"id": entry_id, "name": info["name"], "kind": "appimage",
                            "path": dest, "desktop_files": [desktop], "icon": icon,
                            "source_file": os.path.realpath(path),
                            "updates": info.get("updates", False)})
    if info.get("offset") is None:
        ui.message("install-done", f"{info['name']} was added",
                   "Ajar couldn't read inside this AppImage, so it may need extra setup to run.")
    else:
        ui.message("install-done", f"{info['name']} is installed",
                   f"{info['name']} is in your app menu.")
    return 0


# --- Flatpak ----------------------------------------------------------------------------

def flatpak_apps():
    out = _out(["flatpak", "list", "--app", "--columns=application,installation"])
    return {tuple(l.split("\t")) for l in out.splitlines() if l}


def install_flatpak(path, kind, assume_yes=False):
    info = {"name": os.path.basename(path), "files": [], "size": os.path.getsize(path)}
    if kind == "flatpakref":
        cfg = configparser.ConfigParser(interpolation=None)
        cfg.read(path)
        sec = cfg["Flatpak Ref"] if cfg.has_section("Flatpak Ref") else {}
        info.update({"name": sec.get("Title") or sec.get("Name", info["name"]),
                     "summary": sec.get("Comment", ""), "version": sec.get("Branch"),
                     "signature": "The download is checked with the key in the .flatpakref"
                                  if sec.get("GPGKey") else "No signing key given",
                     "depends": f"Downloads from {sec.get('Url', 'an unknown server')}"})
    else:
        info.update({"signature": "Checked by Flatpak if the bundle includes a key",
                     "summary": "Flatpak app bundle"})
    if not assume_yes and not confirm(
            path, info, "Flatpak apps run in their own sandbox. It will be installed for you only "
                        "and added to your app menu."):
        return 1
    before = flatpak_apps()
    cmd = ["flatpak", "install", "--user", "-y", "--noninteractive"]
    cmd += ["--from", path] if kind == "flatpakref" else ["--bundle", path]
    rc, out = ui.run_with_progress("install-run", f"Installing {info['name']}",
                                   f"Installing {info['name']} with Flatpak.", cmd)
    if rc != 0:
        ui.message("install-failed", f"{info['name']} wasn't installed",
                   "Flatpak couldn't install it.", details=out[-4000:], level="error")
        return 1
    new = sorted(a for a, _ in flatpak_apps() - before)
    ui.log_event("flatpak-installed", "flatpak-installed", apps=new)
    ui.message("install-done", f"{info['name']} is installed", f"{info['name']} is in your app menu.")
    return 0


# --- Snap, scripts, tarballs, Android -------------------------------------------------------

def handle_snap(path):
    name = re.split(r"[_.]", os.path.basename(path))[0]
    choice = ui.choose(
        "snap-unsupported", "Snap packages can't be installed",
        "Snap packages need the Snap service, which changes system folders that are read-only "
        f"on Ajar. Ajar can look for {name} on Flathub and in the other app sources instead.",
        [("search", f"Look for {name}")])
    if choice == "search":
        subprocess.Popen(["ajar-apps", "--search", name], start_new_session=True)
    return 1


def handle_script(path, kind):
    downloaded = common.needs_warning(path)
    try:
        with open(path, "rb") as f:
            preview = f.read(1500).decode(errors="replace")
    except OSError:
        preview = ""
    text = (common.warning_text(path) + "\n\n" if downloaded else "")
    text += ("This is an installer script. It runs with your normal permissions, not as "
             "administrator, in a terminal window so you can see what it does.")
    choice = ui.choose("script-confirm", f"Run {os.path.basename(path)}?", text,
                       [("run", "Run it in a terminal"), ("edit", "Open it in a text editor")],
                       details=preview, warning=downloaded)
    if choice == "run":
        if downloaded:
            common.mark_trusted(path)
        os.chmod(path, os.stat(path).st_mode | 0o100)
        d = os.path.dirname(os.path.realpath(path))
        cmd = common.terminal_command(d, ["sh", path] if kind == "sh" else [path])
        if ui.test_mode():
            p = subprocess.run(["sh", path] if kind == "sh" else [path], cwd=d,
                               capture_output=True, text=True)
            ui.log_event("script-ran", "script-ran", rc=p.returncode)
        else:
            subprocess.Popen(cmd, start_new_session=True)
        return 0
    if choice == "edit":
        subprocess.Popen(["kate", path], start_new_session=True)
    return 1


SOURCE_MARKERS = ("configure", "CMakeLists.txt", "meson.build", "setup.py", "pyproject.toml",
                  "Cargo.toml", "Makefile", "go.mod", "package.json", "autogen.sh", "configure.ac")


def tar_kind(members):
    tops = {m.split("/")[0] for m in members if m.strip("./")}
    single = next(iter(tops)) if len(tops) == 1 else None
    rel = lambda m: m.split("/", 1)[1] if single and "/" in m else m
    names = {rel(m).rstrip("/") for m in members}
    if names & set(SOURCE_MARKERS):
        return "source", single
    if any(n.endswith(".desktop") for n in names) or any(
            n.startswith(("bin/", "usr/bin/")) for n in names):
        return "app", single
    return "files", single


def open_in_ark(path):
    if ui.test_mode():
        ui.log_event("open-ark", "open-ark", path=path)
        return 0
    subprocess.Popen(["ark", path], start_new_session=True)
    return 0


def find_main_program(root, name_hint):
    cands = []
    for dirpath, _, files in os.walk(root):
        for fn in files:
            p = os.path.join(dirpath, fn)
            if os.path.islink(p) or not os.access(p, os.X_OK):
                continue
            try:
                with open(p, "rb") as f:
                    if f.read(4) not in (b"\x7fELF", b"#!/b", b"#!/u"):
                        continue
            except OSError:
                continue
            depth = p[len(root):].count("/")
            score = (0 if fn.lower() in name_hint.lower() or name_hint.lower().startswith(fn.lower()) else 1,
                     0 if "/bin/" in p else 1, depth)
            cands.append((score, p))
    return min(cands)[1] if cands else None


def install_tar(path, assume_yes=False):
    members = _tar_list(path)
    kind, single = tar_kind(members)
    if kind == "files":
        return open_in_ark(path)
    if kind == "source":
        ui.message("tar-source", "This is source code",
                   "This archive holds the source code of a program, not a ready-to-run app. "
                   "Ajar will open it in the archive manager. Look on the project's website "
                   "for a Flatpak, AppImage or package instead.")
        return open_in_ark(path)
    name = single or re.sub(TAR_RE, "", os.path.basename(path))
    info = {"name": name, "files": members, "size": 0,
            "signature": "Not signed (plain archives have no signature)",
            "summary": "A program packed in an archive"}
    if not assume_yes and not confirm(
            path, info, "It will be unpacked into the Applications folder in your home folder "
                        "and added to your app menu. It runs with your normal permissions."):
        return 1
    dest_root = os.path.join(common.HOME, "Applications")
    os.makedirs(dest_root, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix=".ajar-unpack-", dir=dest_root)
    rc = subprocess.run(["tar", "-xf", path, "-C", tmp, "--no-same-owner"]).returncode
    if rc != 0:
        shutil.rmtree(tmp, ignore_errors=True)
        ui.message("install-failed", "Couldn't unpack", "The archive couldn't be unpacked.", level="error")
        return 1
    dest = os.path.join(dest_root, common.slugify(name))
    if os.path.exists(dest):
        shutil.rmtree(dest)
    os.rename(os.path.join(tmp, single) if single else tmp, dest)
    shutil.rmtree(tmp, ignore_errors=True)
    desk = glob.glob(os.path.join(dest, "**", "*.desktop"), recursive=True)
    de = common.read_desktop(desk[0]) if desk else {}
    prog = find_main_program(dest, name)
    if not prog:
        ui.message("tar-noprog", "No program found",
                   "Ajar unpacked the archive but couldn't find a program to start.", level="warning")
        return 1
    icon = de.get("Icon")
    if icon and not os.path.isabs(icon):
        found = glob.glob(os.path.join(dest, "**", icon + ".png"), recursive=True) + \
            glob.glob(os.path.join(dest, "**", icon + ".svg"), recursive=True)
        icon = found[0] if found else icon
    entry_id = common.unique_id("tar", name)
    desktop = common.write_menu_entry(entry_id, de.get("Name", name), [prog],
                                      icon=icon or "application-x-executable",
                                      comment=de.get("Comment"), categories=de.get("Categories", "Utility;"),
                                      extra={"Path": os.path.dirname(prog)})
    common.add_to_registry({"id": entry_id, "name": de.get("Name", name), "kind": "tar",
                            "path": dest, "desktop_files": [desktop],
                            "source_file": os.path.realpath(path)})
    ui.message("install-done", f"{de.get('Name', name)} is installed", "It's in your app menu.")
    return 0


def handle_android(path, assume_yes=False):
    """Phase 6: Android apps are installed in Waydroid by the Android Apps helper."""
    from . import android
    return android.install_apk(path, assume_yes)


def main(argv=None):
    p = argparse.ArgumentParser(prog="ajar-install", description="Ajar Universal Installer")
    p.add_argument("file")
    p.add_argument("--yes", action="store_true", help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    path = os.path.realpath(a.file)
    if not os.path.exists(path):
        ui.message("install-missing", "File not found", f"{a.file} doesn't exist.", level="error")
        return 1
    kind = detect(path)
    ui.log_event("install-detect", "install-detect", path=path, kind=kind)
    assume_yes = a.yes and ui.test_mode()
    if kind in ("deb", "rpm", "arch", "alpine", "xbps"):
        return install_package(path, kind, assume_yes)
    if kind == "appimage":
        return install_appimage(path, assume_yes)
    if kind in ("flatpak", "flatpakref"):
        return install_flatpak(path, kind, assume_yes)
    if kind == "snap":
        return handle_snap(path)
    if kind in ("run", "sh"):
        return handle_script(path, kind)
    if kind == "tar":
        return install_tar(path, assume_yes)
    if kind == "android":
        return handle_android(path, assume_yes)
    subprocess.Popen(["ajar-whatis", path], start_new_session=True)
    return 1
