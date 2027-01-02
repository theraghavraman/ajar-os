"""AJAR-05: which package-manager commands change packages (and so get
Ajar's snapshot / app-menu handling)."""
import pytest

CHANGING = [
    "pacman -Rns pkg", "pacman -Rs pkg", "pacman -R pkg", "pacman -Rsc pkg", "pacman -Rdd pkg",
    "pacman --remove pkg", "pacman --remove --recursive pkg",
    "pacman -S pkg", "pacman -Syu", "pacman -Syyu", "pacman -Su", "pacman -Sy pkg",
    "pacman --sync pkg", "pacman --sync --refresh --sysupgrade", "pacman -U ./pkg.tar.zst",
    "pacman --upgrade ./pkg.tar.zst", "yay", "yay -S pkg", "paru -Rns pkg", "yay pkg",
    "dnf install pkg", "dnf -y install pkg", "dnf swap a b", "dnf update", "dnf downgrade pkg",
    "dnf distro-sync", "yum update", "dnf remove pkg",
    "zypper update", "zypper up", "zypper in pkg", "zypper -n install pkg", "zypper dup", "zypper rm pkg",
    "zypper patch",
    "apt install pkg", "apt-get -y install pkg", "apt remove pkg", "apt full-upgrade", "apt autoremove",
    "dpkg -i x.deb", "dpkg --install x.deb", "dpkg -r pkg", "dpkg -P pkg", "dpkg --purge pkg",
    "apk add pkg", "apk del pkg", "xbps-install -S pkg", "xbps-remove pkg",
]

READ_ONLY = [
    "pacman -Q", "pacman -Qi pkg", "pacman -Qs foo", "pacman -Ql pkg", "pacman -Ss foo", "pacman -Si pkg",
    "pacman -Sl", "pacman -Sg", "pacman -Fy", "pacman -F foo", "pacman --query --info pkg",
    "pacman --sync --search foo", "pacman -Sy", "pacman -Sc", "pacman -Syuw", "pacman -Sp pkg",
    "pacman -Rp pkg", "pacman -Dk", "pacman -T pkg", "pacman -V", "yay -Ss foo", "yay -Qi pkg",
    "dnf list", "dnf list installed", "dnf info pkg", "dnf search foo", "dnf repoquery pkg",
    "dnf check-update", "zypper search foo", "zypper se foo", "zypper info pkg", "zypper refresh",
    "apt list --installed", "apt show pkg", "apt search foo", "apt update", "apt-cache policy pkg",
    "dpkg -l", "dpkg -L pkg", "dpkg -s pkg", "apk info", "apk search foo", "apk update",
    "xbps-query -Rs foo",
]


@pytest.fixture
def shim(load):
    return load("pkgshim")


@pytest.mark.parametrize("cmd", CHANGING)
def test_changing(shim, cmd):
    tool, *args = cmd.split()
    assert shim.changes_packages(tool, args) is True


@pytest.mark.parametrize("cmd", READ_ONLY)
def test_read_only(shim, cmd):
    tool, *args = cmd.split()
    assert shim.changes_packages(tool, args) is False
