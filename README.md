# Ajar (working name)

A Linux operating system for normal 64-bit Intel and AMD PCs, built on
Fedora Atomic. The goal: someone coming from Windows, macOS or any Linux
distribution can double-click almost any app or file and it opens. When
something can't open, the system says why in plain words and offers the best
alternative.

Ajar is based on Fedora but is not Fedora and is not made by the Fedora
Project. It is built from Universal Blue's
[image-template](https://github.com/ublue-os/image-template).

> **Status:** phase 1 of 7 (a KDE Plasma system that boots from USB, installs,
> updates in the background and rolls back). See [STATUS.md](STATUS.md) for
> what works, what fails and what is untested.

## How it is built

| Piece | What it does |
|---|---|
| `Containerfile`, `build_files/` | The Ajar image: Universal Blue's KDE Plasma image on Fedora 45 (`ghcr.io/ublue-os/kinoite-main:45`) plus Ajar's name, logo, update and signing settings. |
| `iso/` | The live USB system: try Ajar, then install it with Fedora's installer (Anaconda). Turned into an ISO by Universal Blue's [Titanoboa](https://github.com/ublue-os/titanoboa). |
| `tests/vm/` | The automatic test: boots the ISO in a virtual machine, installs, updates, rolls back and checks that a second disk is not touched. |
| `.github/workflows/build.yml` | Builds, signs and publishes the image every day to `ghcr.io/theraghavraman/ajar-os`. |
| `.github/workflows/iso.yml` | Builds the ISO and runs the VM test. |

## Updates and rollback

A new signed image is built every day. Installed systems download it in the
background and apply it at the next restart. The previous version stays in the
boot menu, so a bad update can be undone with a restart (or `sudo bootc
rollback`). Updates must carry a valid signature made with the key in
[`cosign.pub`](cosign.pub).

## Safety of your disks

The installer never picks or erases a disk by itself: you choose the disk and
confirm before anything is erased. The automatic test checks that a disk you
did not choose is byte-for-byte unchanged after installing, updating and
rolling back.

## Licences

See [LICENSES.md](LICENSES.md).
