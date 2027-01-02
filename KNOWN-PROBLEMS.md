# Known problems

This is everything we know doesn't work, isn't finished or hasn't been
tested, in plain words, with a workaround where there is one. It is checked
against the full test (see [FULL-TEST.md](FULL-TEST.md)). If you find
something that isn't listed, please [open an issue](https://github.com/theraghavraman/ajar-os/issues).

## Safety and trust

- **Updates and USB images are not signed yet.** Ajar's system images and
  the USB image have SHA-256 checksums but no digital signature, so your
  computer can't prove an update came from Ajar.
  *Workaround:* check the USB image's SHA-256 against the release notes
  (see [INSTALL.md](INSTALL.md)). Signing will be switched on before the
  public release once the project owner adds a signing key.

## Installing

- **Only 64-bit Intel and AMD PCs (x86-64).** No ARM computers and no
  Apple silicon Macs. Only UEFI start-up is tested; old BIOS-only PCs are
  untested.
- **"Partition it myself" uses Fedora's own installer**, which looks
  different from the rest of Ajar. The test checks that it opens with only
  the disk you picked, but doesn't click through it.
- **Installing beside another Linux** uses the same steps as beside
  Windows and needs 40 GB of unused space; only the Windows case is tested.
- **Shrinking a Windows partition to make room** is done in KDE Partition
  Manager, not by Ajar's installer.
  *Workaround:* in Windows, shrink the partition with Disk Management first.
- **Unusual disk layouts** (custom partitions with no separate /home or
  /var) can make the installer run out of memory on computers with 6 GB of
  RAM or less.
- **"systemctl --failed" lists systemd-remount-fs on an installed system.**
  It tries to apply Ajar's btrfs compression option to the read-only system
  root and is refused; nothing is wrong and compression works. mcelog also
  fails inside virtual machines (no machine-check hardware there).
- **One SELinux message at the first start:** journald is refused creating
  its folder in the new system's /var, so the first start's log is kept in
  memory only. Ajar's own programs have no SELinux denials (checked with
  SELinux enforcing); the other messages come from Fedora's tuned.
- **Less than 4 GB of memory is not supported.** At 2.5 GB the live session
  has almost no free memory and gets slow; 4 GB is the tested minimum.
- **Finishing KDE's first-start setup** (creating the account) isn't
  clicked through by the automatic test; the test checks that it starts.
- **The install window's buttons aren't clicked by the test.** The test
  opens each step of the window and takes its picture, and runs the same
  install steps without the window.
- **Found and fixed in the full test (Dec 29 2026):** on a freshly started
  USB stick, "Install beside what is already there" was never offered and
  the installer's administrator steps could fail. Earlier tests had hidden
  this. Fixed for the next USB image; the earlier preview USB images
  (phase 3 to phase 6) have this bug.

## Starting up

- **In the test machine, the encrypted disk's passphrase question is plain
  text**, with start-up messages around it and one harmless error line about
  a missing unit. Ajar starts normally once the passphrase is typed. Not
  checked on real computers.
- **The boot screen is Fedora's plain one**, not themed for Ajar.
- **GNOME's login screen is not themed.**
- **"Repair startup" in Rescue** is tested on the layout Ajar's installer
  makes (separate /boot). It isn't tested on RAID or systems spread over
  several disks.

## Desktops

- **Pantheon, Deepin and Hyprland aren't offered**: Fedora 45 doesn't
  package them.
- **niri is experimental**: it needs 3D graphics; on computers or virtual
  machines without them the screen stays black.
  *Workaround:* switch back to another desktop in the Desktops app or from
  the menu when the computer starts.
- **COSMIC and Enlightenment** ask their own first-login questions.
- **On Sway** the subtitle editor didn't open a sample .srt file within 30
  seconds in the test.
- **The USB stick only has KDE Plasma.** Other desktops are installed after
  installing Ajar, with the Desktops app. Each is a download of a few GB.
- **GNOME has no Windows-like or Mac-like layout**, because the extensions
  for it aren't in Fedora 45. On GNOME, Qt apps follow light and dark but
  not the theme's colours.
- **Themes on Cinnamon, MATE, Budgie, Xfce and others** set colours, icons,
  cursor, fonts and wallpaper, but this isn't tested in the virtual machine.

## Windows programs

- **Two questions before a Windows program runs from the file manager** on
  KDE and LXDE: the desktop's own "launch this file?" and then Ajar's
  first-run warning.
- **Not every Windows program runs in Wine.** Games with kernel anti-cheat
  and some installers are known not to work in Wine.
  *Workaround:* use a Windows virtual machine with GNOME Boxes (Ajar points
  you to Microsoft's own download page).

## Files and apps

- **5 sample files open the right app but not the file itself**: Keynote
  (.key), WebVTT (.vtt) and .ass subtitles, mailboxes (.mbox, use the
  Mailbox Viewer instead) and .torrent files (KTorrent opens; adding the
  torrent isn't checked).
- **Thumbnails** for e-books, audio, archives, subtitles, e-mail, disk
  images and most office files show plain icons.
- **Alpine and Void packages, .run files and "Update everything"** in the
  Universal Installer have no automatic test.
- **Firefox bookmarks copied from Windows or a Mac** are saved as a file to
  import (Firefox: Bookmarks, Manage bookmarks, Import and Backup).
- **The backup password can't be changed** after the first backup.

## Mac apps (experimental)

- **About half of Mac apps open.** In our test 6 of 12 Intel apps opened a
  window. Apps made only for Apple silicon can't run at all. See
  [MAC-APPS.md](MAC-APPS.md) for every app we tried, failures included.
- **No sound or video playback inside Mac apps** on Fedora 45 (Darling
  needs libraries Fedora 45 doesn't have).
- **Darling, the part that runs Mac apps, is downloaded from Darling's own
  server** after you agree. If that server changes, Mac Apps can't be set
  up until Ajar is updated.

## Android apps

- **On NVIDIA cards, Android draws in software** (slower). This is a
  Waydroid limit.
- **Google Play isn't included.** F-Droid can be added; other apps are
  installed from .apk files.

## Hardware

- **NVIDIA's own driver isn't tested on a real NVIDIA card** (the test
  machines have none). The parts that don't need the card are tested.
- **Real computers in general**: every test runs in a virtual machine. Wi-Fi,
  Bluetooth, sleep, laptop function keys, fingerprint readers and webcams
  depend on Fedora's drivers and haven't been checked by Ajar's tests.
- **Broadcom Wi-Fi** needs its driver switched on in the Drivers app.

## Speed and size

- **Ubuntu 26.04 starts 4 to 10 seconds sooner** and uses about half the
  disk space in the same virtual machine; Fedora's builds of Python and
  7-Zip are about 20% slower. See [BENCHMARKS.md](BENCHMARKS.md).
- **The USB image is about 7 GB** and is split into 4 parts on GitHub.
- **Games:** Steam and Heroic are installed from Flathub only after you
  agree, and weren't installed in the test (Steam needs an account).
