"""Disk facts and install plans for Ajar's installer (ajar-installer).

Nothing here changes a disk. It reads what is on each disk, and turns the
person's choices into a kickstart file for Fedora's installer (Anaconda),
which does the actual work. The rules from Ajar's brief:
  - never choose or erase a disk by itself: a disk is only ever used after
    the person picked it and confirmed;
  - show each disk's name, size and contents before asking;
  - offer erase, install beside another system, or manual partitioning,
    with optional encryption.
"""
from __future__ import annotations

import json
import os
import re
import subprocess

MIN_BYTES = 40 * 1000**3          # room Ajar needs: the 6 GB system, updates and personal files
GB = 1000**3


def _run(args, timeout=60, root=False):
    if root and os.geteuid() != 0:
        args = ["sudo", "-n", *args]   # the live USB's user may do this without a password
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def human(n: int) -> str:
    if n >= 1000 * GB:
        return f"{n / 1000**4:.1f} TB"
    if n >= GB:
        return f"{n / GB:.0f} GB" if n >= 10 * GB else f"{n / GB:.1f} GB"
    return f"{n / 1000**2:.0f} MB"


FS_NAMES = {
    "ntfs": "NTFS (Windows)", "vfat": "FAT", "exfat": "exFAT", "ext4": "ext4", "ext3": "ext3", "ext2": "ext2",
    "btrfs": "Btrfs", "xfs": "XFS", "f2fs": "F2FS", "apfs": "APFS (Mac)", "hfsplus": "HFS+ (Mac)",
    "crypto_LUKS": "encrypted (LUKS)", "BitLocker": "encrypted (BitLocker)", "swap": "swap",
    "LVM2_member": "LVM", "linux_raid_member": "RAID member", "zfs_member": "ZFS",
}


def live_disks() -> set[str]:
    """The disk(s) the live USB itself runs from: never offered."""
    found = set()
    for mp in ("/run/initramfs/live", "/run/initramfs/isoscan", "/run/rootfsbase"):
        src = _run(["findmnt", "-no", "SOURCE", mp]).strip()
        if src.startswith("/dev/"):
            parent = _run(["lsblk", "-no", "PKNAME", src]).strip().splitlines()
            found.add("/dev/" + parent[0] if parent and parent[0] else src)
    # The ISO itself, by its label
    for line in _run(["lsblk", "-rpno", "PATH,PKNAME,LABEL"]).splitlines():
        parts = line.split(" ")
        if len(parts) >= 3 and parts[2].startswith("Ajar"):
            found.add(parts[1] or parts[0])
    return found


def os_prober() -> dict[str, str]:
    """partition path -> name of the system found on it (Windows, other Linux, macOS)."""
    found = {}
    for line in _run(["os-prober"], timeout=180, root=True).splitlines():
        parts = line.split(":")
        if len(parts) >= 2:
            dev = parts[0].split("@")[0]
            found[dev] = parts[1] or parts[2] if len(parts) > 2 else parts[1]
    return found


def free_bytes(path: str, size: int, has_table: bool) -> int:
    """The largest single unused region of the disk, in bytes.

    Only one region counts: Anaconda puts the new partitions into one gap, so
    two 20 GB gaps are not 40 GB of room."""
    if not has_table:
        return size
    out = _run(["sfdisk", "--list-free", "--bytes", path], root=True)
    m = re.search(r"Units: sectors of \d+ \* (\d+) = ", out)
    sector = int(m.group(1)) if m else 512
    largest = 0
    for line in out.splitlines():
        cols = line.split()
        # Start End Sectors Size
        if len(cols) >= 4 and cols[0].isdigit() and cols[2].isdigit():
            gap = int(cols[3]) if cols[3].isdigit() else int(cols[2]) * sector
            largest = max(largest, gap)
    return largest


def disks(lsblk_json: str | None = None, prober: dict | None = None, live: set | None = None) -> list[dict]:
    """Every disk Ajar could be installed on, with what is on it."""
    if lsblk_json is None:
        lsblk_json = _run(["lsblk", "-J", "-b", "-o",
                           "NAME,PATH,SIZE,MODEL,SERIAL,TRAN,TYPE,RM,RO,PTTYPE,FSTYPE,LABEL,PARTLABEL,MOUNTPOINTS"])
    data = json.loads(lsblk_json or '{"blockdevices": []}')
    prober = os_prober() if prober is None else prober
    live = live_disks() if live is None else live
    result = []
    for d in data.get("blockdevices", []):
        if d.get("type") != "disk" or str(d.get("ro")) in ("1", "True", "true"):
            continue
        name = d.get("name", "")
        if name.startswith(("zram", "loop", "sr", "ram")):
            continue
        size = int(d.get("size") or 0)
        parts = []
        for c in d.get("children") or []:
            fs = c.get("fstype") or ""
            parts.append({
                "path": c.get("path"),
                "size": int(c.get("size") or 0),
                "fstype": fs,
                "kind": FS_NAMES.get(fs, fs or "unknown"),
                "label": c.get("label") or c.get("partlabel") or "",
                "system": prober.get(c.get("path"), ""),
                "mounted": [m for m in (c.get("mountpoints") or []) if m],
            })
        has_table = bool(d.get("pttype")) or bool(parts)
        free = free_bytes(d["path"], size, has_table) if lsblk_json is None or "free" not in d else int(d["free"])
        model = (d.get("model") or "").strip() or "Disk"
        tran = {"usb": "USB", "nvme": "NVMe", "sata": "SATA", "virtio": "virtual", "mmc": "memory card"}.get(
            d.get("tran") or "", d.get("tran") or "")
        disk = {
            "path": d["path"], "name": name, "model": model, "serial": (d.get("serial") or "").strip(),
            "size": size, "connection": tran, "removable": str(d.get("rm")) in ("1", "True", "true"),
            "table": d.get("pttype") or "", "partitions": parts, "free": free,
            "systems": sorted({p["system"] for p in parts if p["system"]}),
            "is_live_usb": d["path"] in live,
        }
        disk["title"] = f"{model} ({human(size)})"
        disk["by_id"] = by_id(d["path"])
        result.append(disk)
    return result


def by_id(path: str) -> str:
    """A stable name for the disk (the kickstart must name exactly this disk)."""
    d = "/dev/disk/by-id"
    try:
        names = sorted(os.listdir(d))
    except OSError:
        return path
    best = None
    for n in names:
        if "-part" in n:
            continue
        if os.path.realpath(os.path.join(d, n)) == os.path.realpath(path):
            if best is None or n.startswith(("nvme-eui", "wwn-")) is False:
                best = n
    return f"disk/by-id/{best}" if best else path


def describe(disk: dict) -> str:
    """Plain words for what is on the disk, shown before anything is chosen."""
    lines = [f"{disk['title']}" + (f", {disk['connection']}" if disk["connection"] else "") + f" ({disk['path']})"]
    if not disk["partitions"]:
        lines.append("Empty: no partitions." if not disk["table"] else "No partitions.")
    for p in disk["partitions"]:
        bits = [human(p["size"]), p["kind"]]
        if p["label"]:
            bits.insert(0, f"“{p['label']}”")
        if p["system"]:
            bits.append(f"has {p['system']}")
        lines.append("• " + ", ".join(bits))
    if disk["partitions"] and disk["free"] >= GB:
        lines.append(f"• {human(disk['free'])} not used (the largest unused piece)")
    return "\n".join(lines)


def can_install_beside(disk: dict) -> tuple[bool, str]:
    if not disk["partitions"]:
        return False, "This disk is empty, so there is nothing to keep. Choose “Erase this disk”."
    if disk["free"] >= MIN_BYTES:
        return True, f"Ajar will use the {human(disk['free'])} that is not used, and keep everything else."
    return False, (f"Ajar needs {human(MIN_BYTES)} of unused space in one piece on this disk, and the largest "
                   f"unused piece is {human(disk['free'])}. You can make room by shrinking or moving a partition "
                   "in KDE Partition Manager, then check again.")


_LAYOUT = re.compile(r"[A-Za-z0-9_-]+")
_KEYMAP = re.compile(r"[A-Za-z0-9_.-]+")
_LANG = re.compile(r"[A-Za-z]{2,3}(_[A-Za-z]{2})?(\.[A-Za-z0-9-]+)?(@[A-Za-z0-9]+)?")


def parse_localectl(text: str) -> dict:
    """Language and keyboard from `localectl status` output; unset values are None."""
    found = {"lang": None, "layout": None, "variant": None, "vckeymap": None}
    keys = {"VC Keymap": "vckeymap", "X11 Layout": "layout", "X11 Variant": "variant"}
    for line in text.splitlines():
        name, _, value = line.strip().partition(":")
        value = value.strip()
        if name == "System Locale" and "LANG=" in value:
            found["lang"] = value.split("LANG=", 1)[1].split()[0]
        elif name in keys and value and value not in ("(unset)", "n/a"):
            # several layouts are listed with commas; the first is the one in use
            found[keys[name]] = value.split(",")[0].strip() or None
    return found


def live_locale() -> dict:
    """The live session's language and keyboard: what the person chose in the
    Welcome Center (or the live image's default)."""
    return parse_localectl(_run(["localectl", "status"]))


def _check(value: str, pattern: re.Pattern, what: str) -> str:
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ValueError(f"not a valid {what}: {value!r}")
    return value


def keyboard_line(kb: dict) -> str:
    """The kickstart keyboard line. The console keymap is what the encrypted
    disk's passphrase prompt uses at start-up, so it is written whenever known."""
    parts = ["keyboard"]
    if kb.get("vckeymap"):
        parts.append("--vckeymap=" + _check(kb["vckeymap"], _KEYMAP, "console keymap"))
    if kb.get("layout"):
        x = _check(kb["layout"], _LAYOUT, "keyboard layout")
        if kb.get("variant"):
            x += f" ({_check(kb['variant'], _LAYOUT, 'keyboard variant')})"
        parts.append(f"--xlayouts='{x}'")
    if len(parts) == 1:
        # TODO(ajar): nothing is set in the live session (AJAR-07 seeds a
        # layout, so this should not happen); US is the only safe guess left.
        parts.append("--vckeymap=us --xlayouts='us'")
    return " ".join(parts)


def kickstart(disk: dict, mode: str, encrypt: bool, passphrase: str = "",
              keyboard: dict | None = None, lang: str | None = None) -> str:
    """Kickstart answers for one install. Only ever names the chosen disk.

    keyboard ({"layout", "variant", "vckeymap"}) and lang default to the live
    session's settings, never to a fixed layout: on an encrypted install the
    start-up passphrase prompt uses this keyboard."""
    if mode not in ("erase", "beside"):
        raise ValueError(mode)
    live = live_locale() if keyboard is None or lang is None else {}
    if keyboard is None:
        keyboard = {k: live.get(k) for k in ("layout", "variant", "vckeymap")}
    if lang is None:
        lang = live.get("lang") or ""
        if lang.split(".")[0] in ("", "C", "POSIX"):
            lang = "en_US.UTF-8"   # C.UTF-8 is not an install language
    target = disk["by_id"]
    lines = [
        "# Written by Ajar's installer for one install; deleted afterwards.",
        "lang " + _check(lang, _LANG, "language"),
        keyboard_line(keyboard),
        "timezone UTC --utc",
        f"ignoredisk --only-use={target}",
    ]
    if mode == "erase":
        lines.append(f"clearpart --all --initlabel --drives={target}")
    else:
        lines.append("clearpart --none")
    auto = "autopart --type=btrfs"
    if encrypt:
        if not passphrase:
            raise ValueError("encryption needs a passphrase")
        q = passphrase.replace("\\", "\\\\").replace('"', '\\"')
        auto += f' --encrypted --luks-version=luks2 --passphrase="{q}"'
    lines += [auto, "xconfig --startxonboot", "rootpw --lock", "firstboot --disable", "%include /usr/share/anaconda/ajar-payload.ks", ""]
    return "\n".join(lines)


def check_untouched(before: list[dict], after: list[dict], chosen: str, mode: str) -> list[str]:
    """Return problems if a disk or partition we said we'd keep has changed."""
    problems = []
    b = {d["path"]: d for d in before}
    for d in after:
        old = b.get(d["path"])
        if not old:
            continue
        if d["path"] != chosen:
            if [(p["path"], p["size"], p["fstype"]) for p in old["partitions"]] != \
               [(p["path"], p["size"], p["fstype"]) for p in d["partitions"]]:
                problems.append(f"{d['path']} changed")
        elif mode == "beside":
            kept = {(p["path"], p["size"], p["fstype"]) for p in d["partitions"]}
            for p in old["partitions"]:
                if (p["path"], p["size"], p["fstype"]) not in kept:
                    problems.append(f"{p['path']} changed")
    return problems


ANACONDA_PROGRESS = re.compile(r"(Installing|Deploying|Configuring|Creating|Running|Generating|Setting up|"
                               r"Writing|Starting|Installation complete)[^\n]*")
