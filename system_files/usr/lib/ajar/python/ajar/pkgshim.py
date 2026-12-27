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


def changes_packages(tool, args):
    if tool in ("pacman", "yay", "paru"):
        for a in args:
            if a.startswith("-") and not a.startswith("--") and any(c in a for c in "SUR") \
                    and not any(c in a[1:] for c in "sQiFg"):
                return True
        return tool in ("yay", "paru") and not args
    if tool in ("xbps-install", "xbps-remove"):
        return True
    return any(a in CHANGING for a in args)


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
