# Phase 3 disk test results

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461823797

| Check | Result | Detail |
|---|---|---|
| Image installed onto a virtual disk with bootc | pass |  |
| Installed system starts and accepts SSH | pass |  |
| Test user logged in to KDE Plasma | pass |  |
| Phase 3 disk tools are installed | pass | apfs-fuse-0-34.20200928gitee71aa5.fc45.x86_64 gdisk-1.0.10-6.fc45.x86_64 udisks2-lvm2-2.12.0-1.fc45.x86_64 udisks2-btrfs-2.12.0-1.fc45.x86_64 kde-partitionmanager-26.12.0-1.fc45.x86_64 mediawriter-5.3.2-3.fc45.x86_64 cryptsetup-2.8.9-1.fc45.x86_64 lvm2-2.03.43-2.fc45.x86_64 mdadm-4.6-3.fc45.x86_64 n |
| EXT2: mounts, reads and writes | pass | mounted at /run/media/tester/AJEXT2; r  4096 Dec 29 06:16 . drwxr-x---+ 3 root   root      60 Dec 29 06:21 .. -rw-r--r--  1 tester tester    13 Dec 29 06:16 hello.txt drwx------  2 tester tester 16384 Dec 29 06:16 lost+found Ajar aj-ext2 |
| EXT3: mounts, reads and writes | pass | mounted at /run/media/tester/AJEXT3; r  4096 Dec 29 06:16 . drwxr-x---+ 3 root   root      60 Dec 29 06:21 .. -rw-r--r--  1 tester tester    13 Dec 29 06:16 hello.txt drwx------  2 tester tester 16384 Dec 29 06:16 lost+found Ajar aj-ext3 |
| EXT4: mounts, reads and writes | pass | mounted at /run/media/tester/AJEXT4; r  4096 Dec 29 06:16 . drwxr-x---+ 3 root   root      60 Dec 29 06:21 .. -rw-r--r--  1 tester tester    13 Dec 29 06:16 hello.txt drwx------  2 tester tester 16384 Dec 29 06:16 lost+found Ajar aj-ext4 |
| BTRFS: mounts, reads and writes | pass | mounted at /run/media/tester/AJBTRFS; total 20 drwxr-xr-x  1 tester tester 18 Dec 29 06:16 . drwxr-x---+ 3 root   root   60 Dec 29 06:21 .. -rw-r--r--  1 tester tester 14 Dec 29 06:16 hello.txt Ajar aj-btrfs |
| XFS: mounts, reads and writes | pass | mounted at /run/media/tester/AJXFS; total 4 drwxr-xr-x  2 tester tester 23 Dec 29 06:16 . drwxr-x---+ 3 root   root   60 Dec 29 06:21 .. -rw-r--r--  1 tester tester 12 Dec 29 06:16 hello.txt Ajar aj-xfs |
| F2FS: mounts, reads and writes | pass | mounted at /run/media/tester/AJF2FS; total 5 drwxr-xr-x  2 tester tester 4096 Dec 29 06:16 . drwxr-x---+ 3 root   root     60 Dec 29 06:21 .. -rw-r--r--  1 tester tester   13 Dec 29 06:16 hello.txt Ajar aj-f2fs |
| FAT: mounts, reads and writes | pass | mounted at /run/media/tester/AJFAT; total 24 drwxr-xr-x. 2 tester tester 16384 Jan  1  1970 . drwxr-x---+ 3 root   root      60 Dec 29 06:21 .. -rw-r--r--. 1 tester tester    12 Dec 29 06:16 hello.txt Ajar aj-fat |
| EXFAT: mounts, reads and writes | pass | mounted at /run/media/tester/AJEXFAT; total 64 drwxr-xr-x. 2 tester tester 32768 Dec 29 06:21 . drwxr-x---+ 3 root   root      60 Dec 29 06:21 .. -rwxr-xr-x. 1 tester tester    14 Dec 29 06:16 hello.txt Ajar aj-exfat |
| NTFS: mounts, reads and writes | pass | mounted at /run/media/tester/AJNTFS; total 5 drwxrwxrwx  1 tester tester 4096 Dec 29 06:16 . drwxr-x---+ 3 root   root     60 Dec 29 06:21 .. -rwxrwxrwx  1 tester tester   13 Dec 29 06:16 hello.txt Ajar aj-ntfs |
| HFSPLUS: mounts, reads and writes | pass | mounted at /run/media/tester/AJHFSPLUS; total 4 drwxr-xr-x  1 tester tester  4 Dec 29 06:16 . drwxr-x---+ 3 root   root   60 Dec 29 06:21 .. -rw-r--r--  1 tester tester 16 Dec 29 06:16 hello.txt Ajar aj-hfsplus |
| APFS: mounts read-only and reads | pass | mounted at /run/media/tester/925441e0-476e-4426-993e-e160aa5fc4a3; total 0 drwxr-xr-x 1 tester tester 0 Dec 29 06:16 private-dir drwxr-xr-x 1 tester tester 0 Dec 29 06:16 root |
| LUKS: unlocks with its passphrase | pass | Unlocked /dev/vdb12 as /dev/dm-1. |
| LUKS (ext4 inside): mounts, reads and writes | pass | mounted at /run/media/tester/AJLUKSFS; r  4096 Dec 29 06:16 . drwxr-x---+ 4 root   root      80 Dec 29 06:21 .. -rw-r--r--  1 tester tester    13 Dec 29 06:16 hello.txt drwx------  2 tester tester 16384 Dec 29 06:16 lost+found Ajar aj-luks |
| BitLocker: unlocks with its password | pass | Unlocked /dev/vdb13 as /dev/dm-1. |
| BitLocker (NTFS inside): mounts | warning | cryptsetup's BitLocker test images hold only part of a drive, so the NTFS inside can't be read; unlocking is the part this image can test. Error mounting /dev/dm-1: GDBus.Error:org.freedesktop.UDisks2.Error.Failed: Error mounting /dev/dm-1 at /run/media/tester/68844E71844E41B4: Unknown error when mo |
| LVM: volume group found | pass | 1 logical volume(s) in volume group "ajarvg" now active total 0 lrwxrwxrwx. 1 root root 7 Dec 29 06:20 data -> ../dm-0 |
| LVM (ext4 logical volume): mounts, reads and writes | pass | mounted at /run/media/tester/AJLVM; er  4096 Dec 29 06:16 . drwxr-x---+ 4 root   root      80 Dec 29 06:21 .. -rw-r--r--  1 tester tester    12 Dec 29 06:16 hello.txt drwx------  2 tester tester 16384 Dec 29 06:16 lost+found Ajar aj-lvm |
| RAID 1: array assembled when the computer started | pass | Personalities : [raid1]  md127 : active raid1 vdb15[0] vdb16[1]       306176 blocks super 1.2 [2/2] [UU]        unused devices: <none> total 0 lrwxrwxrwx. 1 root root 8 Dec 29 06:20 ajarraid -> ../md127 |
| RAID 1 (ext4): mounts, reads and writes | pass | mounted at /run/media/tester/AJRAID; r  4096 Dec 29 06:16 . drwxr-x---+ 4 root   root      80 Dec 29 06:21 .. -rw-r--r--  1 tester tester    13 Dec 29 06:16 hello.txt drwx------  2 tester tester 16384 Dec 29 06:16 lost+found Ajar aj-raid |
| GPT and MBR partition tables are read | pass | dos gpt |
| MBR disk (ext4): mounts, reads and writes | pass | mounted at /run/media/tester/AJMBR; er  4096 Dec 29 06:16 . drwxr-x---+ 4 root   root      80 Dec 29 06:22 .. -rw-r--r--  1 tester tester    12 Dec 29 06:16 hello.txt drwx------  2 tester tester 16384 Dec 29 06:16 lost+found Ajar aj-mbr |
| ZFS and bcachefs kernel support (not included on purpose) | pass | modinfo: ERROR: Module zfs not found. modinfo: ERROR: Module bcachefs not found. |
| Partition: opens a window | pass | ["KDE Partition Manager"] colours 6478 |
| Media Writer: opens a window | pass | ["Fedora Media Writer"] colours 7275 |
