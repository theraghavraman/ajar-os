#!/usr/bin/bash
# Phase 1 build script for the main Ajar image.
set -xeuo pipefail

: "${IMAGE_REF:?}" "${IMAGE_TAG:?}" "${BASE_IMAGE:?}"

# 1. Our own files (signing policy, update policy, branding assets).
cp -avf /ctx/system_files/. /

# 2. Branding
/ctx/branding.sh

# 3. Image signature verification for updates of this image.
#    The public key is shipped in the image; the private key only lives in
#    the GitHub repository secret SIGNING_SECRET.
/ctx/signing.sh

# 4. Updates: download and stage new images in the background; they are
#    applied on the next restart and the previous version stays in the boot
#    menu (ostree keeps the old deployment).
systemctl enable rpm-ostreed-automatic.timer

# 5. Record what this image was built from, for STATUS.md and bug reports.
mkdir -p /usr/share/ajar
cat >/usr/share/ajar/build-info <<INFO
IMAGE_REF=${IMAGE_REF}
IMAGE_TAG=${IMAGE_TAG}
BASE_IMAGE=${BASE_IMAGE}
BUILD_DATE=$(date -u +%Y-%m-%dT%H:%M:%SZ)
INFO
