#!/usr/bin/bash
# Phase 6: Android apps, gaming, Mac app support libraries, typing methods,
# accessibility, printing and scanning, backup and rescue tools, and no
# tracking. Everything here is a Fedora package under a free licence (see
# LICENSES.md). Darling (Mac apps) and Steam are NOT in the image: they are
# downloaded from their official sources only after the user agrees.
set -euxo pipefail
DESKTOP="${DESKTOP:-kde}"

pkgs=(
    # Android apps
    waydroid
    # Gaming: launcher, performance overlay, game mode, compositor, controllers
    lutris mangohud gamescope gamemode goverlay steam-devices
    # Libraries Darling uses at run time (from Darling's Fedora 45 list)
    libglvnd-egl libglvnd-glx libglvnd-opengl libglvnd-gles mesa-libGLU vulkan-loader
    mesa-libgbm libX11 libXcursor libXext libXi libXrandr libxkbfile libxkbcommon
    libwayland-client libwayland-cursor libwayland-egl cairo fontconfig freetype libpng giflib
    libtiff dbus-libs pulseaudio-libs fuse-libs llvm21-libs fluid-soundfont-gm sane-backends-libs libXtst
    # Reading Mac disk images and installer packages before Darling is installed
    dmg2img xar cpio 7zip
    # Typing methods for Chinese, Japanese, Korean, Indian and many other languages
    ibus ibus-libpinyin ibus-anthy ibus-hangul ibus-m17n ibus-typing-booster m17n-db
    # Fonts for the world's scripts
    google-noto-sans-cjk-fonts google-noto-serif-cjk-fonts google-noto-sans-arabic-fonts
    google-noto-sans-hebrew-fonts google-noto-sans-devanagari-fonts google-noto-sans-bengali-fonts
    google-noto-sans-tamil-fonts google-noto-sans-telugu-fonts google-noto-sans-gujarati-fonts
    google-noto-sans-gurmukhi-fonts google-noto-sans-kannada-fonts google-noto-sans-malayalam-fonts
    google-noto-sans-oriya-fonts google-noto-sans-sinhala-fonts google-noto-sans-thai-fonts
    google-noto-sans-lao-fonts google-noto-sans-khmer-fonts google-noto-sans-myanmar-fonts
    google-noto-sans-armenian-fonts google-noto-sans-georgian-fonts google-noto-sans-ethiopic-fonts
    google-noto-sans-tibetan-fonts google-noto-nastaliq-urdu-fonts
    # Screen reader and its voices
    orca speech-dispatcher espeak-ng
    # Printers and scanners
    cups hplip ipp-usb sane-backends sane-airscan
    # Backup
    restic
    # Rescue
    testdisk ddrescue
)
if [ "$DESKTOP" = kde ]; then
    # KDE's magnifier, mouse clicker, contrast checker, printer and scanner apps
    pkgs+=(kmag kmousetool kontrast plasma-print-manager skanpage)
else
    pkgs+=(system-config-printer simple-scan)
fi
dnf5 -y install --skip-unavailable --setopt=install_weak_deps=False "${pkgs[@]}"
rpm -q "${pkgs[@]}" | grep "not installed" || true

# Waydroid's container service starts on demand from the Android Apps helper.
systemctl disable waydroid-container.service 2>/dev/null || true

# The automatic backup check runs for every user who turns backups on.
systemctl --global enable ajar-backup.timer

# No tracking: Fedora's anonymous count of systems (countme) is switched off,
# and Firefox is told not to send telemetry or run studies.
for u in rpm-ostree-countme.timer rpm-ostree-countme.service; do
    systemctl disable "$u" 2>/dev/null || true
    systemctl mask "$u" 2>/dev/null || true
done
sed -i 's/^countme=.*/countme=0/' /etc/dnf/dnf.conf 2>/dev/null || true
grep -q '^countme=' /etc/dnf/dnf.conf 2>/dev/null || echo 'countme=0' >> /etc/dnf/dnf.conf
for f in /etc/yum.repos.d/*.repo; do sed -i 's/^countme=1/countme=0/' "$f"; done

# Firewall (AJAR-11): the base's FedoraWorkstation zone opens every port from
# 1025 to 65535. Ajar's own zone (system_files/usr/lib/firewalld/zones/ajar.xml)
# only lets in what the desktop needs; see docs/firewall.md.
firewall-offline-cmd --set-default-zone=ajar
firewall-offline-cmd --get-default-zone | grep -qx ajar

rpm -q "${pkgs[@]}" 2>/dev/null | grep -v "not installed" > /usr/share/ajar/phase6-packages.txt || true
