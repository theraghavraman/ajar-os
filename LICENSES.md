# Licences

Ajar only includes software we are allowed to share. Software that can't be
shared, or is too big to ship, is downloaded from its official source after
the user agrees:

| Download | Licence | When |
|---|---|---|
| Proton (UMU-Proton) and the Steam Linux Runtime, by umu-launcher | Proton: mostly BSD/LGPL with some proprietary parts from Valve's runtime | only when the user turns on game mode for a Windows program and agrees |
| Linux boxes (Debian, Ubuntu, Fedora, Arch, openSUSE, Alpine, Void container images) | each distribution's licences | the first time the user installs a package for that distribution and agrees |
| GNOME Boxes (Flathub) | GPL-2.0+ | only if the user asks for a Windows virtual machine or opens a virtual disk |
| Windows itself | proprietary (user's own licence) | never downloaded by Ajar; Ajar only opens Microsoft's official page |
| Darling (newest nightly build, from Darling's own download server) | GPL-3.0 for Darling; it also contains Apple's open-source code (APSL-2.0 and others), which is why Ajar doesn't ship it | only when the user opens a Mac app and agrees (Mac Apps, experimental) |
| Darling's app database (darlinghq/darling-appdb-database) | no licence stated, so it is read online and never copied into Ajar | when a Mac app is checked |
| Android (LineageOS-based system and vendor images from Waydroid's own server) | Apache-2.0 and GPL-2.0 (Linux kernel parts), plus the licences of the included Android apps | only when the user sets up Android Apps and agrees |
| F-Droid (from f-droid.org) | GPL-3.0+ | only when the user asks for it in Android Apps |
| Steam (Flathub, packaged by the Flathub community) | proprietary (Valve) | only when the user asks for it in Games and agrees |
| Heroic Games Launcher (Flathub, verified) | GPL-3.0 | only when the user asks for it in Games and agrees |

## This repository

| Part | Licence | Source |
|---|---|---|
| Build files, workflows, tests | Apache-2.0 | this repository ([LICENSE](LICENSE)) |
| `Justfile`, `.github/workflows/build.yml` | Apache-2.0 | adapted from [ublue-os/image-template](https://github.com/ublue-os/image-template) |
| `iso/src/build.sh` | Apache-2.0 | adapted from [ublue-os/titanoboa](https://github.com/ublue-os/titanoboa) examples and [ublue-os/bazzite](https://github.com/ublue-os/bazzite) `installer/` |
| `iso/src/system_files/usr/share/anaconda/post-scripts/set-vconsole-keymap.ks` | Apache-2.0 | copied from [ublue-os/bazzite](https://github.com/ublue-os/bazzite) `installer/` |
| `branding/ajar-logo.svg` | CC-BY-SA-4.0 | original artwork made for Ajar |
| 7-Zip (`7zip`), Kate and Ark (added to every image Dec 28 2026) | 7-Zip: LGPL-2.1+ with the unRAR restriction and BSD-3-Clause parts; Kate and Ark: LGPL-2.0+/GPL-2.0+ | Fedora packages |
| Theme Center themes (`themedata.py`): Ajar's own KDE colour schemes, GTK colours and wallpapers made from the Catppuccin, Nord, Dracula, Gruvbox, Rosé Pine and Everforest palettes (MIT) and the Tokyo Night palette (Apache-2.0); only the colour values come from these projects | the generated files: Apache-2.0 (code) and CC-BY-SA-4.0 (wallpapers); palettes: MIT / Apache-2.0 | written for Ajar; palettes from each project's official palette file, Dec 28 2026 |
| Papirus icons, Breeze cursors, adw-gtk3, Noto, IBM Plex and Adwaita fonts, glibc language packs, rsync (phase 5) | Papirus GPL-3.0; Breeze cursors GPL-2.0+; adw-gtk3 LGPL-2.1; fonts OFL-1.1; glibc LGPL-2.1+; rsync GPL-3.0+ | Fedora packages |
| `system_files/usr/share/ajar/desktop-previews/` | screenshots of each desktop taken by Ajar's own VM test; they show the desktops' own artwork (Fedora and GNOME wallpapers, CC-BY-SA; KDE, COSMIC, Cinnamon and others' icons under their free licences) | made for Ajar |
| `system_files/usr/lib/ajar/python/ajar/` (Windows App Runner, Universal Installer, Ajar Apps, file and disk image helpers, the Install Ajar app, the Desktops app, the Mailbox Viewer, the Theme Center, Welcome to Ajar) | Apache-2.0 | written for Ajar |
| Phase 6 packages: Waydroid (GPL-3.0), LXC (LGPL-2.1+), Lutris (GPL-3.0+), MangoHud (MIT), GOverlay (GPL-3.0), gamescope (BSD-2-Clause), GameMode (BSD-3-Clause), steam-devices (MIT), restic (BSD-2-Clause), TestDisk/PhotoRec (GPL-2.0+), ddrescue (GPL-3.0+), dmg2img (GPL-2.0), xar (BSD-3-Clause), IBus engines libpinyin, Anthy, Hangul, m17n, Typing Booster (GPL/LGPL), Noto fonts for many scripts (OFL-1.1), Orca and speech-dispatcher (LGPL), KMag, KMouseTool, Kontrast, Skanpage, print manager (GPL-2.0+), simple-scan (GPL-3.0+), Darling's runtime libraries such as LLVM 21 (Apache-2.0 with LLVM exception) | as listed | Fedora packages |
| NVIDIA images: NVIDIA's open kernel modules (dual MIT/GPL-2.0) and NVIDIA's user-space driver (NVIDIA's licence, which allows redistribution), as packaged and signed by Universal Blue (ublue-os/akmods); install script from Universal Blue (Apache-2.0) | as listed | `ghcr.io/ublue-os/akmods-nvidia-open`, the same packages Bluefin and Aurora use |
| Mac Apps, Android Apps, Backup, Games, Drivers, Accessibility and Rescue apps, their root helpers and polkit files (phase 6) | Apache-2.0 | written for Ajar |
| `tests/samples/` | Apache-2.0 | test files are generated at test time; Apple iWork samples are fetched from LibreOffice's own tests (MPL-2.0) and not shipped |

## In the built image and ISO

| Component | Licence | Notes |
|---|---|---|
| Fedora packages (kernel, KDE Plasma, systemd, Anaconda, ...) | Various free licences, see each RPM's `License` tag | redistributable under Fedora's licensing rules |
| Universal Blue `kinoite-main` additions | Apache-2.0 and package licences | base image |
| RPM Fusion packages included by the base image | Various free licences | redistributable |
| `generic-logos` (if Fedora logos are present in the base) | free licence | replaces Fedora's trademarked logos |
| Wine, Wine Mono, Wine Gecko, winetricks | LGPL-2.1+ (Wine), MIT and others (Mono), MPL-2.0 (Gecko), LGPL-2.1+ (winetricks) | Fedora packages |
| umu-launcher 1.4.4 | GPL-3.0 | official zipapp release, checked against a fixed SHA-256 |
| LibreOffice | MPL-2.0 | Fedora packages |
| Okular, Gwenview, Haruna, Elisa, KTorrent | GPL-2.0+/LGPL | Fedora packages |
| Firefox, Thunderbird | MPL-2.0 | Fedora packages; Mozilla trademarks used as Fedora ships them |
| f3d | BSD-3-Clause | Fedora package |
| DB Browser for SQLite | MPL-2.0 / GPL-3.0+ | Fedora package |
| Aegisub | BSD-3-Clause and others | Fedora package |
| Fedora Media Writer | GPL-2.0+ | Fedora package |
| apfs-fuse (read-only APFS), gdisk, udisks2-lvm2, udisks2-btrfs | GPL-2.0, GPL-2.0+, LGPL-2.0+, LGPL-2.0+ | Fedora packages (phase 3); apfs-fuse is an independent reader, no Apple code |
| Desktops (phase 4): GNOME, COSMIC, Cinnamon, Xfce, MATE, Budgie, LXQt, LXDE, Enlightenment, Sway, i3, niri, Miracle WM, and their login screens (GDM, COSMIC Greeter, LightDM, SDDM) | Various free licences (GPL, LGPL, MIT, BSD, MPL); see each RPM's `License` tag | Fedora packages, each desktop in its own image |
| python3-pefile, PyQt6, icoutils, dpkg, squashfs-tools | MIT, GPL-3.0, GPL-3.0+, GPL-2.0+, GPL-2.0+ | Fedora packages |

A full per-package list can be produced from the image with
`rpm -qa --qf '%{NAME}\t%{LICENSE}\n'`; automating that list is on the
phase 7 checklist.
