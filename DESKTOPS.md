# Desktops

Every Ajar desktop is its own system image, built from the same Ajar layer
(`build_files/build.sh`) on a Universal Blue base, so one desktop can't break
another. The **Desktops** app (`ajar-desktops`) switches between them: the new
desktop is downloaded in the background and starts after one restart. Files,
apps and accounts stay. Each desktop keeps its own look settings (GTK, Qt and
GNOME-style settings are put aside and brought back by
`ajar-desktop-settings.service`). "Go back" uses the previous system, so it
needs no download; the startup menu also lists it.

The list lives in [`build_files/desktops.json`](build_files/desktops.json).
Test results below are from the phase 4 VM test (run 52235799205, commit 35a5218, Dec 28 2026):
each image was installed onto a virtual disk, started, and a test user was
logged in through that desktop's own login screen. On each desktop the test
also opened 9 sample files (text, PNG, SVG, PDF, ODT, ZIP, SRT, VTT, mailbox)
the way a double-click does, and ran a small Windows program.

| Desktop | Image | Base | Login screen | VM test | Files / Windows program | Notes |
|---|---|---|---|---|---|---|
| KDE Plasma (default) | `ajar-os` | ublue `kinoite-main:45` | Plasma Login Manager | logs in, desktop shown | 9 of 9 / asks KDE's own "launch?" question first (see STATUS.md) | The image on the install USB. |
| GNOME | `ajar-os-gnome` | ublue `silverblue-main:45` | GDM | logs in, desktop shown | 9 of 9 / runs | Switch test: KDE to GNOME and back passed. |
| COSMIC | `ajar-os-cosmic` | ublue `base-main:45` + Fedora `cosmic-desktop` | COSMIC Greeter | logs in, desktop shown | 9 of 9 / runs | Shows its own short setup at first login. |
| Cinnamon | `ajar-os-cinnamon` | `base-main` + `cinnamon-desktop` | LightDM (Slick Greeter) | logs in, desktop shown | 9 of 9 / runs | |
| Xfce | `ajar-os-xfce` | `base-main` + `xfce-desktop` | LightDM | logs in, desktop shown | 9 of 9 / runs | |
| MATE | `ajar-os-mate` | `base-main` + `mate-desktop` | LightDM | logs in, desktop shown | 9 of 9 / runs | |
| Budgie | `ajar-os-budgie` | `base-main` + `budgie-desktop` | LightDM (Slick Greeter) | logs in, desktop shown | 9 of 9 / runs | |
| LXQt | `ajar-os-lxqt` | `base-main` + `lxqt-desktop` | SDDM (X11) | logs in, desktop shown | 9 of 9 / runs | |
| LXDE | `ajar-os-lxde` | `base-main` + `lxde-desktop` | LightDM | logs in, desktop shown | 9 of 9 / didn't run in the test | Little new development; LXQt is its successor. |
| Enlightenment | `ajar-os-enlightenment` | `base-main` + `enlightenment-desktop` | LightDM | logs in, desktop shown | 9 of 9 / runs | Asks setup questions at first login. |
| Sway | `ajar-os-sway` | `base-main` + `sway-desktop-environment` | SDDM | logs in, desktop shown | 8 of 9 (subtitle editor didn't open in time) / runs | Tiling, keyboard-driven. |
| i3 | `ajar-os-i3` | `base-main` + `i3-desktop-environment` | LightDM | logs in, desktop shown | 9 of 9 / runs | Starts with i3's ready-made settings, no setup questions. |
| niri | `ajar-os-niri` | `base-main` + `niri` | SDDM | logs in, desktop shown | 9 of 9 / runs | Needs 3D graphics: every normal PC has it; in a virtual machine turn on 3D acceleration (the test does). |
| Miracle WM | `ajar-os-miracle` | `base-main` + `miraclewm-desktop-environment` | SDDM | logs in, desktop shown | 9 of 9 / runs | |

## Not offered

| Desktop | Why |
|---|---|
| Pantheon | Not packaged for Fedora 45 (checked Dec 27 2026). |
| Deepin | Removed from Fedora; not packaged for Fedora 45. |
| Hyprland | Not in Fedora 45's own packages, only in unofficial add-on repositories, so an update could break it. |
| Phosh | Packaged, but made for phones and tablets. |
| Sugar | Packaged, but made for young children's laptops. |
| Wayfire, labwc, river, Openbox, IceWM, Fluxbox, awesome, xmonad, Qtile, herbstluftwm, bspwm | Window managers rather than full desktops (no panel, menu or settings set up). |
