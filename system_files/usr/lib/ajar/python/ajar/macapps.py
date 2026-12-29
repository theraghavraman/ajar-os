"""Mac Apps (experimental): open .dmg, .pkg, .app and zipped apps with Darling.

Before installing, Ajar looks inside the file without running anything:
which app it is, its version, which processors its code is for (Intel,
Apple silicon, PowerPC) and the macOS version it asks for. It then looks the
app up in Darling's application database (appdb.darlinghq.org) and says
whether it is known to work.

Darling is not part of Ajar: it contains Apple's open-source code, and Ajar
ships no Apple software. It is downloaded from Darling's own server only
after the person agrees (see /usr/libexec/ajar/darling-system).

Nothing here offers a macOS virtual machine, except on a real Mac.
"""
import argparse
import json
import lzma
import os
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zlib

from . import common, ui

DARLING = "/opt/darling"
DARLING_BIN = os.path.join(DARLING, "bin/darling")
HOME = common.HOME
PREFIX = os.path.join(HOME, ".darling")
CACHE = os.path.join(HOME, ".cache/ajar/macapps")
STATE = os.path.join(common.DATA, "macapps")
APPDB_REPO = "darlinghq/darling-appdb-database"
APPDB_RAW = f"https://raw.githubusercontent.com/{APPDB_REPO}/master/"
APPDB_TREE = f"https://api.github.com/repos/{APPDB_REPO}/git/trees/master?recursive=1"
APPDB_SITE = "https://appdb.darlinghq.org/"
UA = "Ajar-Mac-Apps/1"
MAC_RE = re.compile(r"\.(dmg|pkg|mpkg|app|zip|xip|sit|hqx)$", re.I)
EXPERIMENTAL = "Mac apps on Ajar are experimental: many apps don't work yet."

# Mach-O CPU types
CPU = {7: "i386", 0x01000007: "x86_64", 12: "arm", 0x0100000c: "arm64", 0x0200000c: "arm64_32",
       18: "ppc", 0x01000012: "ppc64", 6: "m68k"}
PLAIN = {"x86_64": "Intel 64-bit", "i386": "Intel 32-bit", "arm64": "Apple silicon",
         "ppc": "PowerPC", "ppc64": "PowerPC 64-bit", "m68k": "68k", "classic": "classic Mac OS (68k/PowerPC)"}

# Darling's system files are those of macOS 11 (Big Sur); apps asking for
# newer macOS versions often use things it doesn't have yet.
DARLING_MACOS = (11, 5)

STATUS_WORDS = {
    "platinum": "works perfectly",
    "gold": "works well, with small problems",
    "silver": "works partly",
    "bronze": "starts, but most things don't work",
    "garbage": "doesn't work",
}
STATUS_RANK = {"platinum": 5, "gold": 4, "silver": 3, "bronze": 2, "garbage": 1}

# Linux apps to suggest when a Mac app doesn't run, by bundle identifier or name.
ALTERNATIVES = {
    "com.apple.iwork.pages": ("LibreOffice Writer", "org.libreoffice.LibreOffice"),
    "com.apple.iwork.numbers": ("LibreOffice Calc", "org.libreoffice.LibreOffice"),
    "com.apple.iwork.keynote": ("LibreOffice Impress", "org.libreoffice.LibreOffice"),
    "com.apple.finalcutapp": ("Kdenlive", "org.kde.kdenlive"),
    "com.apple.imovieapp": ("Kdenlive", "org.kde.kdenlive"),
    "com.apple.garageband10": ("LMMS", "io.lmms.LMMS"),
    "com.apple.logic10": ("Ardour", "org.ardour.Ardour"),
    "com.apple.safari": ("Firefox", None),
    "com.apple.mail": ("Thunderbird", "org.mozilla.Thunderbird"),
    "com.apple.photos": ("digiKam", "org.kde.digikam"),
    "com.apple.preview": ("Okular", None),
    "com.apple.dt.xcode": ("Visual Studio Code or KDevelop", "com.visualstudio.code"),
    "com.bohemiancoding.sketch3": ("Penpot or Inkscape", "org.inkscape.Inkscape"),
    "com.adobe.photoshop": ("GIMP or Krita", "org.gimp.GIMP"),
    "com.adobe.lightroomcc": ("darktable", "org.darktable.Darktable"),
    "com.adobe.illustrator": ("Inkscape", "org.inkscape.Inkscape"),
    "com.microsoft.word": ("LibreOffice Writer or the web version of Word", "org.libreoffice.LibreOffice"),
    "com.microsoft.excel": ("LibreOffice Calc or the web version of Excel", "org.libreoffice.LibreOffice"),
    "com.microsoft.powerpoint": ("LibreOffice Impress or the web version of PowerPoint", "org.libreoffice.LibreOffice"),
    "com.colliderli.iina": ("VLC or mpv", "org.videolan.VLC"),
    "com.panic.transmit": ("FileZilla", "org.filezillaproject.Filezilla"),
    "com.runningwithcrayons.alfred": ("KRunner (press Alt+Space)", None),
    "com.knollsoft.rectangle": ("window tiling built into the desktop (Meta + arrow keys)", None),
    "com.culturedcode.thingsmac": ("Planify or Errands", "io.github.alainm23.planify"),
}


# ---------------------------------------------------------------- Mach-O
def macho_archs(path):
    """Architectures of a Mach-O or universal file, [] if it isn't one,
    ['classic'] for a classic Mac OS (PEF) program."""
    try:
        with open(path, "rb") as f:
            head = f.read(4096)
    except OSError:
        return []
    if len(head) < 8:
        return []
    if head[:8] == b"Joy!peff":
        return ["classic"]
    magic_be = struct.unpack(">I", head[:4])[0]
    if magic_be in (0xcafebabe, 0xcafebabf):
        n = struct.unpack(">I", head[4:8])[0]
        if n == 0 or n > 20:   # Java class files share this magic
            return []
        size = 32 if magic_be == 0xcafebabf else 20
        out = []
        for i in range(n):
            off = 8 + i * size
            if off + 8 > len(head):
                break
            cpu = struct.unpack(">i", head[off:off + 4])[0] & 0xffffffff
            out.append(CPU.get(cpu, hex(cpu)))
        return out
    for fmt in ("<I", ">I"):
        magic = struct.unpack(fmt, head[:4])[0]
        if magic in (0xfeedface, 0xfeedfacf):
            cpu = struct.unpack(fmt[0] + "I", head[4:8])[0]
            return [CPU.get(cpu, hex(cpu))]
    return []


# ---------------------------------------------------------------- unpacking
def run(cmd, timeout=600, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, **kw)


def unpack_pbzx(data):
    """Apple's pbzx stream (used for Payload in newer .pkg files) -> raw bytes."""
    if data[:4] != b"pbzx":
        return data
    pos, out = 12, bytearray()
    while pos + 16 <= len(data):
        _flags, length = struct.unpack(">QQ", data[pos:pos + 16])
        pos += 16
        chunk = data[pos:pos + length]
        pos += length
        out += lzma.decompress(chunk) if chunk[:6] == b"\xfd7zXZ\x00" else chunk
    return bytes(out)


def unpack_payload(payload, dest):
    """A .pkg Payload (gzip/pbzx cpio) -> files under dest."""
    with open(payload, "rb") as f:
        data = f.read()
    if data[:2] == b"\x1f\x8b":
        data = zlib.decompress(data, 16 + zlib.MAX_WBITS)
    elif data[:4] == b"pbzx":
        data = unpack_pbzx(data)
    elif data[:3] == b"BZh":
        import bz2
        data = bz2.decompress(data)
    os.makedirs(dest, exist_ok=True)
    p = subprocess.run(["cpio", "-idm", "--quiet", "--no-absolute-filenames"], input=data,
                       cwd=dest, capture_output=True, timeout=600)
    return p.returncode == 0


def seven_zip():
    for c in ("7z", "7zz", "7za"):
        if shutil.which(c):
            return c
    return None


def unzip(path, dest):
    """Unpack a .zip, keeping the links inside app bundles (Frameworks use
    them) and the programs' execute permission. Nothing may land outside dest."""
    import stat
    import zipfile
    base = os.path.realpath(dest)

    def inside(p):
        return os.path.realpath(p) == base or os.path.realpath(p).startswith(base + os.sep)
    try:
        with zipfile.ZipFile(path) as z:
            links = []
            for info in z.infolist():
                name = info.filename
                if name.startswith("__MACOSX/") or not name.strip("/"):
                    continue
                target = os.path.join(base, name)
                if not inside(os.path.dirname(target.rstrip("/")) or base):
                    continue
                mode = info.external_attr >> 16
                if stat.S_ISLNK(mode):
                    links.append((target, z.read(info).decode("utf-8", "replace")))
                    continue
                if name.endswith("/"):
                    os.makedirs(target, exist_ok=True)
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with z.open(info) as src, open(target, "wb") as out:
                    shutil.copyfileobj(src, out)
                if mode & 0o111:
                    os.chmod(target, 0o755)
            for target, link in links:
                # only relative links that stay inside the bundle
                if os.path.isabs(link) or not inside(os.path.join(os.path.dirname(target), link)):
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                if not os.path.lexists(target):
                    os.symlink(link, target)
        return True
    except (OSError, zipfile.BadZipFile, ValueError):
        return False


def extract(path, dest):
    """Unpack a .dmg, .pkg, .zip or .xip into dest without running anything."""
    os.makedirs(dest, exist_ok=True)
    low = path.lower()
    sz = seven_zip()
    if os.path.isdir(path):
        return True
    if low.endswith(".zip"):
        return unzip(path, dest)
    if low.endswith((".pkg", ".mpkg")):
        r = run([sz, "x", "-y", "-o" + dest, path]) if sz else run(["xar", "-xf", path, "-C", dest])
        for root, _dirs, files in os.walk(dest):
            if "Payload" in files:
                unpack_payload(os.path.join(root, "Payload"), os.path.join(root, "Payload.contents"))
        return r.returncode == 0
    if low.endswith(".dmg"):
        r = run([sz, "x", "-y", "-o" + dest, path], timeout=1800) if sz else None
        if not r or r.returncode != 0:
            img = os.path.join(dest, "disk.img")
            r2 = run(["dmg2img", "-s", path, img], timeout=1800)
            if r2.returncode != 0 or not sz:
                return False
            run([sz, "x", "-y", "-o" + dest, img], timeout=1800)
            os.remove(img)
        # 7-Zip may leave the disk's partitions as image files: open those too
        for name in list(os.listdir(dest)):
            if re.search(r"\.(hfs|hfsx|apfs|img)$", name, re.I) and os.path.isfile(os.path.join(dest, name)):
                run([sz, "x", "-y", "-o" + os.path.join(dest, name + ".contents"), os.path.join(dest, name)], timeout=1800)
        return True
    return False


def find_bundles(root, limit=20):
    """.app bundles (not nested inside another .app) and .pkg files in root."""
    apps, pkgs = [], []
    for dirpath, dirs, files in os.walk(root):
        for d in list(dirs):
            if d.endswith(".app") and os.path.isdir(os.path.join(dirpath, d, "Contents")):
                apps.append(os.path.join(dirpath, d))
                dirs.remove(d)
        for f in files:
            if f.lower().endswith((".pkg", ".mpkg")):
                pkgs.append(os.path.join(dirpath, f))
        if len(apps) >= limit:
            break
    return apps, pkgs


def bundle_info(app):
    info = {}
    plist = os.path.join(app, "Contents/Info.plist")
    try:
        with open(plist, "rb") as f:
            info = plistlib.load(f)
    except Exception:  # noqa: BLE001 - damaged or unusual plists
        info = {}
    exe_name = info.get("CFBundleExecutable") or info.get("NSExecutable") or os.path.basename(app)[:-4]
    exe = os.path.join(app, "Contents/MacOS", exe_name)
    archs = macho_archs(exe) if os.path.exists(exe) else []
    if not archs:   # a classic app keeps its code elsewhere
        macos = os.path.join(app, "Contents/MacOS")
        for f in os.listdir(macos) if os.path.isdir(macos) else []:
            archs = macho_archs(os.path.join(macos, f))
            if archs:
                exe = os.path.join(macos, f)
                break
    return {
        "path": app,
        "name": info.get("CFBundleDisplayName") or info.get("CFBundleName") or os.path.basename(app)[:-4],
        "id": info.get("CFBundleIdentifier", ""),
        "version": str(info.get("CFBundleShortVersionString") or info.get("CFBundleVersion") or ""),
        "min_macos": str(info.get("LSMinimumSystemVersion") or ""),
        "executable": exe,
        "archs": archs,
    }


# ------------------------------------------------------------------ verdict
def version_tuple(v):
    try:
        return tuple(int(x) for x in v.split(".")[:2])
    except ValueError:
        return ()


def is_real_mac():
    try:
        with open("/sys/class/dmi/id/sys_vendor") as f:
            return f.read().strip() == "Apple Inc."
    except OSError:
        return False


def host_arch():
    return os.uname().machine


def verdict(app):
    """(can_run, reason) for this computer."""
    archs = set(app["archs"])
    host = host_arch()
    if not archs:
        return False, "Ajar couldn't find the app's program code, so it can't tell which processor it's for."
    if host == "x86_64":
        if "x86_64" in archs:
            ok, why = True, "Its code is for Intel processors, which this computer can run."
        elif "i386" in archs:
            ok, why = True, "Its code is for 32-bit Intel processors; Darling runs it in the processor's 32-bit mode."
        elif "ppc" in archs:
            ok, why = True, ("Its code is for PowerPC Macs (before 2006). Darling runs it through a PowerPC "
                             "emulator, which is slower and less complete.")
        elif "classic" in archs:
            ok, why = True, ("It is a classic Mac OS app (before Mac OS X). Darling runs these through its "
                             "PowerPC and 68k emulators, which is very experimental.")
        elif archs <= {"arm64", "arm64_32", "arm"}:
            ok, why = False, ("Its code is only for Apple silicon (M1 and newer Macs). A PC's Intel or AMD "
                              "processor can't run it, and Darling has no emulator for it on a PC.")
        else:
            ok, why = False, "Its code is for a processor this computer can't run (" + ", ".join(sorted(archs)) + ")."
    elif host == "aarch64":
        ok = bool(archs & {"arm64", "x86_64", "i386"})
        why = "Its code is for Apple silicon, like this computer's processor." if "arm64" in archs else \
            ("Darling runs its Intel code through the FEX emulator." if ok else "This computer can't run its code.")
    else:
        ok, why = False, "Darling only runs on 64-bit Intel, AMD and Arm computers."
    need = version_tuple(app.get("min_macos", ""))
    if ok and need and need > DARLING_MACOS:
        why += (f" It asks for macOS {app['min_macos']} or newer, and Darling provides macOS "
                f"{DARLING_MACOS[0]}, so it is less likely to work.")
    return ok, why


# ------------------------------------------------------------------- AppDB
def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def appdb_index(max_age=86400):
    """{normalised name: software folder} from the AppDB repository, cached for a day."""
    os.makedirs(CACHE, exist_ok=True)
    cache = os.path.join(CACHE, "appdb-index.json")
    try:
        if time.time() - os.path.getmtime(cache) < max_age:
            with open(cache) as f:
                return json.load(f)
    except (OSError, ValueError):
        pass
    tree = json.loads(_get(APPDB_TREE, timeout=60))
    idx = {}
    for e in tree.get("tree", []):
        m = re.fullmatch(r"(data/software/[^/]+/[^/]+/([^/]+))/index\.json", e.get("path", ""))
        if m:
            idx.setdefault(norm(m.group(2)), m.group(1))
    with open(cache, "w") as f:
        json.dump({"_tree": [e["path"] for e in tree.get("tree", []) if "/reports/" in e["path"]
                             and e["path"].endswith(".json")], **idx}, f)
    idx["_tree"] = [e["path"] for e in tree.get("tree", []) if "/reports/" in e["path"] and e["path"].endswith(".json")]
    return idx


def appdb_lookup(app):
    """What Darling's AppDB says about the app: dict, or None if it isn't listed.
    Raises OSError when the database can't be reached."""
    idx = appdb_index()
    keys = [norm(app["name"]), norm(os.path.basename(app["path"])[:-4]), norm(app.get("id", "").split(".")[-1])]
    folder = next((idx[k] for k in keys if k and k in idx), None)
    if not folder:
        return None
    meta = json.loads(_get(APPDB_RAW + urllib.parse.quote(folder) + "/index.json"))
    reports = []
    for path in idx.get("_tree", []):
        if path.startswith(folder + "/versions/"):
            try:
                rep = json.loads(_get(APPDB_RAW + urllib.parse.quote(path)))
            except (OSError, ValueError):
                continue
            ver = path[len(folder) + len("/versions/"):].split("/")[0]
            reports.append({"version": ver, "status": rep.get("status", ""),
                            "description": (rep.get("description") or "")[:600]})
    best = max(reports, key=lambda r: STATUS_RANK.get(r["status"], 0)) if reports else None
    same_version = [r for r in reports if app.get("version") and r["version"] == app["version"]]
    pick = max(same_version, key=lambda r: STATUS_RANK.get(r["status"], 0)) if same_version else best
    return {"name": meta.get("name", ""), "cpu": meta.get("cpu", []), "reports": reports, "pick": pick,
            "url": APPDB_SITE}


def appdb_text(entry, app):
    if entry is None:
        return "It isn't in Darling's app database yet, so nobody has reported whether it works."
    if not entry["reports"]:
        return f"{entry['name']} is in Darling's app database, but nobody has tested it yet."
    p = entry["pick"]
    ver = "" if p["version"] in ("", "unknown") else f" version {p['version']}"
    same = " (the same version as yours)" if app.get("version") and p["version"] == app["version"] else ""
    return (f"Darling's app database rates {entry['name']}{ver}{same} “{p['status']}”: it "
            f"{STATUS_WORDS.get(p['status'], p['status'])}. {len(entry['reports'])} report(s).")


# -------------------------------------------------------------- Darling itself
def darling_installed():
    return os.path.exists(DARLING_BIN)


def darling_status():
    if not darling_installed():
        return {}
    r = run([DARLING_BIN, "status", "--json"], timeout=60)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {"error": (r.stderr or r.stdout)[-400:]}


def install_darling(update=False):
    """Ask, then let the root helper download Darling from Darling's own server."""
    if not update:
        ok = ui.ask("darling-download", "Download Darling?",
                    "Mac apps run with Darling, a free program that imitates macOS. It isn't part of "
                    "Ajar, because it contains Apple's open-source code, so Ajar downloads it from "
                    "Darling's own server (downloads.darlinghq.org) now, about 400 MB.\n\n"
                    "Darling is experimental: many Mac apps don't work yet. It is licensed under the "
                    "GPL 3.0, with Apple's parts under the Apple Public Source License.",
                    yes="Download Darling", no="Cancel")[0]
        if not ok:
            return False
    rc, _out = ui.run_with_progress("darling-install", "Installing Darling",
                                    "Downloading Darling's newest daily build and checking it.",
                                    ["pkexec", "/usr/libexec/ajar/darling-system", "--update" if update else "--install"])
    return rc == 0 and darling_installed()


def ensure_prefix():
    if not os.path.isdir(os.path.join(PREFIX, "Applications")):
        run([DARLING_BIN, "prefix", "create"], timeout=900)
    os.makedirs(os.path.join(PREFIX, "Applications"), exist_ok=True)


# ------------------------------------------------------------------ installing
def inspect(path, workdir):
    """Look inside a Mac file. Returns (apps, pkgs, unpacked_root)."""
    if os.path.isdir(path) and path.rstrip("/").endswith(".app"):
        return [bundle_info(path)], [], None
    root = os.path.join(workdir, "unpacked")
    if not extract(path, root):
        return [], [], root
    apps, pkgs = find_bundles(root)
    if path.lower().endswith((".pkg", ".mpkg")):
        pkgs = []   # the package itself is installed, its inner packages are not
    return [bundle_info(a) for a in apps], pkgs, root


def registry():
    try:
        with open(os.path.join(STATE, "apps.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_registry(reg):
    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, "apps.json"), "w") as f:
        json.dump(reg, f, indent=1)


def add_menu_entry(app, dest):
    slug = "mac-" + common.slugify(app["name"])
    icon = os.path.join(common.ICONS, slug + ".png")
    appinfo = os.path.join(DARLING, "bin/darling-appinfo")
    if os.path.exists(appinfo):
        run([appinfo, "--icon-out", icon, dest], timeout=60)
    common.ensure_dirs()
    common.write_menu_entry(slug, app["name"] + " (Mac)", ["ajar-mac", "--run", dest],
                            icon=icon if os.path.exists(icon) else "application-x-apple-diskimage",
                            comment="Mac app, running with Darling (experimental)")
    common.refresh_menu()
    return slug


def install_app(app, source_kind, source_path):
    ensure_prefix()
    dest = os.path.join(PREFIX, "Applications", os.path.basename(app["path"]))
    if os.path.exists(dest):
        shutil.rmtree(dest)
    r = run(["cp", "-a", app["path"], dest])
    if r.returncode != 0:
        raise RuntimeError("Copying the app failed: " + r.stderr[-300:])
    slug = add_menu_entry(app, dest)
    reg = registry()
    reg[slug] = {"name": app["name"], "path": dest, "id": app["id"], "version": app["version"],
                 "archs": app["archs"], "source": source_path, "installed": time.time()}
    save_registry(reg)
    ui.log_event("mac-installed", "mac-installed", name=app["name"], slug=slug, archs=app["archs"])
    return dest


def _apps_in(folder):
    """.app bundles in Applications and one folder down (installers such as
    Python's put their apps in a folder of their own)."""
    found = set()
    for e in os.listdir(folder):
        p = os.path.join(folder, e)
        if e.endswith(".app"):
            found.add(p)
        elif os.path.isdir(p) and not os.path.islink(p):
            found.update(os.path.join(p, e2) for e2 in os.listdir(p) if e2.endswith(".app"))
    return found


PKG_DONE_RE = re.compile(r"installer: (Installation complete|The install was successful)", re.I)


def install_pkg(pkg):
    """Install a .pkg with Darling's own `installer` (it may run the package's scripts)."""
    ensure_prefix()
    guest = "/Volumes/SystemRoot" + os.path.realpath(pkg)
    apps = os.path.join(PREFIX, "Applications")
    before = _apps_in(apps)
    r = run([DARLING_BIN, "shell", "installer", "-pkg", guest, "-target", "/"], timeout=3600)
    out = r.stdout + r.stderr
    new = sorted(_apps_in(apps) - before)
    for a in new:
        add_menu_entry(bundle_info(a), a)
    # A package's own after-install script may fail in Darling even though its
    # files were installed; the installer's own last line says which it was.
    rc = 0 if (r.returncode == 0 or PKG_DONE_RE.search(out)) else r.returncode
    ui.log_event("mac-pkg-installed", "mac-pkg-installed", rc=rc, installer_rc=r.returncode,
                 apps=[os.path.basename(a) for a in new])
    return rc, out[-3000:], new


# -------------------------------------------------------------------- running
FAIL_RE = re.compile(r"dyld: Library not loaded|Symbol not found|Abort trap|Segmentation fault|"
                     r"Bad CPU type|No supported architecture|Illegal instruction|unimplemented|"
                     r"cannot run the PowerPC program|terminating due to uncaught exception", re.I)


def launch(dest, wait=25):
    """Start the app; report failure if it ends within `wait` seconds with an error."""
    info = bundle_info(dest)
    os.makedirs(STATE, exist_ok=True)
    log = os.path.join(STATE, common.slugify(info["name"]) + ".log")
    t0 = time.time()
    with open(log, "w") as lf:
        p = subprocess.Popen([DARLING_BIN, info["executable"]], stdout=lf, stderr=subprocess.STDOUT,
                             start_new_session=True)
        try:
            rc = p.wait(timeout=wait)
        except subprocess.TimeoutExpired:
            rc = None
    secs = time.time() - t0
    with open(log, errors="replace") as f:
        out = f.read()[-6000:]
    failed = (rc is not None and rc != 0) or bool(FAIL_RE.search(out))
    ui.log_event("mac-run", "mac-run", name=info["name"], rc=rc, seconds=round(secs, 1), failed=failed)
    return {"name": info["name"], "rc": rc, "running": rc is None, "failed": failed,
            "seconds": round(secs, 1), "output": out, "log": log, "info": info}


def offer_alternatives(info, output, cannot_run=None):
    alt = ALTERNATIVES.get((info.get("id") or "").lower())
    name = info["name"]
    first = (f"{name} can't run on this computer. {cannot_run}" if cannot_run
             else f"{name} didn't start with Darling. {EXPERIMENTAL}")
    text = (first + " "
            + (f"On Linux, {alt[0]} does the same job." if alt else
               "Ajar can look for a Linux version of it, or for an app that does the same job."))
    opts = [("linux", "Look for a Linux version or a similar app")]
    if alt and alt[1]:
        opts.insert(0, ("alt", f"Install {alt[0]}"))
    opts.append(("appdb", "See Darling's app database"))
    if is_real_mac():
        # Only on Apple hardware, where Apple's licence allows running macOS.
        opts.append(("vm", "Run macOS itself in a virtual machine (this is a Mac)"))
    choice = ui.choose("mac-cannot-run" if cannot_run else "mac-failed",
                       f"{name} can't run here" if cannot_run else f"{name} didn't start",
                       text, opts, details=(output or "")[-4000:])
    if choice == "alt":
        subprocess.Popen(["ajar-apps", "--search", alt[0].split(" or ")[0]], start_new_session=True)
    elif choice == "linux":
        subprocess.Popen(["ajar-apps", "--search", name], start_new_session=True)
    elif choice == "appdb":
        ui.open_url(APPDB_SITE)
    elif choice == "vm":
        ui.message("mac-vm", "macOS in a virtual machine",
                   "Because this computer is a Mac, Apple's licence lets you run macOS on it in a "
                   "virtual machine. Install GNOME Boxes from the App Center, then follow Apple's "
                   "instructions to download macOS from the Mac's recovery system.")
    return choice


# ---------------------------------------------------------------- open a file
def open_file(path):
    path = os.path.abspath(path)
    if not os.path.exists(path):
        ui.message("mac-missing", "File not found", f"{path} doesn't exist.", level="error")
        return 1
    if common.needs_warning(path):
        if not ui.ask("downloaded-warning", "Downloaded from the internet", common.warning_text(path),
                      yes="Continue", no="Cancel", warning=True)[0]:
            return 1
        common.mark_trusted(path)
    work = tempfile.mkdtemp(prefix="ajar-mac-")
    try:
        apps, pkgs, _root = inspect(path, work)
        is_pkg = path.lower().endswith((".pkg", ".mpkg"))
        if not apps and not pkgs and not is_pkg:
            ui.message("mac-nothing", "No Mac app found",
                       f"Ajar couldn't find a Mac app inside {os.path.basename(path)}. It may be a "
                       "damaged download, or a disk image with documents rather than an app.")
            return 1
        app = apps[0] if apps else {"name": os.path.basename(path), "archs": [], "version": "", "id": "",
                                    "min_macos": "", "path": path}
        ok, why = verdict(app) if apps else (True, "It is an installer package; Ajar can't see its "
                                             "app until it is installed.")
        try:
            entry = appdb_lookup(app) if apps else None
            db = appdb_text(entry, app)
        except (OSError, ValueError) as e:
            entry, db = None, f"Darling's app database couldn't be reached ({e.__class__.__name__})."
        arch_words = ", ".join(PLAIN.get(a, a) for a in app["archs"]) or "unknown"
        facts = (f"App: {app['name']}" + (f" {app['version']}" if app["version"] else "") + "\n"
                 f"Made for: {arch_words}\n"
                 + (f"Needs macOS: {app['min_macos']} or newer\n" if app.get("min_macos") else "")
                 + f"\n{why}\n\n{db}\n\n{EXPERIMENTAL}")
        ui.log_event("mac-check", "mac-check", name=app["name"], archs=app["archs"], can_run=ok,
                     appdb=entry["pick"]["status"] if entry and entry.get("pick") else None,
                     listed=entry is not None)
        if not ok:
            offer_alternatives(app, "", cannot_run=why)
            return 2
        label = "Install"
        if entry and entry.get("pick") and entry["pick"]["status"] == "garbage":
            label = "Install anyway"
        if not ui.ask("mac-confirm", f"Install {app['name']}?", facts, yes=label, no="Cancel")[0]:
            return 1
        if not darling_installed() and not install_darling():
            return 1
        if is_pkg or (pkgs and not apps):
            rc, out, new = install_pkg(path if is_pkg else pkgs[0])
            if rc != 0:
                offer_alternatives(app, out)
                return 3
            if not new:
                ui.message("install-done", f"{app['name']} is installed",
                           f"{app['name']} is installed in Darling. It has no app to open from the menu: "
                           "its programs run in Darling's macOS terminal (open a terminal and type "
                           "\"darling shell\").", details=out[-2000:])
                return 0
            dest = next((a for a in new if "launcher" not in a.lower()), new[0])
        else:
            dest = install_app(app, "file", path)
        res = launch(dest)
        if res["failed"]:
            offer_alternatives(res["info"], res["output"])
            return 3
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


def check_only(path):
    """--check: the facts, as JSON, without installing (for tests and scripts)."""
    work = tempfile.mkdtemp(prefix="ajar-mac-")
    try:
        apps, pkgs, _ = inspect(path, work)
        out = []
        for a in apps or [{"name": os.path.basename(path), "archs": [], "version": "", "id": "",
                           "min_macos": "", "path": path}]:
            ok, why = verdict(a) if apps else (None, "installer package")
            try:
                e = appdb_lookup(a) if apps else None
                db = appdb_text(e, a)
                status = e["pick"]["status"] if e and e.get("pick") else None
            except (OSError, ValueError) as ex:
                e, db, status = None, f"unreachable: {ex}", None
            out.append({"name": a["name"], "version": a["version"], "id": a["id"], "archs": a["archs"],
                        "min_macos": a.get("min_macos", ""), "can_run": ok, "why": why,
                        "appdb_listed": e is not None, "appdb_status": status, "appdb": db,
                        "pkgs": [os.path.basename(p) for p in pkgs]})
        return out
    finally:
        shutil.rmtree(work, ignore_errors=True)


def window():
    from PyQt6 import QtWidgets
    ui._qt()
    w = QtWidgets.QWidget()
    w.setWindowTitle("Mac Apps (experimental)")
    w.resize(640, 460)
    lay = QtWidgets.QVBoxLayout(w)
    st = darling_status()
    txt = QtWidgets.QLabel(
        "Open a Mac app (.dmg, .pkg, .app or .zip) from your Downloads folder to install it. "
        f"{EXPERIMENTAL}\n\nDarling: " +
        (f"installed ({st.get('darling', {}).get('commit', '?')})" if darling_installed() else "not installed yet"))
    txt.setWordWrap(True)
    lay.addWidget(txt)
    lst = QtWidgets.QListWidget()
    reg = registry()
    for slug, a in reg.items():
        lst.addItem(f"{a['name']} {a.get('version', '')}")
    lay.addWidget(QtWidgets.QLabel("Installed Mac apps:"))
    lay.addWidget(lst, 1)
    row = QtWidgets.QHBoxLayout()
    openb = QtWidgets.QPushButton("Open a Mac app…")
    upd = QtWidgets.QPushButton("Update Darling")
    rem = QtWidgets.QPushButton("Remove Darling")
    db = QtWidgets.QPushButton("Darling's app database")
    for b in (openb, upd, rem, db):
        row.addWidget(b)
    lay.addLayout(row)
    upd.setEnabled(darling_installed())
    rem.setEnabled(darling_installed())

    def do_open():
        f, _ = QtWidgets.QFileDialog.getOpenFileName(w, "Open a Mac app", os.path.expanduser("~/Downloads"),
                                                     "Mac apps (*.dmg *.pkg *.mpkg *.zip *.app)")
        if f:
            open_file(f)
    openb.clicked.connect(do_open)
    upd.clicked.connect(lambda: install_darling(update=True))
    rem.clicked.connect(lambda: ui.ask("darling-remove", "Remove Darling?",
                                       "Darling is removed from this computer. Your Mac apps stay in "
                                       "~/.darling and work again if you install Darling later.",
                                       yes="Remove", no="Cancel")[0] and
                        subprocess.run(["pkexec", "/usr/libexec/ajar/darling-system", "--remove"]))
    db.clicked.connect(lambda: ui.open_url(APPDB_SITE))
    ui.log_event("window", "macapps")
    w.show()
    return QtWidgets.QApplication.instance().exec()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Mac Apps (experimental): install and run Mac apps with Darling.")
    ap.add_argument("file", nargs="?", help="a .dmg, .pkg, .app or zipped app to install")
    ap.add_argument("--check", metavar="FILE", help="print what Ajar finds in a Mac file, as JSON")
    ap.add_argument("--run", metavar="APP", help="run an installed .app")
    ap.add_argument("--install-darling", action="store_true")
    ap.add_argument("--status", action="store_true", help="Darling's status as JSON")
    ap.add_argument("--list", action="store_true", help="installed Mac apps as JSON")
    a = ap.parse_args(argv)
    if a.check:
        print(json.dumps(check_only(a.check), indent=1))
        return 0
    if a.status:
        print(json.dumps({"installed": darling_installed(), "real_mac": is_real_mac(), **darling_status()}, indent=1))
        return 0
    if a.list:
        print(json.dumps(registry(), indent=1))
        return 0
    if a.install_darling:
        return 0 if install_darling() else 1
    if a.run:
        if not darling_installed():
            if not install_darling():
                return 1
        res = launch(a.run)
        if res["failed"]:
            offer_alternatives(res["info"], res["output"])
            return 3
        print(json.dumps({k: v for k, v in res.items() if k not in ("output", "info")}))
        return 0
    if a.file:
        return open_file(a.file)
    return window()


if __name__ == "__main__":
    sys.exit(main())
