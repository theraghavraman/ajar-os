#!/usr/bin/bash
# Turns the Ajar image into a live USB system with the installer.
# Based on Universal Blue's Titanoboa examples and Bazzite's installer
# (both Apache-2.0); see LICENSES.md.
set -xeuo pipefail

SRC=/src/src
: "${PAYLOAD_REF:?}"

# Create the directory that /root is symlinked to
mkdir -p "$(realpath /root)"

# --- 1. The image the installer copies to disk -------------------------------
# CI saves the freshly built image next to this script; otherwise pull it.
if [[ -f /src/payload/ajar-os.oci.tar ]]; then
    loaded=$(podman load -q -i /src/payload/ajar-os.oci.tar | sed -n 's/^Loaded image[^:]*: //p' | tail -1)
    podman tag "$loaded" "$PAYLOAD_REF"
else
    podman pull "$PAYLOAD_REF"
fi
podman images

# --- 2. Live boot support ----------------------------------------------------
dnf5 install -y dracut-live
kernel=$(kernel-install list --json pretty | jq -r '.[] | select(.has_kernel == true) | .version')
DRACUT_NO_XATTR=1 dracut -v --force --reproducible --no-hostonly \
    --add "dmsquash-live dmsquash-live-autooverlay" \
    "/usr/lib/modules/${kernel}/initramfs.img" "${kernel}"

dnf5 install -y livesys-scripts
sed -i "s/^livesys_session=.*/livesys_session=kde/" /etc/sysconfig/livesys
systemctl enable livesys.service livesys-late.service

# The person using the USB stick may do administrator steps (install, rescue)
# without a password, like on Fedora's own live USB. Without this, sudo -n
# and pkexec fail in a fresh live session (found in the phase 7 full test).
# Only on the USB stick: an installed Ajar never has these files.
install -d -m 750 /etc/sudoers.d
echo 'liveuser ALL=(ALL) NOPASSWD: ALL' >/etc/sudoers.d/ajar-live
chmod 440 /etc/sudoers.d/ajar-live
visudo -cf /etc/sudoers.d/ajar-live
install -d -m 755 /etc/polkit-1/rules.d
cat >/etc/polkit-1/rules.d/49-ajar-live.rules <<'RULES'
// Ajar USB stick only: the live user may do administrator steps without a password.
polkit.addRule(function(action, subject) {
    if (subject.user == "liveuser") {
        return polkit.Result.YES;
    }
});
RULES

# --- 3. Installer ------------------------------------------------------------
# The bootc kickstart command below already makes the installed system take
# its updates from ${PAYLOAD_REF}. Once Ajar has a signing key, a %post step
# also turns on signature checks for those updates.
# NOTE: that %post step failed in the VM test on Dec 26 2026 ("Switching: No
# such file or directory"); it must be fixed and tested before signing is on.
if [[ -f /etc/pki/containers/ajar-os.pub ]]; then
    SIGNED_UPDATES_POST="
%post --erroronfail --log=/tmp/ajar-install-logs/signed-updates.log
bootc switch --mutate-in-place --enforce-container-sigpolicy --transport registry ${PAYLOAD_REF}
%end
"
else
    SIGNED_UPDATES_POST=""
fi
dnf5 install -y --allowerasing \
    anaconda-live libblockdev-btrfs libblockdev-lvm libblockdev-dm udisks2-btrfs \
    firefox yad
mkdir -p /var/lib/rpm-state # Needed for Anaconda Web UI

cp -avf "$SRC/system_files/." /

# The lines that install Ajar live in one file, shared by the graphical
# installer's defaults and by the automatic VM test, so the test checks the
# same steps a person gets.
cat >/usr/share/anaconda/ajar-payload.ks <<KS
bootc --source-imgref=containers-storage:${PAYLOAD_REF} --target-imgref=${PAYLOAD_REF}

# Fedora Atomic ignores btrfs mount options from fstab; keep compression on.
# TODO(ajar): systemd-remount-fs.service then fails at every start ("overlay:
# No changes allowed in reconfigure"): it tries to apply these rootflags to
# the read-only composefs root. Harmless (the physical root is mounted with
# compression), but it shows in "systemctl --failed" (AJAR-12). Options: keep
# it, or drop the karg and set "btrfs property set ... compression zstd"
# (level 3 instead of 1). A product call, so left as it is.
bootloader --append "rootflags=compress=zstd:1"

%pre
mkdir -p /tmp/ajar-install-logs
%end

# Installing unpacks the whole image (about 6 GB) through /var/tmp, which on
# the live USB lives in memory and ran out of room in a 6 GB VM. Borrow room
# on the disk being installed to, inside its separate /home (or /var) volume:
# bootc and Anaconda leave the contents of those alone, so the disk still
# counts as empty for the install. Removed again right after.
%pre-install --log=/tmp/ajar-install-logs/install-tmp.log
set -x
for vol in /mnt/sysimage/home /mnt/sysimage/var; do
    if mountpoint -q "\$vol"; then
        mkdir -p "\$vol/.ajar-install-tmp" &&
            mount --bind "\$vol/.ajar-install-tmp" /var/tmp &&
            echo "\$vol/.ajar-install-tmp" > /tmp/ajar-install-tmp-in-use
        break
    fi
done
df -h /var/tmp
%end

%post --nochroot --log=/tmp/ajar-install-logs/install-tmp-cleanup.log
set -x
if [ -s /tmp/ajar-install-tmp-in-use ]; then
    dir=\$(cat /tmp/ajar-install-tmp-in-use)
    umount /var/tmp || umount -l /var/tmp
    rm -rf "\$dir"
    rm -f /tmp/ajar-install-tmp-in-use
fi
%end
${SIGNED_UPDATES_POST}

# Labels for the files the installer wrote (keyboard, language, logs).
%include /usr/share/anaconda/post-scripts/relabel-installer-files.ks

# Must run last because set-kargs writes a new bootversion.
%include /usr/share/anaconda/post-scripts/set-vconsole-keymap.ks
KS

# Default kickstart used by the graphical installer. It never selects a disk:
# the person picks the disk and confirms in the installer.
cat >>/usr/share/anaconda/interactive-defaults.ks <<'KS'

%include /usr/share/anaconda/ajar-payload.ks
KS
cat /usr/share/anaconda/interactive-defaults.ks

# --- 4. ISO boot files -------------------------------------------------------
dnf5 install -y grub2-efi-x64-cdboot
mkdir -p /boot/efi
cp -av /usr/lib/efi/*/*/EFI /boot/efi/
cp -v /boot/efi/EFI/fedora/grubx64.efi /boot/efi/EFI/BOOT/fbx64.efi

mkdir -p /usr/lib/bootc-image-builder
cp "$SRC/iso.yaml" /usr/lib/bootc-image-builder/iso.yaml

# --- 5. Live session tweaks --------------------------------------------------
rm -f /etc/localtime
systemd-firstboot --timezone UTC

# A defined language and keyboard layout from the first boot (AJAR-07): the
# live session showed "X11 Layout: (unset)" and LANG=C.UTF-8. The install
# kickstart copies the live session's layout, so the encrypted disk's
# start-up prompt uses the layout the person typed their passphrase with.
# They can change both in the installer (keyboard) or with ajar-welcome.
# TODO(ajar): pick the default from the boot menu / firmware language once
# there is a language menu on the USB stick; US English is the fallback.
rm -f /etc/locale.conf /etc/vconsole.conf
systemd-firstboot --locale=en_US.UTF-8 --keymap=us
# systemd-localed keeps the desktop (X11/Wayland) layout in vconsole.conf too;
# without XKBLAYOUT there, localectl shows "X11 Layout: (unset)".
cat >>/etc/vconsole.conf <<'VC'
XKBLAYOUT=us
XKBMODEL=pc105
VC
cat /etc/vconsole.conf
# The VM runs showed "X11 Layout: (unset)" even with the files above: a few
# seconds into the desktop session KDE hands its own keyboard list to the
# system (for the login screen), and the live user has none yet, so the
# system layout is set to '' and vconsole.conf loses XKBLAYOUT. Give the
# live user a KDE keyboard list, and as a fallback set the layout from the
# session once that hand-over is done, only while it is still unset; a
# layout chosen later (installer, Welcome Center) is kept.
mkdir -p /etc/skel/.config
printf '[Layout]\nLayoutList=us\nUse=true\n' >/etc/skel/.config/kxkbrc
cat >/etc/xdg/autostart/ajar-live-keyboard.desktop <<'DESK'
[Desktop Entry]
Type=Application
Name=Ajar live USB keyboard layout
Exec=sh -c 'sleep 20; localectl status | grep -Eq "X11 Layout: [a-z]" || ajar-welcome --set-keyboard us'
NoDisplay=true
X-KDE-autostart-phase=2
DESK
install -d -m 755 /etc/X11/xorg.conf.d
cat >/etc/X11/xorg.conf.d/00-keyboard.conf <<'XKB'
# Written by Ajar's live USB build; "localectl set-x11-keymap" rewrites it.
Section "InputClass"
        Identifier "system-keyboard"
        MatchIsKeyboard "on"
        Option "XkbLayout" "us"
EndSection
XKB

# ostree needs lots of room in /var/tmp; give it a bigger tmpfs on the live system.
rm -rf /var/tmp
mkdir /var/tmp
cat >/etc/systemd/system/var-tmp.mount <<'UNIT'
[Unit]
Description=Larger tmpfs for /var/tmp on live system

[Mount]
What=tmpfs
Where=/var/tmp
Type=tmpfs
Options=size=50%%,nr_inodes=1m

[Install]
WantedBy=local-fs.target
UNIT
systemctl enable var-tmp.mount

# systemd-tmpfiles fails to label the install target when /mnt is a symlink
rm -f /mnt
mkdir -p /mnt

# AJAR-12: bootupd's start-up check fails on the USB stick ("Failed to find
# block device from /boot or /sysroot": a live system has neither). It works
# on an installed system (checked by tests/vm/fixes_test.py), so it is only
# switched off here. mcelog fails only in virtual machines and is left alone.
systemctl mask bootloader-update.service

# No background updates or update checks on the live USB.
for s in rpm-ostreed-automatic.timer rpm-ostree-countme.timer uupd.timer \
    flatpak-add-fedora-repos.service ublue-system-setup.service; do
    if systemctl list-unit-files "$s" >/dev/null 2>&1; then
        systemctl disable "$s" || true
    fi
done
for s in podman-auto-update.timer ublue-user-setup.service; do
    if systemctl --global list-unit-files "$s" >/dev/null 2>&1; then
        systemctl --global disable "$s" || true
    fi
done

# Keep only the browser, installer and file manager in the taskbar.
sed -i '/<entry name="launchers" type="StringList">/,/<\/entry>/ s/<default>[^<]*<\/default>/<default>applications:liveinst.desktop,preferred:\/\/browser,preferred:\/\/filemanager<\/default>/' \
    /usr/share/plasma/plasmoids/org.kde.plasma.taskmanager/contents/config/main.xml || true

# No KDE Wallet prompts on the live USB.
mkdir -p /etc/skel/.config
printf '[Wallet]\nEnabled=false\n' >/etc/skel/.config/kwalletrc

# KDE's Welcome Center already greets people with "Welcome to Ajar!" and an
# install button. Give the installer Ajar's logo (the base has no Fedora logos,
# so its icon was blank in the VM test).
for f in /usr/share/icons/hicolor/scalable/apps/org.fedoraproject.AnacondaInstaller.svg \
         /usr/share/icons/hicolor/48x48/apps/org.fedoraproject.AnacondaInstaller.svg; do
    install -Dm0644 /usr/share/pixmaps/ajar-logo.svg "$f"
done
gtk-update-icon-cache -f /usr/share/icons/hicolor 2>/dev/null || true

# Phase 3: the install icon (taskbar, Welcome Center, menu) opens Ajar's own
# installer: pick a disk (shown with its name, size and contents, nothing
# picked in advance), choose erase / beside / manual, confirm. Fedora's
# installer still does the work; "manual" opens it directly.
sed -i -e 's/^Exec=.*/Exec=ajar-installer/' -e 's/^Name=.*/Name=Install Ajar/' \
    -e 's/^TryExec=.*/TryExec=ajar-installer/' /usr/share/applications/liveinst.desktop
sed -i '/^Name\[/d' /usr/share/applications/liveinst.desktop
grep -E '^(Name|Exec)=' /usr/share/applications/liveinst.desktop

# Phase 6: Rescue Ajar. The "Rescue Ajar" boot entry (iso.yaml) adds
# ajar.rescue=1; the rescue window then opens by itself after the live
# session starts. The welcome app is for installed systems only.
rm -f /etc/xdg/autostart/ajar-welcome.desktop
cat >/etc/xdg/autostart/ajar-rescue.desktop <<'DESK'
[Desktop Entry]
Type=Application
Name=Rescue Ajar
Exec=ajar-rescue --if-rescue-boot
Icon=ajar-logo-icon
NoDisplay=true
X-KDE-autostart-phase=2
DESK
cat >/usr/share/applications/ajar-rescue.desktop <<'DESK'
[Desktop Entry]
Type=Application
Name=Rescue Ajar
GenericName=Repair startup and recover files
Exec=ajar-rescue
Icon=ajar-logo-icon
Categories=System;
DESK

# AJAR-13: ldconfig.service rebuilt the library cache at every live start
# (about 7 s of a 17 s start-up in the fixes VM test), because the USB
# stick's /etc is new at every boot. Build the cache now and skip the unit
# on the USB stick; an installed system runs it once after each update.
ldconfig
systemctl mask ldconfig.service

dnf5 clean all
