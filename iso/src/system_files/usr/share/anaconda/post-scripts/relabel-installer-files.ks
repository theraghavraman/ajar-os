%post --nochroot --interpreter=/bin/bash --log=/tmp/ajar-install-logs/relabel-installer-files.log
# AJAR-06: files the installer writes into the new system's /etc (keyboard
# and language from the kickstart) and /var/log are created before the new
# system's SELinux policy applies, so they were left unlabeled_t / var_t and
# systemd-localed and journald were denied on the enforcing install. Give
# them the labels the new system's own policy asks for.
set -uo pipefail

root=/mnt/sysroot
fc="$root/etc/selinux/targeted/contexts/files/file_contexts"
if [[ ! -e "$fc" ]] || ! command -v setfiles >/dev/null; then
    echo "No SELinux file contexts or setfiles; nothing to relabel."
    exit 0
fi

# bootc leaves the physical root and its boot filesystem read-only.
ro_mounts=()
while read -r target options; do
    [[ ",$options," == *,ro,* ]] && ro_mounts+=("$target")
done < <(findmnt -rn -o TARGET,OPTIONS -R /mnt/sysimage)
restore_ro() {
    for target in "${ro_mounts[@]}"; do
        mount -o remount,ro "$target" || echo "Failed to remount $target read-only" >&2
    done
}
trap restore_ro EXIT
for target in "${ro_mounts[@]}"; do
    mount -o remount,rw "$target"
done

paths=()
for p in etc/X11/xorg.conf.d etc/vconsole.conf etc/locale.conf etc/localtime var/log; do
    [[ -e "$root/$p" ]] && paths+=("$root/$p")
done
# the new system's /var (ostree keeps it outside the deployment)
for var in /mnt/sysimage/ostree/deploy/*/var; do
    [[ -d "$var/log" ]] && setfiles -v -F -r "${var%/var}" "$fc" "$var/log" || true
done
if (( ${#paths[@]} )); then
    setfiles -v -F -r "$root" "$fc" "${paths[@]}"
fi
ls -lZ "$root/etc/X11/xorg.conf.d" "$root/etc/vconsole.conf" 2>&1 || true
%end
