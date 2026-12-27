# Ajar: in interactive terminals, apt, dnf, pacman, zypper, apk and xbps
# commands run inside compatibility boxes (see ajar-pkg).  Scripts keep the
# system's own commands.  Set AJAR_NO_SHIMS=1 to turn this off.
case "$-" in
    *i*)
        if [ -z "${AJAR_NO_SHIMS:-}" ] && [ -d /usr/libexec/ajar/shims ]; then
            case ":$PATH:" in
                *:/usr/libexec/ajar/shims:*) ;;
                *) PATH="/usr/libexec/ajar/shims:$PATH"; export PATH ;;
            esac
        fi
        ;;
esac
