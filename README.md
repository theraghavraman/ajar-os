# Latest VM test results

- Commit: cf9e765
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52486091513 (ISO from run 52478969489)

| Check | Result | Detail |
|---|---|---|
| A fresh USB session can do the installer's and Rescue's administrator steps without a password | pass | SUDO-42 PKEXEC-42 |
| Installer lists every disk with its name, size and contents | pass | [   61.568323] SGI XFS with ACLs, security attributes, realtime, scrub, repair, quota, no debug enabled [   61.607577] JFS: nTxBlock = 8192, nTxLock = 65536 Disk (54 GB), virtual (/dev/vda) Empty: no  |
| The live USB itself is never offered | pass | [] |
| Installer window opens with no disk picked | pass | see 10-installer-pick-disk.png |
| With no disk picked, the installer stops and installs nothing | pass | [{"time": 1798535025.939022, "kind": "installer-stopped", "id": "installer-stopped", "reason": "no disk picked"}] |
| Partition it myself: Fedora's installer opens, offered only the picked disk | pass | future. #   Use the Anaconda configuration files instead. #  %include /usr/share/anaconda/ajar-payload.ks  ignoredisk --only-use=disk/by-id/virtio-AJARWINDOWS 09:03:55,722 WRN kickstart: Command ignor |
| Partition it myself: the installer's defaults are put back afterwards | pass | 0 |
| Install beside Windows: offered because the disk has enough unused space | pass | [{"time": 1798535233.1027176, "kind": "installer-beside-check", "id": "installer-beside-check", "possible": true, "text": "Ajar will use the 49 GB that is not used, and keep everything else."}] |
| Install beside Windows: installer finished | pass | nfiguring storage . Installing boot loader . Performing post-installation setup tasks . Importing certificates . Configuring installed system . Writing network configuration . Creating users . Configu |
| Install beside Windows: the Windows partition is unchanged, byte for byte, and Windows' boot file is still there | pass | before ['bcc1fb0f0b07d3bd', 'e4dcc1bba465222a'] after ['bcc1fb0f0b07d3bd', 'e4dcc1bba465222a'] |
| Install beside Windows: Ajar's partitions are in the unused space | pass | NAME    SIZE FSTYPE LABEL vdb      60G         ������vdb1  260M vfat   SYSTEM ������vdb2   14G ntfs   Windows ������vdb3    2G ext4    ������vdb4 43.7G btrfs  anaconda |
| Erase: the confirmation names the disk and says it will be erased | pass | Everything on Disk (54 GB) (/dev/vda) will be erased. The disk will be encrypted: you'll type your passphrase each time the computer starts. No other disk will be touched. |
| Erase with encryption: installer finished | pass | nfiguring storage . Installing boot loader . Performing post-installation setup tasks . Importing certificates . Configuring installed system . Writing network configuration . Creating users . Configu |
| Erase with encryption: the disk is encrypted (LUKS) | pass | NAME                                           SIZE FSTYPE vda                                             50G  ������vda1                                         600M vfat ������vda2                  |
| The passphrase is not left behind in a file | pass |  |
| Erasing disk A left disk B's Windows partition unchanged | pass | ['bcc1fb0f0b07d3bd', 'e4dcc1bba465222a'] |
| The disk that was never picked is unchanged after everything | pass |  |
| Encrypted install on A (after typing the passphrase): starts and shows a graphical screen | pass | 11672 colours after 120s |
| Install beside Windows on B: starts and shows a graphical screen | pass | 11672 colours after 100s |
