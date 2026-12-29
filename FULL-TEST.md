# Full test

Every automatic test from the plan, run in virtual machines on GitHub. Only what a test shows is counted as working. Pictures and full details are on each `test-results-*` branch.

**438 of 438 checks passed** (Dec 29 2026).

The tests ran on commits c393c2d and cf9e765 of `main`. Between the two, only the USB stick's build and the tests changed, so the system images tested on c393c2d are the ones `main` builds.

## Boot every desktop image in a virtual machine, log in and save a screenshot

| Test | Checks passed | Commit | Run |
|---|---|---|---|
| kde | 9 of 9 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461826524) |
| gnome | 10 of 10 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461826524) |
| cosmic | 10 of 10 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461826524) |
| cinnamon | 10 of 10 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461826524) |
| xfce | 10 of 10 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461826524) |
| mate | 10 of 10 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461826524) |
| budgie | 10 of 10 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461826524) |
| lxqt | 10 of 10 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461826524) |
| lxde | 9 of 9 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461826524) |
| enlightenment | 10 of 10 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461826524) |
| sway | 9 of 9 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461826524) |
| i3 | 10 of 10 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461826524) |
| niri | 10 of 10 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461826524) |
| miracle | 10 of 10 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461826524) |
| KDE with NVIDIA driver | 8 of 8 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461831860) |
| GNOME with NVIDIA driver | 8 of 8 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461831860) |

## Run Windows programs, install packages from other Linux systems, open every file type

| Test | Checks passed | Commit | Run |
|---|---|---|---|
| Windows apps, Universal Installer, file types | 68 of 68 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461768036) |

## Mount every filesystem

| Test | Checks passed | Commit | Run |
|---|---|---|---|
| Disks and filesystems | 27 of 27 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461823797) |

## Switch desktop and theme, then undo both

| Test | Checks passed | Commit | Run |
|---|---|---|---|
| Desktop switch and undo (round 2) | 11 of 11 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461826524) |
| Desktop switch and undo (round 3) | 11 of 11 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461826524) |
| Themes on KDE | 32 of 32 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461829306) |
| Themes on GNOME | 16 of 16 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461829306) |
| Switch theme and desktop, then undo both | 14 of 14 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461829306) |

## USB stick, install, update and roll back, rescue

| Test | Checks passed | Commit | Run |
|---|---|---|---|
| USB stick and updates | 30 of 30 | cf9e765 | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52478969489) |

## The installer never touches a disk that wasn't selected

| Test | Checks passed | Commit | Run |
|---|---|---|---|
| Installer | 19 of 19 | cf9e765 | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52486091513) |

## Mac apps, Android apps and extras

| Test | Checks passed | Commit | Run |
|---|---|---|---|
| Mac apps | 11 of 11 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461831860) |
| Android apps | 8 of 8 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461831860) |
| Extras on KDE | 19 of 19 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461831860) |
| Extras on GNOME | 19 of 19 | c393c2d (main) | [run](https://github.com/theraghavraman/ajar-os/actions/runs/52461831860) |

## Checks that didn't pass, and warnings

- **kde** (warning, not counted): KDE Plasma: a Windows program runs on double-click (display: wayland-1 :2 bash: line 1: /proc/3578/environ: Permission denied bash: line 1: /proc/3580/environ: Permission denied bash: line 1: /proc/3787/environ: )
- **lxde** (warning, not counted): LXDE: a Windows program runs on double-click (7/environ: Permission denied bash: line 1: /proc/2627/environ: Permission denied bash: line 1: /proc/2722/environ: Permission denied bash: line 1: /proc/5006/en)
- **sway** (warning, not counted): Sway: sample files open with a good app on double-click (8 of 9) (sample.txt: org.kde.kate.desktop; sample.png: org.kde.gwenview.desktop; sample.svg: org.kde.gwenview.desktop; sample.pdf: org.kde.okular.desktop; sample.odt: li)
- **Disks and filesystems** (warning, not counted): BitLocker (NTFS inside): mounts (cryptsetup's BitLocker test images hold only part of a drive, so the NTFS inside can't be read; unlocking is the part this image can test. Error mounting /dev/d)
- **USB stick and updates** (warning, not counted): Updates are signature-checked (no signing key yet (left out for now by choice), so updates are not signature-checked)

See [KNOWN-PROBLEMS.md](KNOWN-PROBLEMS.md) for what isn't covered by a test.
