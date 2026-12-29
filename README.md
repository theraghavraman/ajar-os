# Ajar (working name)

A Linux operating system for normal 64-bit Intel and AMD PCs, built on
Fedora Atomic. The goal: someone coming from Windows, macOS or any Linux
distribution can double-click almost any app or file and it opens. When
something can't open, the system says why in plain words and offers the best
alternative.

Ajar is based on Fedora but is not Fedora and is not made or endorsed by the
Fedora Project. It is built from Universal Blue's
[image-template](https://github.com/ublue-os/image-template).

> **Status:** preview. All 7 planned phases are built and tested in virtual
> machines; it hasn't had a public release yet. Read
> [KNOWN-PROBLEMS.md](KNOWN-PROBLEMS.md) before you install.

- **Install:** [INSTALL.md](INSTALL.md), step by step with pictures.
- **What is tested:** [FULL-TEST.md](FULL-TEST.md) and [STATUS.md](STATUS.md).
- **What doesn't work yet:** [KNOWN-PROBLEMS.md](KNOWN-PROBLEMS.md).
- **Downloads:** [Releases](https://github.com/theraghavraman/ajar-os/releases).

## What's in it

- KDE Plasma by default, and 13 more desktops you can switch between with one
  restart ([DESKTOPS.md](DESKTOPS.md)).
- Windows programs and games (Wine and Proton), with a warning before a
  downloaded program runs for the first time.
- Packages from other Linux systems (.deb, .rpm, Arch, AppImage, Flatpak and
  more) with the Universal Installer.
- A good default app for almost every kind of file, and reading and writing
  of most disk formats.
- Its own installer: you pick the disk, choose erase, beside Windows or
  partition it yourself, with optional encryption, and confirm before
  anything changes.
- Theme Center, Welcome to Ajar, Backup, Rescue, Drivers (including NVIDIA
  images), Games, Accessibility and many typing methods.
- Mac apps (experimental, [MAC-APPS.md](MAC-APPS.md)) and Android apps,
  set up only after you agree to download them from their own projects.
- No ads, no tracking, no account.

## How it is built

| Piece | What it does |
|---|---|
| `Containerfile`, `build_files/`, `system_files/` | The Ajar image: Universal Blue's KDE Plasma image on Fedora 45 (`ghcr.io/ublue-os/kinoite-main:45`) plus Ajar's apps, name, logo and settings. Other desktops are built from the same files. |
| `iso/` | The USB stick: try Ajar, install it or rescue it. Turned into an ISO by Universal Blue's [Titanoboa](https://github.com/ublue-os/titanoboa). |
| `tests/vm/` | The automatic tests: they boot everything in virtual machines and save pictures. |
| `.github/workflows/build.yml` | Builds and publishes the images every day to `ghcr.io/theraghavraman/ajar-os` and the other `ajar-os-*` images. |
| `.github/workflows/iso.yml` | Builds the USB image and tests it. |

## Updates and rollback

A new image is built every day. Installed systems download it in the
background and use it after the next restart. The previous version stays in
the start-up menu, so a bad update can be undone with a restart (or `sudo
bootc rollback`). Images are not signed yet; see
[KNOWN-PROBLEMS.md](KNOWN-PROBLEMS.md).

## Safety of your disks

The installer never picks or erases a disk by itself: you choose the disk and
confirm before anything is erased. The automatic tests check that a disk you
did not choose is byte-for-byte unchanged after installing, updating, rolling
back and rescuing.

## Licences

See [LICENSES.md](LICENSES.md).
