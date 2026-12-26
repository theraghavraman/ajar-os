#!/usr/bin/bash
# Build /usr/share/applications/mimeapps.list from default-apps.txt.
set -euo pipefail
table=${1:-/ctx/default-apps.txt}
out=/usr/share/applications/mimeapps.list
report=/usr/share/ajar/default-apps-report.txt
mkdir -p /usr/share/ajar
{
    echo "[Default Applications]"
} >"$out.default"
: >"$out.added"
: >"$report"
while read -r mime candidates; do
    [[ -z "$mime" || "$mime" == \#* ]] && continue
    chosen=""
    for c in $candidates; do
        if [[ -f /usr/share/applications/$c ]]; then chosen=$c; break; fi
    done
    if [[ -n "$chosen" ]]; then
        echo "$mime=$chosen" >>"$out.default"
        echo "$mime=$chosen;" >>"$out.added"
        echo "OK $mime $chosen" >>"$report"
    else
        echo "MISSING $mime (tried: $candidates)" >>"$report"
    fi
done <"$table"
{
    cat "$out.default"
    echo
    echo "[Added Associations]"
    cat "$out.added"
} >"$out"
rm -f "$out.default" "$out.added"
# KDE reads the same file under this name too.
cp "$out" /usr/share/applications/kde-mimeapps.list
grep -c '^OK' "$report" | sed 's/^/default apps set: /'
grep '^MISSING' "$report" || true
