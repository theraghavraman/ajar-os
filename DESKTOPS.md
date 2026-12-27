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
Test results below are from the phase 4 VM test (run 52157130904, commit d7bef3d, Dec 27 2026):
each image was installed onto a virtual disk, started, and a test user was
logged in through that desktop's own login screen.

| Desktop | Image | Base | Login screen | VM test | Notes |
|---|---|---|---|---|---|
| KDE Plasma (default) | `ajar-os` | ublue `kinoite-main:45` | Plasma Login Manager | logs in, desktop shown | The image on the install USB. |
| GNOME | `ajar-os-gnome` | ublue `silverblue-main:45` | GDM | logs in, desktop shown | Switch test: KDE to GNOME and back passed. |
| COSMIC | `ajar-os-cosmic` | ublue `base-main:45` + Fedora `cosmic-desktop` | COSMIC Greeter | logs in, desktop shown | Shows its own short setup at first login. |
| Cinnamon | `ajar-os-cinnamon` | `base-main` + `cinnamon-desktop` | LightDM (Slick Greeter) | logs in, desktop shown | |
| Xfce | `ajar-os-xfce` | `base-main` + `xfce-desktop` | LightDM | logs in, desktop shown | |
| MATE | `ajar-os-mate` | `base-main` + `mate-desktop` | LightDM | logs in, desktop shown | |
| Budgie | `ajar-os-budgie` | `base-main` + `budgie-desktop` | LightDM (Slick Greeter) | logs in, desktop shown | |
| LXQt | `ajar-os-lxqt` | `base-main` + `lxqt-desktop` | SDDM (X11) | logs in, desktop shown | |
| LXDE | `ajar-os-lxde` | `base-main` + `lxde-desktop` | LightDM | logs in, desktop shown | Little new development; LXQt is its successor. |
| Enlightenment | `ajar-os-enlightenment` | `base-main` + `enlightenment-desktop` | LightDM | logs in, desktop shown | Asks setup questions at first login. |
| Sway | `ajar-os-sway` | `base-main` + `sway-desktop-environment` | SDDM | logs in, desktop shown | Tiling, keyboard-driven. |
| i3 | `ajar-os-i3` | `base-main` + `i3-desktop-environment` | LightDM | logs in, desktop shown | Asks setup questions at first login. |
| niri | `ajar-os-niri` | `base-main` + `niri` | SDDM | logs in, **black screen** | Experimental: the session starts but the test machine (no 3D graphics) showed nothing. Not checked on a real PC. |
| Miracle WM | `ajar-os-miracle` | `base-main` + `miraclewm-desktop-environment` | SDDM | logs in, desktop shown | |

## Not offered

| Desktop | Why |
|---|---|
| Pantheon | Not packaged for Fedora 45 (checked Dec 27 2026). |
| Deepin | Removed from Fedora; not packaged for Fedora 45. |
| Hyprland | Not in Fedora 45's own packages, only in unofficial add-on repositories, so an update could break it. |
| Phosh | Packaged, but made for phones and tablets. |
| Sugar | Packaged, but made for young children's laptops. |
| Wayfire, labwc, river, Openbox, IceWM, Fluxbox, awesome, xmonad, Qtile, herbstluftwm, bspwm | Window managers rather than full desktops (no panel, menu or settings set up). |
