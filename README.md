# Latest VM test results

- Commit: cf9e765
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52478969489
- ISO size: 7011717120 bytes

| Check | Result | Detail |
|---|---|---|
| USB stick boots through its menu with Secure Boot on and reaches a graphical desktop | pass | 10775 colours on screen after 80s |
| Live system is named Ajar | pass | NAME='Ajar', PRETTY_NAME='Ajar 45 (KDE Plasma, based on Fedora)' |
| Live KDE Plasma session starts | pass | plasmashell running; 10769 colours on screen |
| Installer (Anaconda) installs onto the chosen disk, automated | pass | the installer reported 'Installation complete' and restarted the computer |
| The disk that was not chosen is unchanged after installing | pass | sha256 before 2db27f4e349f7f34..., after 2db27f4e349f7f34... |
| Installed system boots (Secure Boot on) and accepts a login | pass | SSH login worked |
| Secure Boot is on in the installed system | pass | SecureBoot enabled |
| Installed system is named Ajar | pass | NAME='Ajar', PRETTY_NAME='Ajar 45 (KDE Plasma, based on Fedora)' |
| Installed system shows its graphical login screen | pass | display manager active; 12300 colours on screen |
| Installed system gets its updates from the published Ajar image | pass | ● ostree-unverified-registry:ghcr.io/theraghavraman/ajar-os:latest |
| Updates are signature-checked | warning | no signing key yet (left out for now by choice), so updates are not signature-checked |
| Background updates are switched on | pass | timer enabled; AutomaticUpdatePolicy=stage |
| Test update source selected | pass | 10.0.2.2:5000/ajar-os:latest |
| Background update service downloads and stages the new version | pass | staged by rpm-ostreed-automatic |
| Update is applied after a restart | pass | new version's marker file is present |
| Previous version is kept for the boot menu | pass | rollback: 10.0.2.2:5000/ajar-os:latest |
| Boot menu lists more than one version | pass | ostree-1.conf ostree-2.conf |
| Rollback returns to the previous version after a restart | pass | marker file is gone |
| The disk that was not chosen is still unchanged after updates and rollback | pass | sha256 2db27f4e349f7f34... |
| Rescue: the USB stick's boot menu has a "Rescue Ajar" entry | pass | Rescue Ajar (repair startup, recover files)' {   linux /images/pxeboot/vmlinuz quiet rhgb root=live:CDLABEL=Ajar-Live enforcing=0 rd.live.image ajar.rescue=1   initrd /images/pxeboot/initrd.img |
| Rescue: the Rescue Ajar window opens by itself | pass | 10487 colours on screen |
| Rescue: the live USB's install window doesn't cover the Rescue window | pass | -bace-d0a7e459e5da;type=command;machineid=1acae25da4d64ea4ba07833c163362b0;user=liveuser;hostname=localhost-live;bootid=1b365fd4-0db5-441d-97fd-365987209b40;pid=2207;cwd=/var/home/liveuser\W-CLOSED-6 |
| Rescue: finds the installed Ajar system and its versions | pass | {"systems": [{"id": "/dev/vda3", "disk": "/dev/vda", "sysroot_ro": "/run/ajar-rescue/dev_vda3-ro/root", "deployments": [{"path": "/run/ajar-rescue/dev_vda3-ro/root/ostree/deploy/default/deploy/77d23ce |
| Rescue: opens the personal files (read-only) so they can be copied off | pass | 1b23ff8d341be86c62f14e3dd79ed\]3008;start=63ddbeabe1214ecd9b381bfa5f48d8f4;user=liveuser;hostname=localhost-live;machineid=1acae25da4d64ea4ba07833c163362b0;bootid=1b365fd40db5441d97fd365987209b40;pi |
| Rescue: "Start the previous version" makes the earlier version the default | pass | {"ok": true, "message": "Transaction complete; bootconfig swap: no; bootversion: boot.0.0, deployment count change: 0", "before": "  default 77d23ce51b88de62510454a661b85a01d06b4f29515f3e7e4cc94ae3610 |
| Rescue test: the startup files on the EFI partition were removed (broken on purpose) | pass | BOOTX64.CSV bootuuid.cfg grub.cfg grubia32.efi grubx64.efi mmia32.efi mmx64.efi shim.efi shimia32.efi shimx64.efi ]3008;start=e3dbba3cae7543b0b2c94a8b3e31d157;user=liveuser;hostname=localho |
| Rescue: "Repair startup" puts the startup files back | pass | 6] EXT4-fs (vda2): mounted filesystem bab31847-b8b4-4692-989e-75025ef338c8 ro without journal. Quota mode: none. [  107.773432] EXT4-fs (vda2): unmounting filesystem bab31847-b8b4-4692-989e-75025ef33 |
| Rescue: "Check the disk" checks it without changing it | pass | {"device": "/dev/vda3", "fstype": "btrfs", "rc": 0, "clean": true, "output": "Opening filesystem to check...\nChecking filesystem on /dev/vda3\nUUID: dc29495e-ab03-4fed-9a80-e360b3d1efb6\nfound 121880 |
| Rescue: after the repair the computer starts Ajar again (Secure Boot on) | pass |  |
| Rescue: it started the previous version, as chosen in Rescue | pass | the previous version's marker file is present |
| Rescue: the disk that was not chosen is still unchanged | pass | sha256 2db27f4e349f7f34... |
