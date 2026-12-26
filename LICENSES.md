# Licences

Ajar only includes software we are allowed to share. Software that can't be
shared will be downloaded from its official source after the user agrees
(none so far).

## This repository

| Part | Licence | Source |
|---|---|---|
| Build files, workflows, tests | Apache-2.0 | this repository ([LICENSE](LICENSE)) |
| `Justfile`, `.github/workflows/build.yml` | Apache-2.0 | adapted from [ublue-os/image-template](https://github.com/ublue-os/image-template) |
| `iso/src/build.sh` | Apache-2.0 | adapted from [ublue-os/titanoboa](https://github.com/ublue-os/titanoboa) examples and [ublue-os/bazzite](https://github.com/ublue-os/bazzite) `installer/` |
| `iso/src/system_files/usr/share/anaconda/post-scripts/set-vconsole-keymap.ks` | Apache-2.0 | copied from [ublue-os/bazzite](https://github.com/ublue-os/bazzite) `installer/` |
| `branding/ajar-logo.svg` | CC-BY-SA-4.0 | original artwork made for Ajar |

## In the built image and ISO

| Component | Licence | Notes |
|---|---|---|
| Fedora packages (kernel, KDE Plasma, systemd, Anaconda, ...) | Various free licences, see each RPM's `License` tag | redistributable under Fedora's licensing rules |
| Universal Blue `kinoite-main` additions | Apache-2.0 and package licences | base image |
| RPM Fusion packages included by the base image | Various free licences | redistributable |
| `generic-logos` (if Fedora logos are present in the base) | free licence | replaces Fedora's trademarked logos |

A full per-package list can be produced from the image with
`rpm -qa --qf '%{NAME}\t%{LICENSE}\n'`; automating that list is on the
phase 7 checklist.
