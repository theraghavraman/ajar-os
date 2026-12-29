# STATUS

Last updated: 2026-12-29. Only things a test has shown are listed as working.
Latest VM test results and screenshots: the `test-results-*` branches; a summary of all of them is in [FULL-TEST.md](FULL-TEST.md).

## Phase 1: a basic KDE Plasma ISO that boots, installs, updates and rolls back

| Item | State | Evidence |
|---|---|---|
| Image builds from `ghcr.io/ublue-os/kinoite-main:45` (Fedora 45) | works | daily "Build Ajar image" runs since Dec 26 2026 |
| Ajar name and logo in os-release, no Fedora logos | works | build log: `fedora-logos` not installed, `generic-logos` installed; VM test reads `NAME="Ajar"` |
| Daily image published to `ghcr.io/theraghavraman/ajar-os` | works | public tags `latest`, `latest-YYYYMMDD` |
| Image signed with cosign | left out for now | Raghav's choice on Dec 26 2026; see "Signing" below |
| Live ISO builds (Titanoboa) | works | ISO workflow |
| ISO size | 4.55 GiB | measured: 4,881,534,976 bytes; too big for one GitHub release file (2 GiB) |
| ISO boots through its menu with Secure Boot on, reaches a desktop | works | VM test run 51945154851 |
| Live KDE Plasma session starts, named Ajar | works | VM test, screenshot 02 |
| Installer (Anaconda) installs onto the chosen disk | works (automated) | VM test: Anaconda with a kickstart and Ajar's own install steps reported "Installation complete" |
| A disk that was not chosen is unchanged | works | VM test: sha256 of the whole second disk identical after install, updates and rollback |
| Installed system boots with Secure Boot | works | VM test: `SecureBoot enabled`, boot in 19 s |
| Installed system takes updates from `ghcr.io/theraghavraman/ajar-os` | works | VM test: origin `ostree-unverified-registry:ghcr.io/theraghavraman/ajar-os:latest` |
| Background update service stages a new version | works | VM test: staged by `rpm-ostreed-automatic` from a test registry |
| Update applied after restart; previous version kept in boot menu | works | VM test: marker file present, two boot entries |
| Rollback with one command and a restart | works | VM test: `bootc rollback` then restart, marker gone |
| Graphical first start on the installed system | works, partly tested | VM test run 51945154851: display manager active; screenshot 03 shows KDE's first-start setup ("Begin Setup", where you create your account). Completing that setup is not tested yet (phase 3). |

### Known gaps in phase 1
- The graphical installer's clicks are not automated. Live-mode installs
  ignore kickstart files, so the test runs Anaconda in its normal mode with a
  kickstart and the same install steps (`/usr/share/anaconda/ajar-payload.ks`)
  that the graphical installer uses.
  With only one disk in the computer, Anaconda pre-selects that disk on its
  disk screen; it still asks for confirmation before erasing. Phase 3 adds the
  full disk-choice screen that shows each disk's name, size and contents.
- The live USB has no extra apps yet (no Flatpaks embedded).
- Signing: the post-install step that turns on signature checks failed in the
  VM test ("Switching: No such file or directory") and is switched off while
  images are unsigned. It must be fixed and tested before signing is turned on.
- The ISO file itself is not signed yet (it has a SHA-256 checksum). Signing
  ISOs is planned with phase 7's release work.
- Hosting: if the ISO is over 2 GiB, a free host is needed (decision for
  Raghav; nothing published without his yes).

Phase 1 is finished: every required check in the VM test passed in run
51945154851 (ISO built in the same run, 4.55 GiB).

## Phase 2: Windows apps, the Universal Installer and file types

Tested in a VM: run 52055801733 (commit b84581e), results and screenshots on the
`test-results-phase2` branch. All 68 checks passed, with no warnings. Phase 2 is finished.

| Item | State | Evidence |
|---|---|---|
| Windows programs (.exe, .msi, .bat, .lnk) open with Ajar's Windows App Runner | works | test: default app for `application/vnd.microsoft.portable-executable` and friends |
| Warning before a downloaded Windows program runs the first time; no second warning | works | test: dialog text "This file came from …" shown once |
| 64-bit .exe runs on double-click in Dolphin | works | test: KDE asks "Launch / Cancel" first (KDE's own safety prompt), then the program runs |
| 32-bit .exe runs | works | test; needs Ajar's SELinux rule `ajar_wine32` (Fedora's Wine marks the 32-bit libraries in a way composefs blocks) |
| .msi installs, adds a menu entry, and the installed app starts from the menu | works | test |
| .bat runs | works | test |
| Each Windows app gets its own Wine prefix and can't see personal files unless allowed | works | test: home and Documents hidden by default, Documents visible after "allow" |
| Menu entry with the program's own icon | works | test |
| When Wine can't run a program: Linux version, web version or Windows VM offered | works | test |
| Game mode: Proton (umu-launcher, DXVK, VKD3D-Proton) after the user agrees to the download | works | test: game.exe ran in Proton 11 with personal files hidden |
| Universal Installer: .deb, .rpm, Arch package into Ubuntu, Fedora and Arch boxes, added to the menu, start from the menu | works | test, including each package's dependency (jq) |
| Source, signature and contents shown before installing, with the internet warning | works | test |
| AppImage (menu entry with icon), .flatpakref (Flathub), app in a .tar.gz | works | test |
| .sh installer script: shown first, then runs without administrator rights | works | test |
| .snap | explained, not installed | Snap needs system folders that are read-only on Ajar; Ajar offers to search Flathub and the boxes instead |
| .apk (Alpine) and .xbps (Void) | written, not tested yet | boxes defined; no automatic test yet |
| Android .apk | phase 6 (Waydroid) | Ajar tells the user it's coming |
| .run, other .tar.* | handled (run after a warning, or opened in Ark) | .tar.gz tested; .run not tested |
| apt, dnf, pacman (and zypper, apk, xbps) in a terminal go to the matching box | works for dnf and apt | test installed cowsay (Fedora box) and figlet (Ubuntu box) |
| Ajar Apps: one list of apps from every source, search Flathub and the boxes, remove, update everything | works (list, search, remove) | test; "Update everything" not tested yet |
| File types open on double-click in a good app | works for 76 of 76 samples; for 5 only the app opened, not the file (see gaps) | test: a window of the right app must appear for each of 76 sample files |
| Thumbnails | pictures, videos, PDFs, Word/PowerPoint, fonts and 3D models | test: 27 of 27 in those groups; other kinds show an icon |
| Unknown file identified by its content; plain explanation and choices | works | test: a PNG with no name ending opens in Gwenview; random data gets "Ajar couldn't tell what this is" with Open as text / Search the web |
| Disk images: look inside (.iso), write to USB, start VM disks with GNOME Boxes | works for looking inside | test mounted sample.iso and read a file from it |
| Live ISO with phase 2 boots, installs, updates and rolls back | works | ISO VM test run 52076854983: every check passed; ISO 6,455,396,352 bytes (6.01 GiB) |
| Installing the 6 GB image from the live USB | works | the installer unpacks it through a temporary folder on the target disk's /home volume and removes it afterwards (the live system's memory ran out in run 52070803131) |

### Known gaps in phase 2
- KDE asks "Would you like to launch this file?" before any Windows program
  runs from Dolphin. Ajar then shows its own first-run dialog. Two questions
  are one too many; phase 4 (desktop polish) should merge them.
- For 5 sample files the right app opened but the file itself didn't load:
  Keynote (.key) in LibreOffice, WebVTT (.vtt) and .ass subtitles in
  Aegisub, a mailbox (.mbox) in Thunderbird and a .torrent in KTorrent (it
  opens the app; the "add torrent" step wasn't checked). Everything else
  showed a window named after the file.
- Alpine and Void packages, .run files and "Update everything" have no
  automatic test yet.
- Thumbnails for office files other than Word/PowerPoint, e-books, audio,
  archives, subtitles, e-mail and disk images show plain icons.
- The ISO is now 6.01 GiB, so a GitHub release needs 4 parts instead of 3
  (each part must be under 2 GiB). The release workflow now picks the
  number of parts by itself.
- If the target disk has no separate /home or /var volume (custom
  partitioning), the installer falls back to the live system's memory,
  which ran out in a 6 GB VM. Not tested on bigger machines.
- Windows VM: Ajar points to GNOME Boxes and Microsoft's own download page;
  it never downloads Windows.

## Phase 3: disks and the full installer

| What | State | Shown by |
|---|---|---|
| ext2, ext3, ext4, Btrfs, XFS, F2FS, FAT, exFAT, NTFS, HFS+: mount, read and write | works | disk test run 52127304010 (`tests/vm/phase3_fs_test.py`): each mounted through the desktop's disk service as an ordinary user, a test file read, a new file written and read back |
| APFS: read | works, read-only | same test: an APFS volume made with apfsprogs mounts read-only through apfs-fuse and lists its contents |
| LUKS2 encrypted partition | works | unlocked with its passphrase, the ext4 inside mounts, reads and writes |
| BitLocker | unlocks | cryptsetup opens cryptsetup's own BitLocker test image with its password; that image holds only part of a drive, so the NTFS inside can't be read (shown as a warning, not a failure) |
| LVM, RAID 1, GPT, MBR | works | an LVM volume and a RAID 1 array are found and mount; GPT and MBR disks are read |
| KDE Partition Manager and Fedora Media Writer (USB writer) | open | their windows appear in the test |
| ZFS, bcachefs | not included | see below |
| Install app "Install Ajar": lists each disk with name, size and contents; nothing picked until the person picks | works | installer test run 52129999668 (`tests/vm/phase3_install_test.py`): 18 of 18 checks pass; screenshot 11 |
| The live USB is never offered; disks under 40 GB are shown greyed out with the reason | works | same test |
| No disk picked: stops and installs nothing | works | same test |
| Install beside Windows (only offered with 40 GB unused) | works | Windows' NTFS partition is byte-for-byte unchanged and Windows' boot file is still there; Ajar's partitions sit in the unused space; the new system starts its desktop |
| Erase a disk, with encryption | works | the confirmation names the disk and says it will be erased; the disk is LUKS-encrypted; the passphrase file is deleted afterwards; the system starts after typing the passphrase (Secure Boot on) |
| Partition it myself | opens | Fedora's installer opens, offered only the picked disk; its defaults are put back afterwards |
| Disks that weren't picked | untouched | a third disk's SHA-256 is the same before and after all installs |
| Live ISO with phase 3 boots, installs, updates and rolls back | works | ISO test run 52127302989: every check passed; ISO 6,456,535,566 bytes in its zip (about 6.0 GiB) |
| KDE's first-start setup on the installed system | starts | screenshots of "Welcome to Plasma Desktop / Begin Setup" on both installed systems; finishing the setup (making the account) is not automated yet |

### Why ZFS and bcachefs are not included
Neither can be supported reliably yet. Fedora has no ZFS package, and
bcachefs left the main Linux kernel. Both would need a kernel module built
outside Fedora for every kernel update, and with Secure Boot on such a module
only loads after the person enrols a key at startup. If a build lags behind a
kernel update, the disks stop opening. Ajar can offer them once one of these
changes.

### Known gaps in phase 3
- Finishing KDE's first-start setup (creating the account) isn't tested
  automatically yet; the test shows the setup starts on both installed systems.
- "Partition it myself" uses Fedora's own installer screens (a web page in
  Firefox); it is checked to open with only the picked disk, but the test
  doesn't click through it.
- Installing beside another Linux uses the same path as beside Windows (it
  needs 40 GB unused); only the Windows case is tested.
- BitLocker drives: unlocking is tested; reading the files inside needs a
  whole BitLocker drive, which the test can't make.
- Disk tools that change a disk (resizing a Windows partition to make room)
  are KDE Partition Manager's; Ajar points to it and doesn't resize by itself.

## Phase 4: the Desktop Switcher and more desktops

| What | State | Shown by |
|---|---|---|
| 14 desktop images from one recipe (KDE Plasma, GNOME, COSMIC, Cinnamon, Xfce, MATE, Budgie, LXQt, LXDE, Enlightenment, Sway, i3, niri, Miracle WM) | all build | phase 4 VM test run 52157130904 (`tests/vm/phase4_test.py`, commit d7bef3d) |
| Each image starts and logs a user in through its own login screen | 14 of 14 | same run: a local graphical login session for the test user and the desktop's main program running |
| The screen shows the desktop | 13 of 14 | screenshots; niri showed a black screen in the test machine (marked experimental) |
| Desktops app lists every desktop with a preview and marks the current one | works | same run, on every image; previews are the test's own screenshots |
| Switch KDE Plasma to GNOME with one restart; files kept; KDE's look settings put aside; go back to KDE with one restart and get them back | works | switch test in the same run, 11 of 11 checks |
| Partition manager, USB writer and the settings keeper on every image | works | same run |
| Switching with the published images from ghcr.io, as an installed PC does | works | switch test run 52163246276 (KDE Plasma from ghcr.io to GNOME from ghcr.io and back): 11 of 11 |
| Live ISO with phase 4 boots, installs, updates and rolls back | works | ISO test run 52160824058: every check passed |
| Phase 2 features still work on the KDE image after the phase 4 changes | works | phase 2 test run 52160824014: 68 of 68 |

See [DESKTOPS.md](DESKTOPS.md) for the status table of every desktop and the
ones not offered (Pantheon, Deepin and Hyprland aren't in Fedora 45's own
packages).

### Fixes and benchmarks (Dec 28 2026)
| What | State | Shown by |
|---|---|---|
| Every desktop logs in and shows its desktop, niri included (it needs 3D graphics; the test now gives it a 3D card) | 14 of 14 | phase 4 run 52235799205, commit 35a5218 |
| 9 sample files open with a good app the way a double-click does | 9 of 9 on 13 desktops, 8 of 9 on Sway | same run (`tests/vm/files_check.py`) |
| A downloaded Windows program runs on double-click | 12 of 14 desktops | same run; KDE and LXDE ask a "launch this file?" question of their own first, which the test doesn't answer (KDE's is covered by the phase 2 test) |
| Mailbox files (.mbox) open in Ajar's own Mailbox Viewer | works | same run |
| .vtt and .ass subtitles open in the text editor (Gaupol isn't in Fedora 45; Aegisub opened them empty) | works | same run |
| Xfce, Budgie and the other non-KDE desktops have a text editor (Kate) and archive app (Ark) | works | same run |
| i3 starts with its ready-made settings, no setup questions | works | same run, screenshot |
| The settings keeper no longer holds up the login screen (it waited about 5 s) | works | same run: it finishes in under a second |
| Benchmarks against Ubuntu 26.04 in identical virtual PCs, plus Windows and Mac references | done | [BENCHMARKS.md](BENCHMARKS.md) |
| A desktop switch is no longer lost at restart. It was lost in 3 of 8 earlier tests: systemd's partition auto-discovery unmounted /boot after 2 idle minutes, so /boot was gone at shutdown before the update was finished ("Remounting /boot read-write: Invalid argument"). Ajar now keeps /boot mounted. | works | phase 4 run 52248616744 (commit f758132): switch test on 3 separate machines, 11 of 11 each; all 14 desktops passed again |

### Known gaps in phase 4
- Ubuntu 26.04 reaches the desktop 4 to 10 s sooner and uses about half the
  disk space; Fedora's own builds of Python and 7-Zip are about 20% slower
  than Ubuntu's on the same machine. See BENCHMARKS.md.
- COSMIC and Enlightenment show their own first-login setup questions.
- KDE and LXDE ask their own "launch this file?" question before Ajar's
  first-run warning for a Windows program.
- On Sway, the subtitle editor (Aegisub) didn't open the .srt sample within
  30 s in the test.
- The install USB is KDE Plasma; other desktops are reached with the Desktops
  app after installing.
- Each desktop download is a few GB; the first switch takes a while on a slow
  connection (about 3 to 5 minutes in the test, from a registry on the same machine).

## Phase 5: the Theme Center and the welcome app

**Theme Center** (`ajar-themes`, in the menu as "Theme Center"):
- 8 themes: Ajar, Catppuccin, Nord, Dracula (dark only), Gruvbox, Tokyo Night, Rosé Pine, Everforest, each in light and dark. None of these are packaged in Fedora 45 and several of their own GTK projects are archived, so Ajar builds its own versions from each project's official colour palette (MIT, or Apache-2.0 for Tokyo Night). The wallpapers are original artwork (an open door with light coming through), one per theme and mode.
- One click changes app colours (KDE and GTK 3/4 apps), icons (Papirus), cursor (Breeze), fonts (Noto, IBM Plex or Adwaita), wallpaper and the Plasma style together.
- Modes: light, dark, or automatic (light 07:00 to 19:00, a timer checks every 15 minutes).
- KDE only: layouts "Keep my panels", "Windows-like" (one bottom taskbar) and "Mac-like" (top bar with the app menu, bottom dock). Pinned apps carry over. No Microsoft or Apple artwork is used: the menu button is the Ajar logo.
- KDE only: the login screen can use the theme's wallpaper (asks for the password once).
- Undo goes back one step at a time, as far back as the look before the Theme Center was first used.
- "Get themes" buttons open the KDE Store and GNOME-Look; "Install a theme file…" installs a downloaded archive. If the archive contains scripts or programs, a warning comes first, and saying no installs nothing. Undo removes an installed theme.

**Welcome to Ajar** (`ajar-welcome`) opens at a user's first login, instead of KDE's Welcome Center or GNOME's tour: language, keyboard, desktop (opens the Desktops app), look (opens the Theme Center), and "Bring your files": it finds Windows and Mac drives (NTFS, exFAT, FAT, HFS+, APFS), opens them read-only, copies Desktop, Documents, Downloads, Music, Pictures and Videos into "From Windows (name)" folders without overwriting anything, and saves Chrome, Edge, Brave, Firefox and Safari bookmarks as files any browser can import.

Tests (VM, GitHub Actions, run 52311260092): 62 of 62 checks pass: KDE 32, GNOME 16, and 14 for "switch theme and desktop, then undo both" (KDE with Catppuccin to GNOME and back, then Undo puts back the exact look from before). See the `test-results-phase5-kde`, `test-results-phase5-gnome` and `test-results-phase5-switch` branches.

### Known gaps in phase 5
- The boot screen is not themed: it is built into the start-up files of the image, so changing it per user is not possible. It stays Fedora's default.
- GNOME's login screen is not themed.
- GNOME has no Windows-like or Mac-like layout: the extensions needed (Dash to Panel, Dash to Dock) are not packaged in Fedora 45.
- On GNOME, Qt apps follow only light and dark, not the theme's colours.
- On the other desktops (Cinnamon, MATE, Budgie, Xfce and the rest) the Theme Center sets GTK colours, icons, cursor, fonts and wallpaper; this is not tested in a VM.
- Firefox bookmarks are saved as a file to import (Firefox: Bookmarks, Manage bookmarks, Import and Backup); they are not added to Firefox automatically.
- The welcome app is tested on KDE only; on GNOME the test checks that it opens.

## Phase 6: Mac apps, Android apps and the remaining extras

**Mac Apps (experimental)** (`ajar-mac`, opens .dmg, .pkg, .app and .zip files):
- Before installing, Ajar looks inside the file and says what the app was made for (Intel, Apple silicon, PowerPC or classic Mac OS) and what Darling's app database says about it (read online; the database has no licence, so it isn't copied into Ajar).
- Apps made only for Apple silicon are refused before anything is installed, with an explanation and suggestions.
- Darling isn't part of Ajar, because it contains Apple's open-source code. The first time a Mac app is opened, Ajar asks, then downloads the newest Darling build from Darling's own server, checks it against Darling's checksums and installs it (about 40 seconds in the test).
- When an app doesn't start, Ajar offers a Linux version or a similar app, or Darling's app database. A macOS virtual machine is only offered when the computer is a real Mac.
- No Apple software or files are included in Ajar.

**Android Apps** (`ajar-android`, opens .apk files): Waydroid from Fedora. The first time, Ajar asks, then downloads Android (LineageOS) from Waydroid's own server. Installed Android apps appear in the normal app menu. F-Droid can be added on request. On computers or virtual machines whose graphics Waydroid can't share, Android draws in software.

**Backup** (`ajar-backup`): copies the home folder to a USB drive with restic; after the first backup only changes are copied. Automatic backups every day when the drive is plugged in (checked every 15 minutes), keeping 7 daily, 4 weekly and 12 monthly copies. Optional password. Old backups can be opened as folders, and restored into a new folder (whole or a single file); nothing at home is overwritten.

**Rescue** (on the USB stick, "Rescue Ajar" in the start menu): finds Ajar on the disk (unlocking an encrypted disk if needed), starts the previous version, repairs startup (puts the start-up files back and makes the current version the default), opens personal files read-only to copy them off, and checks the disk without changing it.

**Drivers** (`ajar-drivers`): shows the graphics card, Wi-Fi, Bluetooth, printers, scanners and Secure Boot. For NVIDIA cards there are NVIDIA versions of the KDE and GNOME images (`ajar-os-nvidia`, `ajar-os-gnome-nvidia`), built from Universal Blue's signed NVIDIA driver packages (the same packages Bluefin and Aurora use); the Drivers app switches to them and, with Secure Boot on, enrols the signing key (one-time password `ajar1234` at the next start). Broadcom Wi-Fi's driver can be switched on. Printing (CUPS, HP's driver, driverless printers) and scanning (SANE, driverless scanners) are included.

**Games** (`ajar-games`): Lutris, GameMode, gamescope, MangoHud with GOverlay, and controller support are included. Steam and Heroic are installed from Flathub only after asking (Steam's question says it isn't open source and is packaged by the Flathub community rather than by Valve). One switch turns on the performance overlay for all games (Right Shift + F12 hides it).

**Languages and accessibility** (`ajar-access`, and a new Accessibility page in Welcome to Ajar): screen reader (Orca, also Meta+Alt+S), magnifier, large text; typing methods for Chinese, Japanese, Korean, Hindi and other Indian languages, Urdu, Arabic, Persian, Amharic, Thai, Vietnamese, and word suggestions; fonts for the world's main scripts.

**No ads, no tracking, no account**: Fedora's anonymous system count (countme) is switched off; Firefox's telemetry, studies and sponsored items are switched off by policy; no Ajar feature needs an account.

Tests (VM, GitHub Actions run 52381441508): 73 of 73 checks pass.
- Extras on KDE: 19 of 19. Extras on GNOME: 19 of 19 (packages, no tracking, the six new apps in the menu, backup to a USB stick and restore of the older backup and of one file, automatic backup, screen reader, magnifier, large text, typing methods, Games and its overlay, Steam's question, Drivers and its window).
- Android: 8 of 8: Android downloaded from Waydroid's server, F-Droid installed from its .apk, appears in the app menu and opens in a window.
- NVIDIA images: KDE 8 of 8, GNOME 8 of 8: NVIDIA's driver 620.85.02 matches the kernel and is signed, the NVIDIA kernel settings are used, the driver is in the start-up files, and the desktop starts on a computer without an NVIDIA card. The driver itself can't load in the test machine (no NVIDIA card).
- Mac apps: 11 of 11 checks; 14 real apps from their official sites, results in [MAC-APPS.md](MAC-APPS.md), failures included.
- USB stick (ISO run 52428802744, main 9b74424, 7,008,645,120 bytes): 29 of 29 required checks, including the rescue: the "Rescue Ajar" entry starts the Rescue window by itself, it finds the installed system, opens the personal files, makes the previous version the default, puts back startup files that were deleted on purpose, checks the disk without changing it, and afterwards the computer starts Ajar again with Secure Boot on, in the previous version, while the other disk stays unchanged. Windows apps test on the same commit: 68 of 68 (run 52428802750).

### Known gaps in phase 6
- Mac apps are experimental: in the test, 6 of 12 Intel-capable apps opened a window (VLC, KeePassXC, Transmission, HandBrake, Rectangle, and Audacity as far as its start screen); Firefox ran without a window; Maccy, AltTab, iTerm2 and Stats stop because Darling lacks parts of newer macOS (SwiftData, newer WebKit and CoreServices functions); Python's installer package installs, but IDLE stops because the package's after-install step needs a command Darling lacks.
- Darling on Fedora 45: sound and video decoding inside Mac apps need FFmpeg 8 and libjpeg8, which Fedora 45 doesn't have.
- Darling's builds are kept for 7 days on its server; if its server changes, Mac Apps can't be set up until Ajar is updated.
- Android runs in software drawing in the test machine; with a real Intel or AMD graphics card it uses the card. NVIDIA cards need software drawing (a Waydroid limit).
- The NVIDIA driver could not be tested with a real NVIDIA card; only the parts that don't need the card are tested.
- Changing the backup password after the first backup isn't supported yet.
- ~~In Rescue mode the live USB's own "Welcome to Ajar! / Install Ajar" window opens on top of the Rescue window.~~ Fixed in phase 7.
- "Repair startup" uses Fedora's own tool (bootupd) when it can; from a USB stick bootupd can't inspect the installed disk, so Ajar copies the system's own startup files and writes GRUB's pointer to /boot itself. Tested on the layout the installer makes (separate /boot), not on unusual layouts (RAID, several disks).
- Steam and Heroic were not installed in the test (that needs the user's yes, and Steam needs an account).

## Phase 7: full test, known problems and the install guide

- **Full test** ([FULL-TEST.md](FULL-TEST.md), made by `tests/collect_full_test.py` from the `test-results-*` branches): every automatic test from the plan, run again on the main version on Dec 29 2026: all 14 desktops boot and log in with a picture, both NVIDIA images, Windows programs (64-bit, 32-bit, .msi), .deb/.rpm/Arch/AppImage/Flatpak packages opened from the menu, every sample file type, every filesystem, desktop and theme switch and undo, update and rollback, the installer leaving unpicked disks unchanged, Rescue, Mac apps, Android apps and the extras. 438 of 438 checks passed; the warnings are listed there and in KNOWN-PROBLEMS.md.
- **Fixed in phase 7:** the live USB's "Welcome to Ajar! / Install Ajar" window no longer covers the Rescue window (checked by the USB test). A bug the new installer pictures showed: on a freshly started USB stick, the installer's and Rescue's administrator steps (sudo -n and pkexec) failed, so "Install beside" was never offered and installing from the window could fail. Earlier tests had run a plain sudo first, which hid it. The USB stick now lets its live user do these steps without a password (USB only), and the installer test checks this first in a fresh session (installer test run 52486091513: 19 of 19; USB stick test run 52478969489: 30 of 30, ISO 7,011,717,120 bytes).
- **Known problems:** [KNOWN-PROBLEMS.md](KNOWN-PROBLEMS.md), in plain words with workarounds.
- **Install guide:** [INSTALL.md](INSTALL.md), with pictures from the tests in `docs/install/` (start menu, desktop, each installer step, first start, Rescue).
- The front page (README.md) is updated for the release.

## What comes next
1. Hosting: Raghav chose a GitHub release in 3 parts. Phase 1 preview published as pre-release `phase1-20261226` (Dec 26 2026), parts of 1,627,176,960 bytes each, made by the "Publish an ISO as a release" workflow from tested run 51945154851.
2. Signing: left out for now (Raghav's choice). GitHub doesn't let Claude's sessions write Actions secrets, so the key has to come from Raghav.
3. Phase 2: finished Dec 27 2026 (VM test run 52055801733). Preview published as pre-release `phase2-20261227` in 4 parts of 1,613,849,088 bytes (Raghav's pick), from tested ISO run 52076854983.
4. Phase 3: finished Dec 27 2026 (see above). Preview published as pre-release `phase3-20261227` in 4 parts of 1,614,133,760 bytes (Raghav's pick), from tested ISO run 52127302989.
5. Phase 4: desktops and the Desktop Switcher, tested Dec 27 2026; fixes, benchmarks and the desktop switch fix Dec 28 (see above). Preview published as pre-release `phase4-20261228` in 4 parts of 1,614,784,000 bytes (Raghav's pick), from tested ISO run 52272459164 (18 of 18; phase 2 test run 52272459208, 68 of 68). 
6. Phase 5: the Theme Center and the welcome app, tested Dec 28 2026 (62 of 62: phase 5 run 52311260092). Preview published as pre-release `phase5-20261228` in 4 parts of 1,631,248,896 bytes (Raghav's pick), from tested ISO run 52317036904 (18 of 18; phase 2 test run 52317036979, 68 of 68). Next is phase 6: Mac apps, Android apps and the remaining extras.
7. Phase 6: Mac apps, Android apps and the remaining extras, tested Dec 28 to 29 2026 (phase 6 run 52381441508, 73 of 73; ISO run 52428802744, 29 of 29 with the rescue; phase 2 test run 52428802750, 68 of 68). Preview published as pre-release `phase6-20261229` in 4 parts of 1,752,161,280 bytes (Raghav's pick). Next is phase 7: full test, known problems and the install guide; the public release waits for Raghav.
8. Phase 7: full test, known problems and the install guide, Dec 29 2026 (see above). On Raghav's pick "Publish as Ajar", the first public release **Ajar 1.0** (tag `v1.0`, not a pre-release) was published Dec 29 2026 from tested ISO run 52478969489, in 4 parts of 1,752,929,280 bytes, joined ISO SHA-256 f09ac4e1823217cf5c19ac74b4a736b165c3263735e2a073346b7933687c4be0. Images and updates are still unsigned (his earlier choice); signing needs a key from Raghav.

## Decisions made
- Name: Ajar, Raghav's pick on Dec 29 2026 (the others were Hingeway, Keyfold, Unlatch, Openmere; see NAMES.md).
- Base: Universal Blue `kinoite-main:45`, the newest Fedora release they build (checked 2026-12-26: `latest` and `45` are both 45.20261222.0).
- ISO: Titanoboa live ISO with Anaconda, the method Universal Blue's Bazzite uses.
- Updates: `rpm-ostreed-automatic.timer` with `AutomaticUpdatePolicy=stage`.
- Publishing only happens from a public repository's main branch.

## Limits checked (2026-12-26)
- GitHub-hosted runner, public repo: 4 CPUs, 16 GB RAM, 14 GB SSD; private: 2 CPUs, 8 GB.
- Job time limit 6 hours; release files must be under 2 GiB; up to 1,000 assets per release.
- Free-plan artifact storage for private repositories: 500 MB.
