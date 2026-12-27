#!/usr/bin/bash
# Phase 3: disks and partitions.
# Most filesystem tools (ext2/3/4, Btrfs, XFS, F2FS, FAT, exFAT, NTFS, HFS+,
# LUKS, LVM, RAID, GPT/MBR), KDE Partition Manager and Fedora Media Writer
# come with the base image or phase 2. This adds what was missing.
set -euo pipefail

dnf5 -y install --setopt=install_weak_deps=False \
    apfs-fuse gdisk udisks2-lvm2 udisks2-btrfs

# APFS (Apple's filesystem): read-only, through apfs-fuse. udisks (what
# Dolphin uses to mount disks) calls mount -t apfs, which looks for
# mount.apfs; this small helper hands the job to apfs-fuse.
install -Dm755 /dev/stdin /usr/sbin/mount.apfs <<'HELPER'
#!/usr/bin/bash
# mount.apfs DEVICE MOUNTPOINT [-o OPTIONS] -- read-only APFS via apfs-fuse
set -euo pipefail
dev=$1 mp=$2; shift 2
opts=""
while [ $# -gt 0 ]; do
    case "$1" in
        -o) opts=$2; shift 2 ;;
        *) shift ;;
    esac
done
keep="allow_other"
IFS=, read -ra parts <<<"$opts"
for o in "${parts[@]}"; do
    case "$o" in uid=*|gid=*|vol=*) keep="$keep,$o" ;; esac
done
exec /usr/bin/apfs-fuse -o "$keep" "$dev" "$mp"
HELPER

# Tell udisks it may mount APFS, read-only, owned by the person mounting it.
install -Dm644 /dev/stdin /usr/share/ajar/udisks2/mount_options.conf <<'CONF'
[defaults]
apfs_defaults=ro,uid=$UID,gid=$GID
apfs_allow=ro,uid=$UID,gid=$GID,vol
CONF
mkdir -p /etc/udisks2
if [ ! -f /etc/udisks2/mount_options.conf ]; then
    cp /usr/share/ajar/udisks2/mount_options.conf /etc/udisks2/mount_options.conf
fi

# HFS+ (older Macs) uses the kernel's hfsplus driver; make sure it is not
# blocked from loading on demand.
grep -rl 'hfsplus' /usr/lib/modprobe.d /etc/modprobe.d 2>/dev/null | xargs -r grep -n hfsplus || true

rpm -q apfs-fuse gdisk udisks2-lvm2 udisks2-btrfs kde-partitionmanager mediawriter cryptsetup lvm2 mdadm \
    ntfs-3g exfatprogs f2fs-tools xfsprogs btrfs-progs hfsplus-tools dosfstools e2fsprogs \
    >> /usr/share/ajar/phase3-packages.txt
