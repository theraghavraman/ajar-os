# Latest VM test results

- Commit: 35518ce
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/53308942162 (ISO from run 53303330931)

| Check | Result | Detail |
|---|---|---|
| AJAR-07: the live USB has a keyboard layout and a language from the first boot | FAIL | X11 Layout '(unset)', VC Keymap 'us', LANG=en_US.UTF-8 |
| AJAR-11: the live USB's default firewall zone is Ajar's | pass | ajar ajar (default, active)   target: default   ingress-priority: 0   egress-priority: 0   icmp-block-inversion: no   interfaces: enp0s2   sources:    services: dhcpv6-client kdeconnect mdns samba-cli |
| AJAR-12: no failed Ajar units and no bootloader-update failure on the live USB | pass | --- |
| AJAR-13 (live USB, for information): boot time | pass | Startup finished in 1.190s (kernel) + 2.574s (initrd) + 7.117s (userspace) = 10.882s  graphical.target reached after 6.989s in userspace. 5.245s sys-devices-platform-serial8250-serial8250:0-serial8250 |
| AJAR-13: ldconfig no longer runs at every live start | pass | Startup finished in 1.190s (kernel) + 2.574s (initrd) + 7.117s (userspace) = 10.882s  graphical.target reached after 6.989s in userspace. 5.245s sys-devices-platform-serial8250-serial8250:0-serial8250 |
| AJAR-14: the live desktop at 4 GB keeps at least 1 GB available | pass | total        used        free      shared  buff/cache   available Mem:            3890        1953         598         101        1664        1937 Swap:           3889           0        3889 |
| AJAR-06 (live USB runs permissive on purpose, for information): AVC denials this boot | pass | 18 Permissive |
| AJAR-03/07: after choosing German, the install kickstart uses the German keyboard | pass | [   78.339388] SGI XFS with ACLs, security attributes, realtime, scrub, repair, quota, no debug enabled [   78.367736] JFS: nTxBlock = 8192, nTxLock = 65536 lang en_US.UTF-8 keyboard --vckeymap=de --x |
| AJAR-14: the installer finishes in a 4 GB VM | pass | the installer reported 'Installation complete' and restarted the computer |
| Ajar installed with its own kickstart (encrypted, German keyboard from the live session) | pass |  |
| AJAR-03: the encrypted install unlocks with the passphrase typed on the German layout | pass | SSH login after typing the German-layout keys |
| AJAR-06: the installed system runs with SELinux enforcing | pass | Enforcing BOOT_IMAGE=(hd0,gpt2)/boot/ostree/default-68d1e9589a477ae51ac31a9815f7ec14e11a871755c7fe7869faf2178567616f/vmlinuz-7.3.11-300.fc45.x86_64 root=UUID=e0195946-c3b1-4172-8785-db4b0d3b1168 rootf |
| AJAR-06: no SELinux denials for Ajar's own programs on the enforcing install | FAIL | 7 denials in all, 1 for Ajar (all in avc.txt): Jan 02 14:35:00 ajar audit[4598]: AVC avc:  denied  { create } for  pid=4598 comm="systemd-journal" name="journal" scontext=system_u:system_r:syslogd_t:s |
| AJAR-06 (for information): all SELinux denials this boot | pass | 7; see avc.txt |
| AJAR-12: no failed Ajar units on the installed system | pass | systemd-remount-fs.service loaded failed failed Remount Root and Kernel File Systems --- |
| AJAR-12: bootloader-update.service works on an installed system | pass | systemd-remount-fs.service loaded failed failed Remount Root and Kernel File Systems |
| AJAR-13 (for information): installed system's boot time (4 CPUs, 4 GB) | pass | Startup finished in 985ms (kernel) + 2min 26.831s (initrd) + 19.339s (userspace) = 2min 47.156s  graphical.target reached after 19.338s in userspace. 2min 29.379s sys-devices-platform-serial8250-seria |
| AJAR-11: the installed system's default zone is Ajar's and opens no port range | pass | ajar ajar (default, active)   target: default   ingress-priority: 0   egress-priority: 0   icmp-block-inversion: no   interfaces: enp0s3   sources:    services: dhcpv6-client kdeconnect mdns samba-cli |
| AJAR-14 (for information): memory on the installed desktop at 4 GB | pass | total        used        free      shared  buff/cache   available Mem:            3806        2050         122          96        1976        1755 Swap:           3805           0        3805 some avg |
| AJAR-03: the installed system's console keymap is German | pass | System Locale: LANG=en_US.UTF-8     VC Keymap: de    X11 Layout: de     X11 Model: pc105 KEYMAP="de" FONT="eurlatgr" |
| AJAR-06: the files the installer wrote have their SELinux labels (not unlabeled_t / var_t) | pass | system_u:object_r:locale_t:s0 /etc/locale.conf      system_u:object_r:locale_t:s0 /etc/vconsole.conf system_u:object_r:xserver_etc_t:s0 /etc/X11/xorg.conf.d/00-keyboard.conf system_u:object_r:var_log_ |
