#!/usr/bin/bash
# Build the test files for the phase 2 VM test on an Ubuntu GitHub runner.
# Everything here is made from scratch except: the iWork samples (from
# LibreOffice's own test files, MPL-2.0) and fonts copied from the runner's
# DejaVu package.  Nothing made here is shipped in Ajar.
set -xeuo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=${1:?output dir}
mkdir -p "$out"/{windows,packages,files}
src="$here/src"
work=$(mktemp -d)

# --- Windows programs ----------------------------------------------------
convert -size 64x64 xc:none -fill '#2a6df4' -draw 'roundrectangle 4,4 60,60 12,12' \
    -fill white -draw 'rectangle 26,14 38,50' "$work/icon.png"
icotool -c -o "$work/icon.ico" "$work/icon.png"
# Programs carry an icon, like real ones, so the menu-entry icon can be checked
cp "$src/gui.rc" "$work/hello.rc"
(cd "$work" && x86_64-w64-mingw32-windres hello.rc -O coff -o hello64.res &&
    i686-w64-mingw32-windres hello.rc -O coff -o hello32.res)
x86_64-w64-mingw32-gcc -O2 -DNAME='"hello64"' -o "$out/windows/hello64.exe" "$src/hello.c" "$work/hello64.res"
i686-w64-mingw32-gcc -O2 -DNAME='"hello32"' -o "$out/windows/hello32.exe" "$src/hello.c" "$work/hello32.res"
x86_64-w64-mingw32-gcc -O2 -DNAME='"allowed"' -o "$out/windows/allowed-files.exe" "$src/hello.c"
x86_64-w64-mingw32-gcc -O2 -DNAME='"game"' -o "$out/windows/game.exe" "$src/hello.c"
cp "$src/gui.c" "$src/gui.rc" "$src/installer.wxs" "$work/"
(cd "$work" && x86_64-w64-mingw32-windres gui.rc -O coff -o gui.res &&
    x86_64-w64-mingw32-gcc -O2 -mwindows -o ajartest.exe gui.c gui.res &&
    wixl -a x64 -o ajar-test-app.msi installer.wxs)
cp "$work/ajar-test-app.msi" "$out/windows/"
printf '@echo off\r\nmkdir C:\\ajar-test 2>nul\r\necho ran batch>> C:\\ajar-test\\batch.txt\r\n' > "$out/windows/test.bat"
# A file that looks like a Windows program but isn't one, to test the
# "didn't start" help.
{ printf 'MZ'; head -c 4000 /dev/urandom; } > "$out/windows/broken.exe"

# --- Linux packages: each writes ~/.cache/ajar-test/<kind>.json using jq,
#     which proves the dependency was installed from the distro's repos.
mkapp() {  # mkapp <root> <name> <kind>
    install -d "$1/usr/bin" "$1/usr/share/applications"
    cat > "$1/usr/bin/$2" <<SH
#!/bin/sh
mkdir -p "\$HOME/.cache/ajar-test"
. /etc/os-release
jq -n --arg id "\$ID" --arg kind "$3" '{kind:\$kind, distro:\$id}' > "\$HOME/.cache/ajar-test/$3.json"
SH
    chmod 755 "$1/usr/bin/$2"
    cat > "$1/usr/share/applications/$2.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Ajar Test ${3^^}
Exec=$2
Icon=utilities-terminal
Categories=Utility;
DESK
}
# .deb
d="$work/deb"; mkapp "$d" ajar-test-deb deb
install -d "$d/DEBIAN"
cat > "$d/DEBIAN/control" <<CTRL
Package: ajar-test-deb
Version: 1.0.0
Architecture: all
Maintainer: Ajar tests <tests@example.invalid>
Depends: jq
Description: Test package for the Ajar Universal Installer
CTRL
dpkg-deb --root-owner-group --build "$d" "$out/packages/ajar-test-deb_1.0.0_all.deb"
# .rpm
r="$work/rpm"; mkdir -p "$r"/{BUILD,RPMS,SOURCES,SPECS,SRPMS,root}
mkapp "$r/root" ajar-test-rpm rpm
cat > "$r/SPECS/t.spec" <<SPEC
Name: ajar-test-rpm
Version: 1.0.0
Release: 1
Summary: Test package for the Ajar Universal Installer
License: MIT
BuildArch: noarch
Requires: jq
%description
Test package.
%install
cp -a $r/root/. %{buildroot}/
%files
/usr/bin/ajar-test-rpm
/usr/share/applications/ajar-test-rpm.desktop
SPEC
rpmbuild --define "_topdir $r" -bb "$r/SPECS/t.spec"
cp "$r"/RPMS/noarch/*.rpm "$out/packages/ajar-test-rpm-1.0.0-1.noarch.rpm"
# Arch package, built with makepkg in an Arch container
a="$work/arch"; mkdir -p "$a"; mkapp "$a/root" ajar-test-arch arch
cat > "$a/PKGBUILD" <<'PKG'
pkgname=ajar-test-arch
pkgver=1.0.0
pkgrel=1
pkgdesc="Test package for the Ajar Universal Installer"
arch=('any')
license=('MIT')
depends=('jq')
options=('!debug' '!strip')
package() { cp -a "$startdir/root/." "$pkgdir/"; }
PKG
chmod -R a+rwX "$a"
docker run --rm -v "$a:/build" docker.io/library/archlinux:latest bash -c \
    'pacman -Sy --noconfirm --needed base-devel >/dev/null && useradd -m b && chown -R b /build &&
     su b -c "cd /build && makepkg --nodeps --noconfirm"'
cp "$a"/ajar-test-arch-1.0.0-1-any.pkg.tar.zst "$out/packages/"
# AppImage
ai="$work/AppDir"; mkdir -p "$ai"
cat > "$ai/AppRun" <<'SH'
#!/bin/sh
mkdir -p "$HOME/.cache/ajar-test"
echo '{"kind":"appimage"}' > "$HOME/.cache/ajar-test/appimage.json"
SH
chmod 755 "$ai/AppRun"
cat > "$ai/ajar-test-appimage.desktop" <<'DESK'
[Desktop Entry]
Type=Application
Name=Ajar Test AppImage
Exec=AppRun
Icon=ajar-test-appimage
Categories=Utility;
DESK
cp "$work/icon.png" "$ai/ajar-test-appimage.png"
ln -s ajar-test-appimage.png "$ai/.DirIcon"
curl -fsSL -o "$work/appimagetool" \
    https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
chmod +x "$work/appimagetool"
(cd "$work" && ARCH=x86_64 ./appimagetool --appimage-extract-and-run "$ai" "$out/packages/Ajar_Test-x86_64.AppImage")
# App in a tar.gz, and a tar.gz that is just files
t="$work/tarapp/ajar-test-tar"; mkdir -p "$t/bin"
cat > "$t/bin/ajar-test-tar" <<'SH'
#!/bin/sh
mkdir -p "$HOME/.cache/ajar-test"
echo '{"kind":"tar"}' > "$HOME/.cache/ajar-test/tar.json"
SH
chmod 755 "$t/bin/ajar-test-tar"
printf '[Desktop Entry]\nType=Application\nName=Ajar Test TAR\nExec=ajar-test-tar\nIcon=utilities-terminal\n' \
    > "$t/ajar-test-tar.desktop"
tar -C "$work/tarapp" -czf "$out/packages/ajar-test-tar-1.0.tar.gz" ajar-test-tar
mkdir -p "$work/photos/holiday"; cp "$work/icon.png" "$work/photos/holiday/a.png"
tar -C "$work/photos" -czf "$out/packages/photos.tar.gz" holiday
# Flatpak reference (a real app from Flathub)
curl -fsSL -o "$out/packages/org.kde.kcalc.flatpakref" \
    https://dl.flathub.org/repo/appstream/org.kde.kcalc.flatpakref
# Snap (an empty squashfs is enough to test the message)
mkdir -p "$work/snap/meta"; echo 'name: hello' > "$work/snap/meta/snap.yaml"
mksquashfs "$work/snap" "$out/packages/hello_1.0_amd64.snap" -noappend -quiet
# Installer script
printf '#!/bin/sh\necho "installer ran" > "$HOME/.cache/ajar-test-script.txt"\n' > "$out/packages/install-tool.sh"

# --- Apple iWork samples from LibreOffice's own test files (MPL-2.0) -------
lo="$work/lo-core"
if git clone -q --depth 1 --filter=blob:none --no-checkout https://github.com/LibreOffice/core.git "$lo"; then
    for ext in pages numbers key; do
        f=$(git -C "$lo" ls-tree -r --name-only HEAD | grep -E "qa/.*\.${ext}$" | head -1 || true)
        if [ -n "$f" ]; then
            git -C "$lo" checkout -q HEAD -- "$f" && cp "$lo/$f" "$work/sample.$ext" && echo "iWork sample: $f"
        fi
    done
fi

# --- File samples ---------------------------------------------------------
python3 "$here/make_files.py" "$out/files" "$work"
ls -la "$out"/*
