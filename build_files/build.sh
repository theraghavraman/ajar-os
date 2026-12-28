#!/usr/bin/bash
# Build script for the main Ajar image.
set -xeuo pipefail

: "${IMAGE_REF:?}" "${IMAGE_TAG:?}" "${BASE_IMAGE:?}"
DESKTOP="${DESKTOP:-kde}"
export DESKTOP

# 1. Our own files (signing policy, update policy, branding assets).
cp -avf /ctx/system_files/. /

# 1b. Phase 4: the desktop this image is for (installs it unless the base has it).
/ctx/desktop.sh

# 2. Branding
/ctx/branding.sh

# 3. Image signature verification for updates of this image.
#    Only switched on once a signing key exists: the public key goes in
#    system_files/etc/pki/containers/ajar-os.pub and the private key only in
#    the GitHub repository secret SIGNING_SECRET. Until then (Raghav's choice,
#    Dec 26 2026) images are published unsigned.
if [[ -f /ctx/system_files/etc/pki/containers/ajar-os.pub ]]; then
    /ctx/signing.sh
else
    echo "No signing key yet: updates of this image are not signature-checked."
fi

# 4. Updates: download and stage new images in the background; they are
#    applied on the next restart and the previous version stays in the boot
#    menu (ostree keeps the old deployment).
systemctl enable rpm-ostreed-automatic.timer

# Start the graphical login screen by default.
systemctl set-default graphical.target

# 5. Phase 2: Windows apps, the Universal Installer and file types.
/ctx/apps.sh

# 5b. Phase 3: disks and partitions.
/ctx/disks.sh

# 5c. Phase 5: the Theme Center and the welcome app.
/ctx/themes.sh

# 5d. Phase 6: Android apps, gaming, Mac app libraries, typing methods,
#     accessibility, printing, backup, rescue tools, no tracking.
/ctx/extras.sh

# 6. Record what this image was built from, for STATUS.md and bug reports.
mkdir -p /usr/share/ajar
cat >/usr/share/ajar/build-info <<INFO
IMAGE_REF=${IMAGE_REF}
IMAGE_TAG=${IMAGE_TAG}
BASE_IMAGE=${BASE_IMAGE}
DESKTOP=${DESKTOP}
BUILD_DATE=$(date -u +%Y-%m-%dT%H:%M:%SZ)
INFO
