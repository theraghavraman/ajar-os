"""Welcome app (phase 5): shown once, at a person's first login.

Pages: language, keyboard, desktop, theme, and bringing files and bookmarks
over from a Windows or Mac drive. Every page can be skipped, and the app can
be opened again later from the menu.

Importing never changes the old drive: it is mounted read-only, and files are
copied (never moved) into folders named after where they came from, such as
"Documents/From Windows (Alex)". Files that are already there are kept.
Bookmarks from Chrome, Edge, Brave, Firefox and Safari are saved as one
bookmarks file per browser in Documents, which Firefox and every other browser
can import.
"""
import argparse
import glob
import html
import json
import os
import plistlib
import shutil
import sqlite3
import subprocess
import tempfile
import time

from . import ui

HOME = os.path.expanduser("~")
DONE = os.path.join(HOME, ".config/ajar/welcome-done")
WIN_SKIP = {"public", "default", "default user", "all users", "defaultapppool", "wdagutilityaccount"}
MAC_SKIP = {"shared", "guest", ".localized"}
FOLDERS = {
    "windows": [("Desktop", "DESKTOP"), ("Documents", "DOCUMENTS"), ("Downloads", "DOWNLOAD"),
                ("Music", "MUSIC"), ("Pictures", "PICTURES"), ("Videos", "VIDEOS")],
    "mac": [("Desktop", "DESKTOP"), ("Documents", "DOCUMENTS"), ("Downloads", "DOWNLOAD"),
            ("Music", "MUSIC"), ("Pictures", "PICTURES"), ("Movies", "VIDEOS")],
}
CHROMIUM = {
    "windows": [("Chrome", "AppData/Local/Google/Chrome/User Data"),
                ("Edge", "AppData/Local/Microsoft/Edge/User Data"),
                ("Brave", "AppData/Local/BraveSoftware/Brave-Browser/User Data")],
    "mac": [("Chrome", "Library/Application Support/Google/Chrome"),
            ("Edge", "Library/Application Support/Microsoft Edge"),
            ("Brave", "Library/Application Support/BraveSoftware/Brave-Browser")],
}
FIREFOX = {"windows": "AppData/Roaming/Mozilla/Firefox/Profiles", "mac": "Library/Application Support/Firefox/Profiles"}
FILE_SYSTEMS = {"ntfs", "exfat", "vfat", "apfs", "hfsplus", "hfs"}
LANG_NAMES = {
    "en_US": "English (United States)", "en_GB": "English (United Kingdom)", "en_IN": "English (India)",
    "hi_IN": "हिन्दी (Hindi)", "ur_IN": "اردو (Urdu, India)", "ur_PK": "اردو (Urdu, Pakistan)",
    "bn_IN": "বাংলা (Bengali)", "ta_IN": "தமிழ் (Tamil)", "te_IN": "తెలుగు (Telugu)", "mr_IN": "मराठी (Marathi)",
    "gu_IN": "ગુજરાતી (Gujarati)", "pa_IN": "ਪੰਜਾਬੀ (Punjabi)", "kn_IN": "ಕನ್ನಡ (Kannada)", "ml_IN": "മലയാളം (Malayalam)",
    "fa_IR": "فارسی (Persian)", "ar_SA": "العربية (Arabic)", "de_DE": "Deutsch", "fr_FR": "Français",
    "es_ES": "Español (España)", "es_MX": "Español (México)", "pt_BR": "Português (Brasil)", "pt_PT": "Português",
    "it_IT": "Italiano", "nl_NL": "Nederlands", "pl_PL": "Polski", "ru_RU": "Русский", "uk_UA": "Українська",
    "tr_TR": "Türkçe", "zh_CN": "中文 (简体)", "zh_TW": "中文 (繁體)", "ja_JP": "日本語", "ko_KR": "한국어",
    "id_ID": "Bahasa Indonesia", "vi_VN": "Tiếng Việt", "th_TH": "ไทย", "sv_SE": "Svenska", "nb_NO": "Norsk bokmål",
    "da_DK": "Dansk", "fi_FI": "Suomi", "cs_CZ": "Čeština", "el_GR": "Ελληνικά", "he_IL": "עברית", "hu_HU": "Magyar",
    "ro_RO": "Română", "sw_KE": "Kiswahili",
}


def run(cmd, timeout=120):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(cmd, 127, "", str(e))


def desktop_id():
    try:
        with open("/usr/share/ajar/desktop.conf") as f:
            for line in f:
                if line.startswith("ID="):
                    return line.split("=", 1)[1].strip()
    except OSError:
        pass
    return "kde"


# ------------------------------------------------------- language, keyboard
def locales():
    r = run(["localectl", "list-locales"])
    found = [x.strip() for x in r.stdout.splitlines() if x.strip().endswith(".UTF-8")]
    out = []
    for loc in found:
        base = loc.split(".")[0]
        if base in LANG_NAMES:
            out.append((loc, LANG_NAMES[base]))
    return sorted(out, key=lambda x: x[1]) or [("en_US.UTF-8", LANG_NAMES["en_US"])]


def current_locale():
    r = run(["localectl", "status"])
    for line in r.stdout.splitlines():
        if "LANG=" in line:
            return line.split("LANG=", 1)[1].strip()
    return os.environ.get("LANG", "en_US.UTF-8")


def set_language(loc):
    """For the whole computer (login screen and new accounts) and for this
    person's KDE Plasma session. Takes effect at the next login."""
    errors = []
    r = run(["localectl", "set-locale", f"LANG={loc}"])
    if r.returncode != 0:
        errors.append("system language: " + (r.stderr or r.stdout).strip()[:200])
    if desktop_id() == "kde" and os.geteuid() != 0:
        lang = loc.split(".")[0]
        path = os.path.join(HOME, ".config/plasma-localerc")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(f"[Formats]\nLANG={loc}\n\n[Translations]\nLANGUAGE={lang}\n")
    ui.log_event("welcome-language", "welcome", locale=loc, errors=errors)
    return errors


def keyboards():
    r = run(["localectl", "list-x11-keymap-layouts"])
    return [x.strip() for x in r.stdout.splitlines() if x.strip()] or ["us"]


def set_keyboard(layout):
    errors = []
    r = run(["localectl", "set-x11-keymap", layout])
    if r.returncode != 0:
        errors.append("system keyboard: " + (r.stderr or r.stdout).strip()[:200])
    if os.geteuid() != 0:
        if desktop_id() == "kde":
            run(["kwriteconfig6", "--file", "kxkbrc", "--group", "Layout", "--key", "LayoutList", layout])
            run(["kwriteconfig6", "--file", "kxkbrc", "--group", "Layout", "--key", "Use", "true"])
            run(["busctl", "--user", "call", "org.kde.keyboard", "/Layouts", "org.kde.KeyboardLayouts",
                 "reconfigure"])
        else:
            run(["gsettings", "set", "org.gnome.desktop.input-sources", "sources", f"[('xkb', '{layout}')]"])
    ui.log_event("welcome-keyboard", "welcome", layout=layout, errors=errors)
    return errors


# ------------------------------------------------------- Windows / Mac drives
def _system_mount(mps):
    return any(m in ("/", "/sysroot", "/boot", "/boot/efi", "/var", "/etc", "/usr") or (m or "").startswith("/sysroot")
               for m in mps)


def drives():
    """Partitions that may hold a Windows or Mac system or files."""
    r = run(["lsblk", "-J", "-b", "-o", "PATH,NAME,FSTYPE,LABEL,SIZE,MOUNTPOINTS,TYPE"])
    try:
        data = json.loads(r.stdout)
    except ValueError:
        return []
    out = []

    def walk(devs):
        for d in devs:
            mps = [m for m in (d.get("mountpoints") or []) if m]
            if (d.get("fstype") or "") in FILE_SYSTEMS and not _system_mount(mps) and d.get("type") != "loop":
                out.append({"path": d["path"], "fstype": d["fstype"], "label": d.get("label") or "",
                            "size": int(d.get("size") or 0), "mounts": mps})
            walk(d.get("children") or [])
    walk(data.get("blockdevices", []))
    return out


def mount_ro(dev):
    """Mount a partition read-only (or use where it is already mounted)."""
    for d in drives():
        if d["path"] == dev and d["mounts"]:
            return d["mounts"][0]
    r = run(["udisksctl", "mount", "--no-user-interaction", "-b", dev, "-o", "ro"], timeout=120)
    if r.returncode == 0 and " at " in r.stdout:
        return r.stdout.rsplit(" at ", 1)[1].strip().rstrip(".")
    if os.geteuid() == 0:   # tests run as root; no udisks session needed
        mp = tempfile.mkdtemp(prefix="ajar-import-")
        r2 = run(["mount", "-o", "ro", dev, mp])
        if r2.returncode == 0:
            return mp
    raise RuntimeError((r.stderr or r.stdout).strip() or "could not open the drive")


def find_accounts(root):
    """People's folders on a Windows or Mac drive mounted at root."""
    found = []
    for base, kind in ((os.path.join(root, "Users"), None),
                       (os.path.join(root, "System/Volumes/Data/Users"), "mac")):
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            p = os.path.join(base, name)
            if not os.path.isdir(p) or os.path.islink(p):
                continue
            k = kind
            if k is None:
                if os.path.exists(os.path.join(p, "NTUSER.DAT")) or os.path.isdir(os.path.join(p, "AppData")):
                    k = "windows"
                elif os.path.isdir(os.path.join(p, "Library")):
                    k = "mac"
                elif os.path.isdir(os.path.join(p, "Documents")):
                    k = "windows" if os.path.isdir(os.path.join(root, "Windows")) else "mac"
                else:
                    continue
            if name.lower() in (WIN_SKIP if k == "windows" else MAC_SKIP):
                continue
            folders = []
            for src, xdg in FOLDERS[k]:
                sp = os.path.join(p, src)
                if os.path.isdir(sp) and not os.path.islink(sp):
                    folders.append({"name": src, "xdg": xdg, "path": sp, "size": dir_size(sp)})
            found.append({"user": name, "kind": k, "path": p, "folders": folders,
                          "browsers": [b["name"] for b in find_bookmarks(p, k)]})
    return found


def dir_size(path, limit=200000):
    total, n = 0, 0
    for dirpath, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(dirpath, d))]
        for f in files:
            fp = os.path.join(dirpath, f)
            try:
                if not os.path.islink(fp):
                    total += os.path.getsize(fp)
            except OSError:
                pass
            n += 1
            if n > limit:
                return total
    return total


def xdg_dir(key, fallback):
    r = run(["xdg-user-dir", key])
    p = r.stdout.strip()
    return p if r.returncode == 0 and p and p != HOME else os.path.join(HOME, fallback)


def copy_folder(src, dest_parent, label):
    """Copy src into dest_parent/label, keeping files that are already there."""
    dest = os.path.join(dest_parent, label)
    os.makedirs(dest, exist_ok=True)
    cmd = ["rsync", "-r", "-t", "--no-links", "--ignore-existing", "--chmod=Du=rwx,Dgo=rx,Fu=rw,Fgo=r",
           "--exclude=desktop.ini", "--exclude=Thumbs.db", "--exclude=.DS_Store", "--exclude=$RECYCLE.BIN",
           "--exclude=.localized", "--exclude=My Music", "--exclude=My Pictures", "--exclude=My Videos",
           src.rstrip("/") + "/", dest + "/"]
    return cmd, dest


# ----------------------------------------------------------------- bookmarks
def find_bookmarks(account_path, kind):
    found = []
    for name, rel in CHROMIUM[kind]:
        for f in sorted(glob.glob(os.path.join(account_path, rel, "*", "Bookmarks"))):
            found.append({"name": name, "kind": "chromium", "file": f})
    for f in sorted(glob.glob(os.path.join(account_path, FIREFOX[kind], "*", "places.sqlite"))):
        found.append({"name": "Firefox", "kind": "firefox", "file": f})
    if kind == "mac":
        f = os.path.join(account_path, "Library/Safari/Bookmarks.plist")
        if os.path.isfile(f):
            found.append({"name": "Safari", "kind": "safari", "file": f})
    return found


def _chromium_tree(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        data = json.load(f)

    def node(n):
        if n.get("type") == "url":
            return {"title": n.get("name", ""), "url": n.get("url", "")}
        return {"title": n.get("name", ""), "children": [node(c) for c in n.get("children", [])]}
    roots = data.get("roots", {})
    return [node(roots[k]) for k in ("bookmark_bar", "other", "synced") if k in roots]


def _firefox_tree(path):
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "places.sqlite")
        shutil.copy2(path, copy)
        con = sqlite3.connect(copy)
        rows = con.execute("SELECT b.id, b.parent, b.type, b.title, p.url FROM moz_bookmarks b "
                           "LEFT JOIN moz_places p ON b.fk = p.id ORDER BY b.parent, b.position").fetchall()
        con.close()
    kids = {}
    for bid, parent, typ, title, url in rows:
        kids.setdefault(parent, []).append((bid, typ, title, url))

    def build(pid):
        out = []
        for bid, typ, title, url in kids.get(pid, []):
            if typ == 1 and url and not url.startswith("place:"):
                out.append({"title": title or url, "url": url})
            elif typ == 2:
                out.append({"title": title or "", "children": build(bid)})
        return out
    return build(1)


def _safari_tree(path):
    with open(path, "rb") as f:
        data = plistlib.load(f)

    def node(n):
        if n.get("WebBookmarkType") == "WebBookmarkTypeLeaf":
            return {"title": n.get("URIDictionary", {}).get("title", n.get("URLString", "")),
                    "url": n.get("URLString", "")}
        return {"title": n.get("Title", ""), "children": [node(c) for c in n.get("Children", [])
                                                          if c.get("WebBookmarkType") != "WebBookmarkTypeProxy"]}
    return [node(data)]


def bookmarks_html(tree, title):
    """The Netscape bookmarks file format that every browser can import."""
    out = ["<!DOCTYPE NETSCAPE-Bookmark-file-1>",
           '<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">',
           f"<TITLE>{html.escape(title)}</TITLE>", f"<H1>{html.escape(title)}</H1>", "<DL><p>"]

    def emit(items, depth):
        pad = "    " * depth
        for it in items:
            if "url" in it:
                if it["url"].startswith(("http://", "https://", "ftp://", "file://")):
                    out.append(f'{pad}<DT><A HREF="{html.escape(it["url"], quote=True)}">{html.escape(it["title"])}</A>')
            else:
                out.append(f"{pad}<DT><H3>{html.escape(it['title'] or 'Folder')}</H3>")
                out.append(f"{pad}<DL><p>")
                emit(it["children"], depth + 1)
                out.append(f"{pad}</DL><p>")
    emit(tree, 1)
    out.append("</DL><p>")
    return "\n".join(out) + "\n"


def count_links(tree):
    return sum(1 if "url" in i else count_links(i["children"]) for i in tree)


def import_bookmarks(account, kind, user):
    """Save each browser's bookmarks as an HTML file in Documents."""
    docs = xdg_dir("DOCUMENTS", "Documents")
    os.makedirs(docs, exist_ok=True)
    results = []
    for b in find_bookmarks(account, kind):
        try:
            tree = {"chromium": _chromium_tree, "firefox": _firefox_tree, "safari": _safari_tree}[b["kind"]](b["file"])
        except (OSError, ValueError, sqlite3.Error, plistlib.InvalidFileException) as e:
            results.append({"browser": b["name"], "error": str(e)})
            continue
        where = "Windows" if kind == "windows" else "Mac"
        name = f"Bookmarks from {b['name']} ({user} on {where}).html"
        path = os.path.join(docs, name)
        n = 2
        while os.path.exists(path):
            path = os.path.join(docs, name.replace(".html", f" {n}.html"))
            n += 1
        with open(path, "w", encoding="utf-8") as f:
            f.write(bookmarks_html(tree, f"Bookmarks from {b['name']}"))
        results.append({"browser": b["name"], "file": path, "links": count_links(tree)})
    return results


def import_account(account, folders=None, bookmarks=True, progress=None):
    """Copy an account's folders (all, or those named) and bookmarks."""
    where = "Windows" if account["kind"] == "windows" else "Mac"
    label = f"From {where} ({account['user']})"
    done, errors = [], []
    for f in account["folders"]:
        if folders and f["name"] not in folders:
            continue
        parent = xdg_dir(f["xdg"], f["name"] if f["name"] != "Movies" else "Videos")
        cmd, dest = copy_folder(f["path"], parent, label)
        if progress:
            rc, out = progress(f"Copying {f['name']}…", cmd)
        else:
            r = run(cmd, timeout=24 * 3600)
            rc, out = r.returncode, r.stderr
        (done if rc == 0 else errors).append({"folder": f["name"], "to": dest, "rc": rc, "out": out[-500:]})
    marks = import_bookmarks(account["path"], account["kind"], account["user"]) if bookmarks else []
    ui.log_event("welcome-import", "welcome", user=account["user"], kind=account["kind"], folders=done,
                 errors=errors, bookmarks=marks)
    return {"copied": done, "errors": errors, "bookmarks": marks}


# --------------------------------------------------------------- the window
def window(start_page=0):
    qw = ui._qt()
    if qw is None:
        print("No display: use --help for the command-line options.")
        return 1
    from PyQt6 import QtCore, QtGui
    from . import themecenter, themedata, desktops as dsk, access
    win = qw.QWidget()
    win.setWindowTitle("Welcome to Ajar")
    win.setWindowIcon(QtGui.QIcon.fromTheme(ui.APP_ICON))
    win.resize(900, 620)
    outer = qw.QHBoxLayout(win)
    side = qw.QListWidget()
    side.setFixedWidth(190)
    stack = qw.QStackedWidget()
    outer.addWidget(side)
    right = qw.QVBoxLayout()
    right.addWidget(stack, 1)
    outer.addLayout(right, 1)
    status = qw.QLabel("")
    status.setWordWrap(True)
    right.addWidget(status)
    nav = qw.QHBoxLayout()
    back, nxt = qw.QPushButton("Back"), qw.QPushButton("Next")
    nav.addStretch(1)
    nav.addWidget(back)
    nav.addWidget(nxt)
    right.addLayout(nav)

    def page(title, text):
        w = qw.QWidget()
        lay = qw.QVBoxLayout(w)
        h = qw.QLabel(f"<h2>{html.escape(title)}</h2>")
        lay.addWidget(h)
        if text:
            t = qw.QLabel(text)
            t.setWordWrap(True)
            lay.addWidget(t)
        side.addItem(title)
        stack.addWidget(w)
        return lay

    # 1. hello
    lay = page("Welcome", "Ajar is ready to use. These few pages set your language and keyboard, let you pick "
                          "a desktop and a look, and bring over files and bookmarks from a Windows or Mac drive. "
                          "Skip any page; you can open this again from the menu (Welcome to Ajar).\n\n"
                          "Need the screen read aloud? Press Meta+Alt+S (Meta is the Windows key) to "
                          "turn on the screen reader at any time.")
    logo = qw.QLabel()
    logo.setPixmap(QtGui.QIcon.fromTheme(ui.APP_ICON).pixmap(160, 160))
    lay.addWidget(logo, alignment=QtCore.Qt.AlignmentFlag.AlignCenter)
    lay.addStretch(1)

    # 1b. accessibility (phase 6)
    lay = page("Accessibility", "Ways to make the computer easier to see, hear and use. "
                                "You can change these again here or in System Settings.")
    acc = access.status()
    sr = qw.QCheckBox("Screen reader: read out what is on the screen (Orca)")
    sr.setChecked(bool(acc.get("screen_reader")))
    mg = qw.QCheckBox("Magnifier: zoom in with Meta and + , zoom out with Meta and -")
    mg.setChecked(bool(acc.get("magnifier")))
    lt = qw.QCheckBox("Large text everywhere")
    lt.setChecked(bool(acc.get("large_text")))
    for cb in (sr, mg, lt):
        lay.addWidget(cb)
    sr.toggled.connect(lambda v: (access.screen_reader(v), ui.log_event("access", "welcome-access", screen_reader=v)))
    mg.toggled.connect(lambda v: (access.magnifier(v), ui.log_event("access", "welcome-access", magnifier=v)))
    lt.toggled.connect(lambda v: (access.large_text(v), ui.log_event("access", "welcome-access", large_text=v),
                                  status.setText("Larger text is used by apps you open from now on.")))
    lay.addStretch(1)

    # 2. language
    lay = page("Language", "The language for menus and apps, and for dates and numbers. "
                           "It is used from your next login.")
    lang = qw.QListWidget()
    cur = current_locale()
    for loc, name in locales():
        it = qw.QListWidgetItem(f"{name}   ({loc})")
        it.setData(QtCore.Qt.ItemDataRole.UserRole, loc)
        lang.addItem(it)
        if loc == cur:
            lang.setCurrentItem(it)
    lay.addWidget(lang)
    b = qw.QPushButton("Use this language")
    lay.addWidget(b)

    def use_lang():
        it = lang.currentItem()
        if it:
            errs = set_language(it.data(QtCore.Qt.ItemDataRole.UserRole))
            status.setText("Done. Log out and in again to see it." if not errs else "; ".join(errs))
    b.clicked.connect(use_lang)

    # 3. keyboard
    lay = page("Keyboard", "The keyboard layout. Type here to try it before you choose.")
    kb = qw.QComboBox()
    kb.addItems(keyboards())
    kb.setCurrentText("us")
    lay.addWidget(kb)
    lay.addWidget(qw.QLineEdit())
    b = qw.QPushButton("Use this keyboard")
    lay.addWidget(b)
    lay.addStretch(1)
    b.clicked.connect(lambda: status.setText("; ".join(set_keyboard(kb.currentText())) or "Done."))
    lay.insertWidget(lay.count() - 1, qw.QLabel("Typing method, for languages a keyboard layout alone can't type "
                                                "(switch with Meta+Space):"))
    tm = qw.QListWidget()
    tm.setSelectionMode(qw.QAbstractItemView.SelectionMode.MultiSelection)
    for key, (_eng, label) in access.ENGINES.items():
        it = qw.QListWidgetItem(label)
        it.setData(QtCore.Qt.ItemDataRole.UserRole, key)
        tm.addItem(it)
    tm.setMaximumHeight(160)
    lay.insertWidget(lay.count() - 1, tm)
    tb = qw.QPushButton("Use these typing methods")
    lay.insertWidget(lay.count() - 1, tb)
    tb.clicked.connect(lambda: status.setText(
        "Typing methods on: " + (", ".join(access.ENGINES[i.data(QtCore.Qt.ItemDataRole.UserRole)][1]
                                           for i in tm.selectedItems()) or "none") if access.typing(
            [i.data(QtCore.Qt.ItemDataRole.UserRole) for i in tm.selectedItems()]) is not None else ""))

    # 4. desktop
    lay = page("Desktop", "Ajar has several desktops. You can switch at any time with the Desktops app; "
                          "your files and apps stay. The switch happens after a restart.")
    dl = qw.QListWidget()
    dl.setIconSize(QtCore.QSize(160, 100))
    try:
        cat = dsk.load_catalog()["desktops"]
    except (OSError, ValueError):
        cat = []
    here = dsk.current_id()
    for d in cat:
        it = qw.QListWidgetItem(f"{d['name']}{'  (now)' if d['id'] == here else ''}\n{d.get('about', '')}")
        prev = f"{dsk.PREVIEWS}/{d['id']}.png"
        if os.path.exists(prev):
            it.setIcon(QtGui.QIcon(prev))
        it.setData(QtCore.Qt.ItemDataRole.UserRole, d["id"])
        dl.addItem(it)
    lay.addWidget(dl)
    b = qw.QPushButton("Switch to this desktop…")
    lay.addWidget(b)

    def switch():
        it = dl.currentItem()
        if it and it.data(QtCore.Qt.ItemDataRole.UserRole) != here:
            subprocess.Popen(["ajar-desktops", "--switch", it.data(QtCore.Qt.ItemDataRole.UserRole)])
    b.clicked.connect(switch)

    # 5. theme
    lay = page("Look", "Pick colours for the whole system. The Theme Center has more choices and an Undo button.")
    tl = qw.QListWidget()
    for tid, t in themedata.THEMES.items():
        it = qw.QListWidgetItem(t["name"])
        it.setData(QtCore.Qt.ItemDataRole.UserRole, tid)
        pm = QtGui.QPixmap(48, 32)
        pal = themedata.palette(tid, "dark")
        pm.fill(QtGui.QColor(pal["bg"]))
        p = QtGui.QPainter(pm)
        p.fillRect(28, 8, 14, 16, QtGui.QColor(pal["accent"]))
        p.end()
        it.setIcon(QtGui.QIcon(pm))
        tl.addItem(it)
    tl.setCurrentRow(0)
    lay.addWidget(tl)
    row = qw.QHBoxLayout()
    for label, mode in (("Use light", "light"), ("Use dark", "dark"), ("Automatic", "auto")):
        bb = qw.QPushButton(label)
        bb.clicked.connect(lambda _=False, m=mode: status.setText(
            "; ".join(themecenter.apply(tl.currentItem().data(QtCore.Qt.ItemDataRole.UserRole), m)) or "Done."))
        row.addWidget(bb)
    more = qw.QPushButton("Open the Theme Center")
    more.clicked.connect(lambda: subprocess.Popen(["ajar-themes"]))
    row.addWidget(more)
    lay.addLayout(row)

    # 6. import
    lay = page("Bring your files", "Copy Documents, Pictures, Music, Videos, Desktop and Downloads, and browser "
                                   "bookmarks, from a Windows or Mac drive in this computer or plugged in by USB. "
                                   "The drive is only read, never changed. Copies go into folders named "
                                   "\"From Windows (name)\" or \"From Mac (name)\".")
    found = qw.QTreeWidget()
    found.setHeaderLabels(["What", "Size"])
    found.setColumnWidth(0, 420)
    lay.addWidget(found)
    rowb = qw.QHBoxLayout()
    scan_b, copy_b = qw.QPushButton("Look for drives"), qw.QPushButton("Copy the ticked items")
    rowb.addWidget(scan_b)
    rowb.addWidget(copy_b)
    lay.addLayout(rowb)
    accounts = []

    def human(n):
        for unit in ("bytes", "KB", "MB", "GB", "TB"):
            if n < 1024 or unit == "TB":
                return f"{n:.0f} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
            n /= 1024

    def scan():
        found.clear()
        accounts.clear()
        for d in drives():
            try:
                mp = mount_ro(d["path"])
            except RuntimeError as e:
                status.setText(f"{d['path']}: {e}")
                continue
            for acc in find_accounts(mp):
                accounts.append(acc)
                where = "Windows" if acc["kind"] == "windows" else "Mac"
                top = qw.QTreeWidgetItem([f"{acc['user']} on {where} ({d['label'] or d['path']})", ""])
                top.setData(0, QtCore.Qt.ItemDataRole.UserRole, len(accounts) - 1)
                for f in acc["folders"]:
                    c = qw.QTreeWidgetItem([f["name"], human(f["size"])])
                    c.setCheckState(0, QtCore.Qt.CheckState.Checked)
                    c.setData(0, QtCore.Qt.ItemDataRole.UserRole, f["name"])
                    top.addChild(c)
                if acc["browsers"]:
                    c = qw.QTreeWidgetItem(["Bookmarks: " + ", ".join(sorted(set(acc["browsers"]))), ""])
                    c.setCheckState(0, QtCore.Qt.CheckState.Checked)
                    c.setData(0, QtCore.Qt.ItemDataRole.UserRole, "__bookmarks__")
                    top.addChild(c)
                found.addTopLevelItem(top)
                top.setExpanded(True)
        status.setText(f"Found {len(accounts)} account(s)." if accounts else
                       "No Windows or Mac drive found. Plug one in and look again.")

    def copy():
        for i in range(found.topLevelItemCount()):
            top = found.topLevelItem(i)
            acc = accounts[top.data(0, QtCore.Qt.ItemDataRole.UserRole)]
            picked = [top.child(j).data(0, QtCore.Qt.ItemDataRole.UserRole) for j in range(top.childCount())
                      if top.child(j).checkState(0) == QtCore.Qt.CheckState.Checked]
            folders = [p for p in picked if p != "__bookmarks__"]
            res = import_account(acc, folders or ["-"], "__bookmarks__" in picked,
                                 progress=lambda text, cmd: ui.run_with_progress("welcome-copy", "Copying", text, cmd))
            msg = f"Copied {len(res['copied'])} folder(s)"
            if res["bookmarks"]:
                msg += f" and saved bookmarks from {', '.join(b['browser'] for b in res['bookmarks'])} in Documents " \
                       "(in Firefox: Bookmarks, Manage bookmarks, Import and Backup, Import Bookmarks from HTML)"
            status.setText(msg + ("." if not res["errors"] else f"; {len(res['errors'])} folder(s) had problems."))
    scan_b.clicked.connect(scan)
    copy_b.clicked.connect(copy)

    # 7. done
    lay = page("All set", "That's it. The Theme Center, Desktops and Welcome to Ajar are in the menu whenever "
                          "you want them.")
    lay.addStretch(1)

    def go(i):
        i = max(0, min(stack.count() - 1, i))
        stack.setCurrentIndex(i)
        side.setCurrentRow(i)
        back.setEnabled(i > 0)
        nxt.setText("Finish" if i == stack.count() - 1 else "Next")

    def next_page():
        if stack.currentIndex() == stack.count() - 1:
            os.makedirs(os.path.dirname(DONE), exist_ok=True)
            with open(DONE, "w") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M\n"))
            win.close()
        else:
            go(stack.currentIndex() + 1)
    side.currentRowChanged.connect(lambda i: stack.setCurrentIndex(i))
    back.clicked.connect(lambda: go(stack.currentIndex() - 1))
    nxt.clicked.connect(next_page)
    go(start_page)
    win.show()
    ui.log_event("window", "welcome", page=start_page)
    return qw.QApplication.instance().exec()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Welcome to Ajar: language, keyboard, desktop, look, and files from Windows or Mac.")
    ap.add_argument("--first-start", action="store_true", help="show only if it hasn't been finished before")
    ap.add_argument("--page", type=int, default=0, help="open on this page (0 = first)")
    ap.add_argument("--scan", action="store_true", help="list Windows and Mac accounts on the drives")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--import-from", metavar="DEVICE_OR_FOLDER")
    ap.add_argument("--user", help="with --import-from: whose files")
    ap.add_argument("--folders", help="with --import-from: comma-separated, e.g. Documents,Pictures")
    ap.add_argument("--no-bookmarks", action="store_true")
    ap.add_argument("--set-language", metavar="LOCALE")
    ap.add_argument("--set-keyboard", metavar="LAYOUT")
    a = ap.parse_args(argv)
    if a.set_language:
        errs = set_language(a.set_language)
        print("\n".join(errs) or "Done.")
        return 1 if errs else 0
    if a.set_keyboard:
        errs = set_keyboard(a.set_keyboard)
        print("\n".join(errs) or "Done.")
        return 1 if errs else 0
    if a.scan:
        out = []
        for d in drives():
            try:
                mp = mount_ro(d["path"])
            except RuntimeError as e:
                out.append({"drive": d, "error": str(e)})
                continue
            out.append({"drive": d, "mounted_at": mp, "accounts": find_accounts(mp)})
        print(json.dumps(out, indent=1))
        return 0
    if a.import_from:
        root = a.import_from if os.path.isdir(a.import_from) else mount_ro(a.import_from)
        accs = [x for x in find_accounts(root) if not a.user or x["user"] == a.user]
        if not accs:
            print("No Windows or Mac account found there.")
            return 1
        folders = a.folders.split(",") if a.folders else None
        res = [import_account(x, folders, not a.no_bookmarks) for x in accs]
        print(json.dumps(res, indent=1))
        return 0 if all(not r["errors"] for r in res) else 2
    if a.first_start and os.path.exists(DONE):
        return 0
    return window(a.page)
