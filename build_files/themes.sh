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

# The welcome app starts once, at a user's first login. The desktops' own
# welcome windows would open at the same time, so they are turned off; they
# stay installed and can still be opened from the menu.
# KDE starts its Welcome Center from a kded module (kded_plasma_welcome)
# when LastSeenVersion in plasma-welcomerc is empty (see its kcfg file).
if [ -f /usr/lib64/qt6/plugins/kf6/kded/kded_plasma_welcome.so ]; then
    cat > /etc/xdg/plasma-welcomerc <<'PW'
[General]
LastSeenVersion=99.0.0
ShowUpdatePage=false
PW
    mkdir -p /etc/xdg
    cat >> /etc/xdg/kded6rc <<'KDED'

[Module-kded_plasma_welcome]
autoload=false

[Module-plasma_welcome]
autoload=false
KDED
fi
# GNOME Shell shows its tour when this version is older than its own.
if [ -f /usr/share/glib-2.0/schemas/org.gnome.shell.gschema.xml ]; then
    cat > /usr/share/glib-2.0/schemas/zz2-ajar-welcome.gschema.override <<'GS'
[org.gnome.shell]
welcome-dialog-last-shown-version='99999'
GS
    glib-compile-schemas /usr/share/glib-2.0/schemas
fi

rpm -q papirus-icon-theme breeze-cursor-theme adw-gtk3-theme ibm-plex-sans-fonts adwaita-sans-fonts \
    > /usr/share/ajar/phase5-packages.txt
