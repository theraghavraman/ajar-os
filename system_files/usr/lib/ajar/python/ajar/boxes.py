"""Distrobox compatibility boxes, one per Linux family."""
import configparser
import os
import shlex
import subprocess

from . import common, ui

CONFIG = "/usr/share/ajar/boxes.ini"

DEFAULTS = {
    "debian": ("ajar-debian", "quay.io/toolbx-images/debian-toolbox:13", "Debian"),
    "ubuntu": ("ajar-ubuntu", "docker.io/library/ubuntu:26.04", "Ubuntu"),
    "fedora": ("ajar-fedora", "registry.fedoraproject.org/fedora-toolbox:45", "Fedora"),
    "arch": ("ajar-arch", "quay.io/toolbx/arch-toolbox:latest", "Arch Linux"),
    "opensuse": ("ajar-opensuse", "registry.opensuse.org/opensuse/tumbleweed:latest", "openSUSE"),
    "alpine": ("ajar-alpine", "docker.io/library/alpine:latest", "Alpine"),
    "void": ("ajar-void", "ghcr.io/void-linux/void-glibc-full:latest", "Void Linux"),
}

# Commands that list which package owns a file, per family.
OWNER = {
    "debian": "dpkg -S {f} | cut -d: -f1",
    "ubuntu": "dpkg -S {f} | cut -d: -f1",
    "fedora": "rpm -qf --qf '%{{NAME}}\\n' {f}",
    "opensuse": "rpm -qf --qf '%{{NAME}}\\n' {f}",
    "arch": "pacman -Qoq {f}",
    "alpine": "apk info -Wq {f} | head -1 | sed 's/-[0-9].*//'",
    "void": "xbps-query -o {f} | cut -d: -f1 | sed 's/-[0-9].*//'",
}

REMOVE = {
    "debian": "sudo apt-get remove -y {p}",
    "ubuntu": "sudo apt-get remove -y {p}",
    "fedora": "sudo dnf remove -y {p}",
    "opensuse": "sudo zypper --non-interactive remove {p}",
    "arch": "sudo pacman -R --noconfirm {p}",
    "alpine": "sudo apk del {p}",
    "void": "sudo xbps-remove -y {p}",
}

UPGRADE = {
    "debian": "sudo apt-get update && sudo DEBIAN_FRONTEND=noninteractive apt-get upgrade -y",
    "ubuntu": "sudo apt-get update && sudo DEBIAN_FRONTEND=noninteractive apt-get upgrade -y",
    "fedora": "sudo dnf upgrade -y",
    "opensuse": "sudo zypper --non-interactive dup",
    "arch": "sudo pacman -Syu --noconfirm",
    "alpine": "sudo apk upgrade",
    "void": "sudo xbps-install -Suy",
}

SEARCH = {
    "debian": "apt-cache search --names-only {q} | head -40",
    "ubuntu": "apt-cache search --names-only {q} | head -40",
    "fedora": "dnf -q search {q} 2>/dev/null | grep -v '^Matched' | head -40",
    "arch": "pacman -Ss {q} | paste - - | head -40",
    "opensuse": "zypper -q search {q} | tail -n +4 | head -40",
    "alpine": "apk search -d {q} | head -40",
    "void": "xbps-query -Rs {q} | head -40",
}

INSTALL_NAME = {
    "debian": "sudo apt-get update -qq && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y {p}",
    "ubuntu": "sudo apt-get update -qq && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y {p}",
    "fedora": "sudo dnf install -y {p}",
    "opensuse": "sudo zypper --non-interactive install {p}",
    "arch": "sudo pacman -Sy --needed --noconfirm {p}",
    "alpine": "sudo apk add {p}",
    "void": "sudo xbps-install -Sy {p}",
}


def boxes():
    data = dict(DEFAULTS)
    cfg = configparser.ConfigParser()
    if cfg.read(CONFIG):
        for family in cfg.sections():
            s = cfg[family]
            data[family] = (s.get("name", f"ajar-{family}"), s.get("image"), s.get("label", family))
    return data


def info(family):
    return boxes()[family]


def exists(family):
    name = info(family)[0]
    return subprocess.run(["podman", "container", "exists", name]).returncode == 0


def ensure(family, interactive_reason=None):
    if exists(family):
        return True
    name, image, label = info(family)
    registry = image.split("/")[0]
    ok, _ = ui.ask(f"box-create-{family}", f"Set up {label} support?",
                   (interactive_reason + "\n\n" if interactive_reason else "") +
                   f"Ajar keeps apps from {label} in their own box, so they can't break "
                   f"the system. The first time, this downloads {label} (usually 100 to 500 MB) "
                   f"from its official source ({registry}).",
                   details=f"Box name: {name}\nImage: {image}", yes="Set it up", no="Cancel")
    if not ok:
        return False
    rc, out = ui.run_with_progress(
        f"box-create-{family}", f"Setting up {label}",
        f"Downloading and preparing {label}. This takes a few minutes the first time.",
        ["sh", "-c", f"distrobox create --yes --pull --name {shlex.quote(name)} "
                     f"--image {shlex.quote(image)} && distrobox enter {shlex.quote(name)} -- true"])
    if rc != 0:
        ui.message(f"box-create-failed-{family}", f"Couldn't set up {label}",
                   f"Ajar couldn't download or start {label}. Check your internet connection "
                   "and try again.", details=out[-4000:], level="error")
        return False
    return True


def run(family, script, capture=True):
    name = info(family)[0]
    cmd = ["distrobox", "enter", "--name", name, "--", "sh", "-c", script]
    if capture:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                           errors="replace")
        return p.returncode, p.stdout
    return subprocess.run(cmd).returncode, ""


def run_with_progress(family, dialog_id, title, text, script):
    name = info(family)[0]
    return ui.run_with_progress(dialog_id, title, text,
                                ["distrobox", "enter", "--name", name, "--", "sh", "-c", script])


def snapshot(family):
    """Desktop files and programs currently in the box."""
    rc, out = run(family, "ls -1 /usr/share/applications/*.desktop 2>/dev/null; echo ---; "
                          "ls -1 /usr/bin 2>/dev/null")
    desk, _, bins = out.partition("---")
    return set(desk.split()), set(bins.split())


def export_new(family, before, after_snap=None):
    """Export apps added since `before` to the host menu.  Returns
    (desktop files on the host, exported program paths)."""
    name = info(family)[0]
    after = after_snap or snapshot(family)
    new_desk = sorted(after[0] - before[0])
    new_bins = sorted(after[1] - before[1])
    exported = []
    for d in new_desk:
        de_rc, content = run(family, f"cat {shlex.quote(d)}")
        if "NoDisplay=true" in content:
            continue
        rc, _ = run(family, f"distrobox-export --app {shlex.quote(d)}")
        host = os.path.join(common.APPS_MENU, f"{name}-{os.path.basename(d)}")
        if rc == 0 and os.path.exists(host):
            exported.append(host)
    bins = []
    if not exported:
        os.makedirs(os.path.join(common.HOME, ".local/bin"), exist_ok=True)
        for b in new_bins[:20]:
            rc, _ = run(family, f"distrobox-export --bin /usr/bin/{shlex.quote(b)} "
                                f"--export-path {shlex.quote(os.path.join(common.HOME, '.local/bin'))}")
            if rc == 0:
                bins.append(os.path.join(common.HOME, ".local/bin", b))
    common.refresh_menu()
    return exported, bins


def owner_of(family, path):
    rc, out = run(family, OWNER[family].format(f=shlex.quote(path)) + " 2>/dev/null")
    return out.strip().splitlines()[0] if rc == 0 and out.strip() else None


def unexport(family, desktop_files, bins):
    name = info(family)[0]
    for host in desktop_files:
        base = os.path.basename(host)
        app = base[len(name) + 1:] if base.startswith(name + "-") else base
        run(family, f"distrobox-export --app /usr/share/applications/{shlex.quote(app)} --delete")
        if os.path.exists(host):
            os.unlink(host)
    for b in bins:
        if os.path.exists(b):
            os.unlink(b)
    common.refresh_menu()
