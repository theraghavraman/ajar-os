#!/usr/bin/bash
# Give the system its own name and logo, following Fedora's trademark
# guidelines: no Fedora logos, and "Fedora" is used only to say what Ajar is
# based on.
set -xeuo pipefail

source /usr/lib/os-release
FEDORA_VERSION_ID="${VERSION_ID}"
DESKTOP_NAME=$(sed -n 's/^NAME=//p' /usr/share/ajar/desktop.conf 2>/dev/null || true)
DESKTOP_NAME=${DESKTOP_NAME:-KDE Plasma}

# --- Logos -----------------------------------------------------------------
# Universal Blue main images already replace fedora-logos; make sure of it.
if rpm -q fedora-logos >/dev/null 2>&1; then
    dnf5 -y swap fedora-logos generic-logos || {
        echo "WARNING: could not swap fedora-logos for generic-logos" >&2
    }
fi
rpm -q fedora-logos generic-logos ublue-os-logos 2>&1 | tee /usr/share/ajar-logos-check.txt || true
mkdir -p /usr/share/ajar && mv /usr/share/ajar-logos-check.txt /usr/share/ajar/logos-check.txt

install -Dm0644 /ctx/branding/ajar-logo.svg /usr/share/pixmaps/ajar-logo.svg
install -Dm0644 /ctx/branding/ajar-logo.svg /usr/share/icons/hicolor/scalable/apps/ajar-logo.svg
install -Dm0644 /ctx/branding/ajar-logo.svg /usr/share/icons/hicolor/scalable/apps/ajar-logo-icon.svg

# --- os-release --------------------------------------------------------------
# ID_LIKE=fedora keeps Fedora tooling working.
sed -i \
    -e "s|^NAME=.*|NAME=\"Ajar\"|" \
    -e "s|^ID=.*|ID=ajar|" \
    -e "s|^PRETTY_NAME=.*|PRETTY_NAME=\"Ajar ${FEDORA_VERSION_ID} (${DESKTOP_NAME}, based on Fedora)\"|" \
    -e "s|^LOGO=.*|LOGO=ajar-logo-icon|" \
    -e "s|^DEFAULT_HOSTNAME=.*|DEFAULT_HOSTNAME=\"ajar\"|" \
    -e "s|^HOME_URL=.*|HOME_URL=\"https://github.com/theraghavraman/ajar-os\"|" \
    -e "s|^DOCUMENTATION_URL=.*|DOCUMENTATION_URL=\"https://github.com/theraghavraman/ajar-os#readme\"|" \
    -e "s|^SUPPORT_URL=.*|SUPPORT_URL=\"https://github.com/theraghavraman/ajar-os/issues\"|" \
    -e "s|^BUG_REPORT_URL=.*|BUG_REPORT_URL=\"https://github.com/theraghavraman/ajar-os/issues\"|" \
    -e "/^REDHAT_BUGZILLA_PRODUCT/d" -e "/^REDHAT_SUPPORT_PRODUCT/d" \
    -e "/^SUPPORT_END=/d" \
    /usr/lib/os-release

grep -q '^ID_LIKE=' /usr/lib/os-release || echo 'ID_LIKE="fedora"' >>/usr/lib/os-release
grep -q '^LOGO=' /usr/lib/os-release || echo 'LOGO=ajar-logo-icon' >>/usr/lib/os-release
grep -q '^DEFAULT_HOSTNAME=' /usr/lib/os-release || echo 'DEFAULT_HOSTNAME="ajar"' >>/usr/lib/os-release
grep -q '^HOME_URL=' /usr/lib/os-release || echo 'HOME_URL="https://github.com/theraghavraman/ajar-os"' >>/usr/lib/os-release
grep -q '^BUG_REPORT_URL=' /usr/lib/os-release || echo 'BUG_REPORT_URL="https://github.com/theraghavraman/ajar-os/issues"' >>/usr/lib/os-release
cat /usr/lib/os-release
