#!/usr/bin/env python3
"""Download the Mac apps and the Android app used by the phase 6 test.

Run on the test runner (not inside Ajar). Each file comes from the
project's own download site or its official GitHub releases. Nothing here is
put into Ajar's image; these files only exist on the test machine. A file
that can't be downloaded is recorded as such, so the results table still
lists it.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from pathlib import Path

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "test-apps")
UA = {"User-Agent": "ajar-os-ci-test"}
LIMIT = 700 * 1024 * 1024


def get(url, raw=False):
    h = dict(UA)
    if "api.github.com" in url and os.environ.get("GH_TOKEN"):
        h["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60) as r:
        data = r.read()
        return (data, r.geturl()) if raw else data.decode("utf-8", "replace")


def gh(repo, pattern):
    rel = json.loads(get(f"https://api.github.com/repos/{repo}/releases/latest"))
    for a in rel["assets"]:
        if re.search(pattern, a["name"]):
            return a["browser_download_url"]
    raise RuntimeError(f"no asset matching {pattern} in {repo} {rel.get('tag_name')}")


def vlc(arch):
    page = get("https://get.videolan.org/vlc/last/macosx/")
    name = re.search(rf'href="(vlc-[0-9.]+-{arch}\.dmg)"', page).group(1)
    return "https://get.videolan.org/vlc/last/macosx/" + name


def python_pkg():
    page = get("https://www.python.org/downloads/macos/")
    return re.search(r'href="(https://www\.python\.org/ftp/python/[0-9.]+/python-[0-9.]+-macos11\.pkg)"', page).group(1)


APPS = [
    ("Firefox", "firefox.dmg", "", lambda: "https://download.mozilla.org/?product=firefox-latest-ssl&os=osx&lang=en-US"),
    ("VLC (Intel)", "vlc-intel64.dmg", "", lambda: vlc("intel64")),
    ("VLC (Apple silicon)", "vlc-arm64.dmg", "arm64-only", lambda: vlc("arm64")),
    ("KeePassXC (Intel)", "keepassxc-x86_64.dmg", "", lambda: gh("keepassxreboot/keepassxc", r"x86_64\.dmg$")),
    ("KeePassXC (Apple silicon)", "keepassxc-arm64.dmg", "arm64-only", lambda: gh("keepassxreboot/keepassxc", r"arm64\.dmg$")),
    ("Transmission", "transmission.dmg", "", lambda: gh("transmission/transmission", r"\.dmg$")),
    ("Rectangle", "rectangle.dmg", "", lambda: gh("rxhanson/Rectangle", r"\.dmg$")),
    ("Maccy", "maccy.zip", "", lambda: gh("p0deje/Maccy", r"\.zip$")),
    ("AltTab", "alttab.zip", "", lambda: gh("lwouis/alt-tab-macos", r"\.zip$")),
    ("Audacity", "audacity-x86_64.dmg", "", lambda: gh("audacity/audacity", r"macOS.*x86_64\.dmg$")),
    ("HandBrake", "handbrake.dmg", "", lambda: gh("HandBrake/HandBrake", r"HandBrake-[0-9.]+\.dmg$")),
    ("iTerm2", "iterm2.zip", "", lambda: "https://iterm2.com/downloads/stable/latest"),
    ("Stats", "stats.dmg", "", lambda: gh("exelban/stats", r"\.dmg$")),
    ("Python (installer package)", "python.pkg", "pkg", python_pkg),
]


def download(url, dest):
    h = dict(UA)
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=120) as r, open(dest, "wb") as f:
        size = 0
        while chunk := r.read(1 << 20):
            size += len(chunk)
            if size > LIMIT:
                raise RuntimeError("bigger than 700 MB, skipped")
            f.write(chunk)
        return r.geturl(), size


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    listing = []
    for name, fname, kind, resolve in APPS:
        e = {"name": name, "file": fname, "kind": kind, "url": ""}
        try:
            e["url"] = resolve()
            final, size = download(e["url"], OUT / fname)
            e.update(url=final, bytes=size)
            print(f"ok   {name}: {size} bytes from {final}")
        except Exception as ex:  # noqa: BLE001
            e["error"] = f"{type(ex).__name__}: {ex}"
            (OUT / fname).unlink(missing_ok=True)
            print(f"FAIL {name}: {e['error']}")
        listing.append(e)
    try:
        final, size = download("https://f-droid.org/F-Droid.apk", OUT / "F-Droid.apk")
        print(f"ok   F-Droid: {size} bytes from {final}")
    except Exception as ex:  # noqa: BLE001
        print(f"FAIL F-Droid: {ex}")
    (OUT / "apps.json").write_text(json.dumps(listing, indent=1))


if __name__ == "__main__":
    main()
