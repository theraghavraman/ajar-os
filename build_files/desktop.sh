#!/usr/bin/bash
# Phase 4: turn the shared Ajar layer into one desktop's image.
# DESKTOP is an id from desktops.json. KDE Plasma and GNOME come with their
# Universal Blue base images; every other desktop is installed here from
# Fedora's own packages onto Universal Blue's desktop-free base.
set -xeuo pipefail

: "${DESKTOP:?}"
json=/ctx/desktops.json
mkdir -p /usr/share/ajar
install -Dm0644 "$json" /usr/share/ajar/desktops.json

get() { python3 -c "import json,sys; d=[x for x in json.load(open('$json'))['desktops'] if x['id']=='$DESKTOP'][0]; v=d.get('$1',''); print(' '.join(v) if isinstance(v,list) else v)"; }
NAME=$(get name)
DM=$(get dm)
GREETER=$(get greeter)
SESSION=$(get session)
PROCESS=$(get process)
GROUPS_=$(get groups)
PKGS=$(get packages)
test -n "$NAME"

specs=()
for g in $GROUPS_; do specs+=("@$g"); done
for p in $PKGS; do specs+=("$p"); done
# A graphical partition manager and the USB writer on every desktop (phase 3).
specs+=(kde-partitionmanager mediawriter)
if [ ${#specs[@]} -gt 0 ]; then
    # initial-setup is Anaconda's first-boot tool; Ajar's desktops other than
    # KDE are reached from an existing install, which already has an account.
    dnf5 -y install --exclude='initial-setup*' "${specs[@]}"
fi

# The login screen: one display manager per image.
case "$DM" in
    plasmalogin|gdm) ;;   # already set up by the base image
    *)
        systemctl enable "$DM.service"
        rm -f /etc/systemd/system/display-manager.service
        ln -sf "/usr/lib/systemd/system/$DM.service" /etc/systemd/system/display-manager.service
        ;;
esac

# Find the session file the login screen starts.
session_file=""
for d in /usr/share/wayland-sessions /usr/share/xsessions; do
    if [ -f "$d/$SESSION.desktop" ]; then session_file="$d/$SESSION.desktop"; break; fi
done
test -n "$session_file" || { echo "no session file $SESSION.desktop" >&2; ls /usr/share/wayland-sessions /usr/share/xsessions >&2 || true; exit 1; }

# SDDM needs something to draw its own login screen with: an X server for
# X11 desktops, or a small Wayland compositor (seen in the first phase 4 test:
# LXQt and niri showed a black screen without one).
if [ "$DM" = sddm ]; then
    case "$session_file" in
        /usr/share/xsessions/*) dnf5 -y install --allowerasing xorg-x11-server-Xorg xorg-x11-xinit sddm-x11 ;;
        *) rpm -qa 'sddm-wayland-*' | grep -q . || dnf5 -y install sddm-wayland-generic ;;
    esac
    rpm -qa 'sddm*' 'xorg-x11-server-Xorg' | sort
fi
if [ "$DM" = lightdm ]; then
    mkdir -p /usr/share/lightdm/lightdm.conf.d
    {
        echo "[Seat:*]"
        [ -n "$GREETER" ] && echo "greeter-session=$GREETER"
        echo "user-session=$SESSION"
    } > /usr/share/lightdm/lightdm.conf.d/90-ajar.conf
    # Fedora's LightDM lets members of "autologin" log in automatically.
    getent group autologin >/dev/null || groupadd -r autologin
fi

# niri starts with an empty black screen and no panel unless its settings say
# otherwise (seen in the phase 4 test). Give it a system-wide starting point:
# Fedora's default settings plus a panel and the same wallpaper as the others.
if [ "$DESKTOP" = niri ]; then
    dnf5 -y install swaybg
    def=$(rpm -ql niri | grep -E 'default-config\.kdl$' | head -1 || true)
    wall=$(ls /usr/share/backgrounds/default.{jxl,png,jpg,webp} 2>/dev/null | head -1 || true)
    [ -n "$wall" ] || wall=$(find /usr/share/backgrounds -type f \( -name '*.png' -o -name '*.jpg' -o -name '*.jxl' \) | head -1)
    # Only with Fedora's full default settings as the start: a file with just
    # these lines would replace niri's keyboard shortcuts.
    if [ -n "$def" ]; then
        mkdir -p /etc/niri
        cp "$def" /etc/niri/config.kdl
        grep -q '^spawn-at-startup "waybar"' /etc/niri/config.kdl || echo 'spawn-at-startup "waybar"' >> /etc/niri/config.kdl
        [ -n "$wall" ] && echo "spawn-at-startup \"swaybg\" \"-m\" \"fill\" \"-i\" \"$wall\"" >> /etc/niri/config.kdl
        tail -5 /etc/niri/config.kdl
    fi
    echo "niri settings from: ${def:-none}, wallpaper: ${wall:-none}"
fi

# i3 asks a raw configuration question at every first login (its config
# wizard). Start with i3's own default settings instead, like the other desktops.
if [ "$DESKTOP" = i3 ] && [ -f /etc/i3/config ]; then
    sed -i '/i3-config-wizard/d' /etc/i3/config
    grep -c i3-config-wizard /etc/i3/config || true
fi

cat > /usr/share/ajar/desktop.conf <<CONF
ID=$DESKTOP
NAME=$NAME
SESSION=$SESSION
SESSION_FILE=$session_file
DM=$DM
PROCESS=$PROCESS
CONF
cat /usr/share/ajar/desktop.conf

# Each desktop keeps its own look settings (see ajar-desktop-settings).
systemctl enable ajar-desktop-settings.service

rpm -qa --qf '%{NAME} %{VERSION}-%{RELEASE}\n' | sort > /usr/share/ajar/phase4-packages.txt
