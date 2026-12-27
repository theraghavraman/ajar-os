# Ajar (working name) - main desktop image
#
# Base: Universal Blue's KDE Plasma image on Fedora 45.
# Changing the KDE image's BASE_IMAGE is a base change: ask Raghav first.
# Phase 4: the other desktops are built from this same file with DESKTOP and
# BASE_IMAGE set from build_files/desktops.json (see build.yml).
ARG BASE_IMAGE=ghcr.io/ublue-os/kinoite-main:45
ARG DESKTOP=kde

# Build scripts and files live in a scratch stage so they are not copied into the image.
FROM scratch AS ctx
COPY build_files /
COPY system_files /system_files
COPY branding /branding

FROM ${BASE_IMAGE}
ARG BASE_IMAGE
ARG DESKTOP
ARG IMAGE_REF=ghcr.io/theraghavraman/ajar-os
ARG IMAGE_TAG=latest

RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=cache,dst=/var/cache \
    --mount=type=cache,dst=/var/log \
    --mount=type=tmpfs,dst=/tmp \
    BASE_IMAGE="${BASE_IMAGE}" DESKTOP="${DESKTOP}" IMAGE_REF="${IMAGE_REF}" IMAGE_TAG="${IMAGE_TAG}" \
    /ctx/build.sh

### LINTING
## Verify final image and contents are correct.
RUN bootc container lint
