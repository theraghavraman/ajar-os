# Mac Apps: Darling's commands, once Darling has been installed from its own server.
if [ -d /opt/darling/bin ]; then
    case ":$PATH:" in *:/opt/darling/bin:*) ;; *) PATH="$PATH:/opt/darling/bin" ;; esac
fi
