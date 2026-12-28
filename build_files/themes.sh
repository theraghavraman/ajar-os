#!/usr/bin/bash
# Phase 5: the Theme Center and the welcome app.
set -euxo pipefail

# Icons, cursors, the GTK 3 version of the libadwaita style, and fonts.
# All are Fedora packages under free licences (see LICENSES.md).
dnf5 -y install --setopt=install_weak_deps=False \
    papirus-icon-theme papirus-icon-theme-dark papirus-icon-theme-light \
    breeze-cursor-theme adw-gtk3-theme \
    google-noto-sans-fonts google-noto-sans-mono-fonts \
    ibm-plex-sans-fonts ibm-plex-mono-fonts adwaita-sans-fonts adwaita-mono-fonts \
    glibc-all-langpacks rsync

# Ajar's own versions of the themes: KDE colour schemes, GTK colours and
# wallpapers, generated from the palettes in themedata.py.
PYTHONPATH=/usr/lib/ajar/python python3 -m ajar.themedata / > /usr/share/ajar/theme-files.txt
wc -l /usr/share/ajar/theme-files.txt

# Light/dark switching in automatic mode, for every user.
systemctl --global enable ajar-theme-auto.timer

# The welcome app starts once, at a user's first login. KDE's own welcome
# window would open at the same time, so it is hidden; it stays installed.
for f in /etc/xdg/autostart/org.kde.plasma-welcome.desktop /usr/share/autostart/org.kde.plasma-welcome.desktop; do
    if [ -f "$f" ]; then
        mkdir -p /etc/xdg/autostart
        tmp=$(mktemp)
        { grep -v '^Hidden=' "$f"; echo "Hidden=true"; } > "$tmp"
        install -m0644 "$tmp" /etc/xdg/autostart/org.kde.plasma-welcome.desktop
        rm -f "$tmp"
    fi
done

rpm -q papirus-icon-theme breeze-cursor-theme adw-gtk3-theme ibm-plex-sans-fonts adwaita-sans-fonts \
    > /usr/share/ajar/phase5-packages.txt
