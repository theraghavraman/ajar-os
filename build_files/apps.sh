#!/usr/bin/bash
# Phase 2: apps and tools so that almost any app or file opens on
# double-click.  Everything here is free software from Fedora's own
# repositories (licences: see LICENSES.md), except umu-launcher, which is
# downloaded from its official GitHub release and checked against a
# fixed checksum.
set -xeuo pipefail

UMU_VERSION=1.4.4
UMU_SHA256=eb590691841f7fad3fc3ad8fd5db4ccb87849fe7948e62b28ece7a4ee48cc851

packages=(
    # Windows programs: Wine with its .NET (Mono) and web (Gecko) parts,
    # winetricks, and tools to read program details and icons.
    wine wine-mono mingw32-wine-gecko mingw64-wine-gecko winetricks
    python3-pefile icoutils
    # Our helper apps (Qt), and tools the Universal Installer uses to read
    # packages without installing them.
    python3-pyqt6 dpkg binutils squashfs-tools fuse-libs
    # Documents (Microsoft Office, OpenDocument, Apple iWork), PDF, e-books
    libreoffice-writer libreoffice-calc libreoffice-impress libreoffice-draw
    libreoffice-base libreoffice-kf6 libreoffice-langpack-en
    okular
    # Images, video, audio
    gwenview haruna elisa-player
    # 3D models, databases, email, subtitles, torrents, USB writer, web
    f3d sqlitebrowser thunderbird aegisub ktorrent mediawriter firefox
)
dnf5 -y install --setopt=install_weak_deps=False "${packages[@]}"
# Gaupol opens WebVTT and ASS/SSA subtitles; Aegisub opened them empty in the
# phase 2 test (only .srt loaded). Optional: skipped if Fedora drops it.
dnf5 -y install --setopt=install_weak_deps=False --skip-unavailable gaupol

# umu-launcher (runs games with Proton). Not packaged by Fedora 45.
tmp=$(mktemp -d)
curl -fsSL --retry 3 -o "$tmp/umu.tar" \
    "https://github.com/Open-Wine-Components/umu-launcher/releases/download/${UMU_VERSION}/umu-launcher-${UMU_VERSION}-zipapp.tar"
echo "${UMU_SHA256}  $tmp/umu.tar" | sha256sum -c -
mkdir -p /usr/lib/ajar/umu
tar -xf "$tmp/umu.tar" -C /usr/lib/ajar/umu
umu_run=$(find /usr/lib/ajar/umu -name umu-run -type f | head -1)
test -n "$umu_run"
chmod 755 "$umu_run"
ln -sf "$umu_run" /usr/bin/umu-run
rm -rf "$tmp"

# 32-bit Windows programs: Wine's 32-bit Windows libraries must be patched
# in memory after loading ("text relocations"). SELinux only allows that for
# libraries labelled textrel_shlib_t, so label them that way (tested in the
# phase 2 VM test: with the default lib_t label 32-bit programs hang).
wow64=$(dirname "$(rpm -ql wine-core | grep -E '/i386-windows/ntdll\.dll$' | head -1)")
[ -n "$wow64" ] && [ "$wow64" != . ]
cil=$(mktemp -d)/ajar_wine32.cil
cat > "$cil" <<CIL
(filecon "${wow64}(/.*)?" any (system_u object_r textrel_shlib_t ((s0) (s0))))
; If the label above is not applied when the image is deployed, this rule
; still lets programs without an SELinux confinement (unconfined_t, which is
; how desktop apps run) patch loaded libraries, as Wine's 32-bit side needs.
(allow unconfined_t lib_t (file (execmod)))
; On Fedora Atomic, /usr is a composefs (overlay) mount. The kernel checks the
; backing file with the credentials of whoever mounted it at boot (kernel_t),
; so that context needs the same permission (seen in the phase 2 VM test).
(allow kernel_t lib_t (file (execmod)))
CIL
cat "$cil"
semodule --noreload --verbose --install "$cil"
semodule --list-modules | grep ajar_wine32
matchpathcon "${wow64}/ntdll.dll" || true
grep -F "$wow64" /etc/selinux/targeted/contexts/files/file_contexts

# Our file types, menu cache and default apps.
update-mime-database /usr/share/mime
update-desktop-database /usr/share/applications
/ctx/default-apps.sh /ctx/default-apps.txt

# Record versions for STATUS.md and the tests.
rpm -q --qf '%{NAME} %{VERSION}-%{RELEASE}\n' "${packages[@]}" > /usr/share/ajar/phase2-packages.txt
echo "umu-launcher ${UMU_VERSION}" >> /usr/share/ajar/phase2-packages.txt
