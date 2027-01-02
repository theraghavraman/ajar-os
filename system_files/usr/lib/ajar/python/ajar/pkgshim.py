"""ajar-pkg: make apt, dnf, pacman, zypper, apk and xbps work in the
terminal by running them in the matching compatibility box."""
import os
import shlex
import sys

from . import boxes, common, ui

TOOLS = {
    "apt": "ubuntu", "apt-get": "ubuntu", "apt-cache": "ubuntu", "dpkg": "ubuntu",
    "dnf": "fedora", "yum": "fedora",
    "pacman": "arch", "yay": "arch", "paru": "arch",
    "zypper": "opensuse", "apk": "alpine",
    "xbps-install": "void", "xbps-remove": "void", "xbps-query": "void",
}
NO_SUDO = {"yay", "paru", "apt-cache", "xbps-query"}
CHANGING = {"install", "add", "remove", "purge", "autoremove", "del", "erase", "reinstall",
            "in", "rm", "localinstall", "upgrade", "dist-upgrade", "full-upgrade", "dup", "up"}
# words that change packages for one family only ("update" only refreshes
# the package lists for apt and apk, but upgrades for dnf and zypper)
CHANGING_FOR = {
    "dnf": {"swap", "update", "downgrade", "distro-sync", "distrosync", "dsync"},
    "yum": {"swap", "update", "downgrade", "distro-sync"},
    "zypper": {"update", "patch", "install-new-recommends", "inr"},
}
DPKG_CHANGING = {"-i", "--install", "-r", "--remove", "-P", "--purge", "--unpack", "--configure"}

# pacman's long options, as the letter of the short one
PACMAN_OPS = {"sync": "S", "remove": "R", "upgrade": "U", "query": "Q", "files": "F",
              "database": "D", "deptest": "T", "version": "V", "help": "h"}
PACMAN_MODS = {"search": "s", "info": "i", "list": "l", "groups": "g", "print": "p", "refresh": "y",
               "sysupgrade": "u", "clean": "c", "downloadonly": "w"}


def _pacman_changes(tool, args):
    """pacman (and yay/paru, which take the same options): -R and -U always
    change packages; -S does unless it only searches, shows, lists, prints,
    cleans the cache, downloads or refreshes the package lists."""
    op, mods, targets = None, set(), []
    rest = iter(args)
    for a in rest:
        if a == "--":
            targets += list(rest)
            break
        if a.startswith("--"):
            word = a[2:].split("=", 1)[0]
            if word in PACMAN_OPS and op is None:
                op = PACMAN_OPS[word]
            elif word in PACMAN_MODS:
                mods.add(PACMAN_MODS[word])
        elif a.startswith("-") and len(a) > 1:
            for c in a[1:]:
                if c in "SRUQFDTVh" and op is None:
                    op = c
                else:
                    mods.add(c)
        else:
            targets.append(a)
    if op is None:
        # yay/paru alone upgrade everything; "yay NAME" searches and installs
        return tool in ("yay", "paru")
    if op in "RU":
        return "p" not in mods
    if op == "S":
        if mods & set("silgpcw"):
            return False
        return bool(targets) or "u" in mods
    return False


def changes_packages(tool, args):
    if tool in ("pacman", "yay", "paru"):
        return _pacman_changes(tool, args)
    if tool in ("xbps-install", "xbps-remove"):
        return True
    if tool == "dpkg":
        return any(a in DPKG_CHANGING or a.split("=", 1)[0] in DPKG_CHANGING for a in args)
    words = CHANGING | CHANGING_FOR.get(tool, set())
    return any(a in words for a in args)


def ensure_aur_helper(tool):
    rc, _ = boxes.run("arch", f"command -v {tool}")
    if rc == 0:
        return True
    ok, _ = ui.ask("aur-helper", "Set up the AUR?",
                   "AUR packages are written by Arch users and are not checked by Arch Linux. "
                   f"Ajar will install the {tool} helper from the AUR in the Arch box.",
                   yes="Set it up", no="Cancel")
    if not ok:
        return False
    script = (f"sudo pacman -Sy --needed --noconfirm base-devel git && d=$(mktemp -d) && "
              f"git clone https://aur.archlinux.org/{tool}-bin.git \"$d\" && cd \"$d\" && "
              "makepkg -si --noconfirm")
    rc, _ = boxes.run("arch", script, capture=False)
    return rc == 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in TOOLS:
        print("usage: ajar-pkg TOOL [ARGS...]  (TOOL: " + ", ".join(sorted(TOOLS)) + ")",
              file=sys.stderr)
        return 2
    tool, args = argv[0], argv[1:]
    family = TOOLS[tool]
    label = boxes.info(family)[2]
    if not boxes.exists(family):
        os.environ.setdefault("AJAR_PREFER_TERMINAL", "1")
        if not boxes.ensure(family, f"On Ajar, {tool} installs programs in a {label} box."):
            return 1
    if tool in ("yay", "paru") and not ensure_aur_helper(tool):
        return 1
    changing = changes_packages(tool, args)
    before = boxes.snapshot(family) if changing else None
    prefix = "" if tool in NO_SUDO else "sudo "
    print(f"[Ajar] Running {tool} in the {label} box.", file=sys.stderr)
    rc, _ = boxes.run(family, prefix + " ".join(shlex.quote(x) for x in [tool] + args), capture=False)
    if changing:
        after = boxes.snapshot(family)
        desktops, bins = boxes.export_new(family, before, after)
        for d in desktops:
            de = common.read_desktop(d)
            name = de.get("Name", os.path.basename(d))
            inner = "/usr/share/applications/" + os.path.basename(d)[len(boxes.info(family)[0]) + 1:]
            common.add_to_registry({"id": common.unique_id(family, name), "name": name,
                                    "kind": "box", "box": family,
                                    "package": boxes.owner_of(family, inner),
                                    "desktop_files": [d], "bins": []})
            print(f"[Ajar] Added to your app menu: {name}", file=sys.stderr)
        gone = before[0] - after[0]
        if gone:
            items = common.load_registry()
            for item in items:
                if item.get("box") != family:
                    continue
                inner_names = {"/usr/share/applications/" + os.path.basename(d)[len(boxes.info(family)[0]) + 1:]
                               for d in item.get("desktop_files", [])}
                if inner_names and inner_names <= gone:
                    boxes.unexport(family, item.get("desktop_files", []), item.get("bins", []))
                    common.remove_from_registry(item["id"])
                    print(f"[Ajar] Removed from your app menu: {item['name']}", file=sys.stderr)
        if bins and not desktops:
            print("[Ajar] New commands: " + ", ".join(os.path.basename(b) for b in bins),
                  file=sys.stderr)
    return rc
