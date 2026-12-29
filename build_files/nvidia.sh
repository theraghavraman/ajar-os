#!/usr/bin/bash
# Phase 6: NVIDIA's driver, with Universal Blue's install script and packages
# (copied from the akmods-nvidia-open image into /tmp/akmods-rpms).
set -xeuo pipefail
DESKTOP="${DESKTOP:-kde}"
export AKMODNV_PATH=/tmp/akmods-rpms
# Universal Blue's script picks extra packages by image name.
export IMAGE_NAME="$DESKTOP"
# The script adds 32-bit Mesa (for Steam and older games). It must be the same
# version as the 64-bit Mesa already in the image, so bring the 64-bit Mesa
# up to the newest version in Fedora's repositories first.
rpm -qa 'mesa-*' --qf '%{NAME}.%{ARCH} %{VERSION}-%{RELEASE}\n' | sort
dnf5 -y upgrade --refresh 'mesa-*'
rpm -qa 'mesa-*' --qf '%{NAME}.%{ARCH} %{VERSION}-%{RELEASE}\n' | sort
bash "${AKMODNV_PATH}/ublue-os/nvidia-install.sh"

# Kernel arguments for every installed system: use NVIDIA's driver for the
# display, not the nouveau driver.
mkdir -p /usr/lib/bootc/kargs.d
cat > /usr/lib/bootc/kargs.d/00-ajar-nvidia.toml <<'TOML'
kargs = ["rd.driver.blacklist=nouveau", "modprobe.blacklist=nouveau", "nvidia-drm.modeset=1", "nvidia-drm.fbdev=1"]
TOML

# The start-up files (initramfs) must contain the driver.
KVER=$(ls /usr/lib/modules | head -1)
modinfo -k "$KVER" nvidia | grep -E '^(version|signer|sig_key)'
dracut --no-hostonly --kver "$KVER" --reproducible --zstd -v --add ostree -f "/usr/lib/modules/$KVER/initramfs.img"
chmod 0600 "/usr/lib/modules/$KVER/initramfs.img"

mkdir -p /usr/share/ajar
{ echo "VARIANT=nvidia"; rpm -q kmod-nvidia nvidia-driver; } > /usr/share/ajar/nvidia
cat /usr/share/ajar/nvidia
