# Phase 5 test: GNOME

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461829306

| Check | Result | Detail |
|---|---|---|
| GNOME: the installed system starts | pass |  |
| GNOME: the test user is logged in | pass |  |
| GNOME: at the first login the Ajar welcome app opens, and the desktop's own welcome window does not | pass | 3932 /usr/bin/python3 -sP /usr/bin/ajar-welcome --first-start |
| GNOME: theme files are in the image (icons, cursors, fonts, 15 wallpapers, 15 colour schemes) | pass | papirus-icon-theme-20250501-3.fc45.noarch adw-gtk3-theme-6.5-1.fc45.noarch breeze-cursor-theme-6.8.4-1.fc45.noarch ibm-plex-sans-fonts-20260526-2.fc45.noarch 15 15 |
| GNOME: Catppuccin dark changes dark mode, GTK style, icons, cursor, font, accent and wallpaper | pass | {"family": "gnome", "scheme": "'prefer-dark'", "gtk": "'adw-gtk3-dark'", "icons": "'Papirus-Dark'", "cursor": "'Breeze_Light'", "font": "'Noto Sans 11'", "mono": "'Noto Sans Mono 11'", "accent": "'purple'", "wallpaper": "'file:///usr/share/backgrounds/ajar/catppuccin-dark.svg'", "wallpaper_dark": "' |
| GNOME: GTK 3 and GTK 4 apps get the theme's colours | pass | /var/home/tester/.config/gtk-4.0/gtk.css:29 /var/home/tester/.config/gtk-3.0/gtk.css:29 @define-color window_bg_color #1e1e2e; |
| GNOME: the screen changed (screenshot) | pass | see 11-gnome-catppuccin-dark.png |
| GNOME: Nord light applies (light mode, light icons, IBM Plex font) | pass | {"family": "gnome", "scheme": "'default'", "gtk": "'adw-gtk3'", "icons": "'Papirus-Light'", "cursor": "'breeze_cursors'", "font": "'IBM Plex Sans 11'", "mono": "'IBM Plex Mono 11'", "accent": "'blue'", "wallpaper": "'file:///usr/share/backgrounds/ajar/nord-light.svg'", "wallpaper_dark": "'file:///us |
| GNOME: Undo goes back one step (to Catppuccin dark) | pass | {"family": "gnome", "scheme": "'prefer-dark'", "gtk": "'adw-gtk3-dark'", "icons": "'Papirus-Dark'", "cursor": "'Breeze_Light'", "font": "'Noto Sans 11'", "mono": "'Noto Sans Mono 11'", "accent": "'purple'", "wallpaper": "'file:///usr/share/backgrounds/ajar/catppuccin-dark.svg'", "wallpaper_dark": "' |
| GNOME: Undo again puts back exactly the look from before the Theme Center was used | pass | {} |
| GNOME: Undo also removes the GTK colour file it added | pass | ls: cannot access '/var/home/tester/.config/gtk-4.0/gtk.css': No such file or directory {  "desktop": "gnome",  "family": "gnome",  "state": {},  "undo_steps": 0 } |
| GNOME: Automatic mode is light in the day and switches to dark in the evening, by a timer | pass | day 'default', night 'prefer-dark'; hed to dark rc=0 bash: line 1: /proc/3416/environ: Permission denied bash: line 1: /proc/3418/environ: Permission denied; timer enabled active |
| GNOME: a theme file that contains a script shows a warning first | pass | This theme contains scripts or programs. A theme only needs pictures and settings, so scripts are unusual: they can run anything on your computer, with your files. Install it only if you trust where i / display: wayland-0 :0 Not installed. rc=1 bash: line 1: /proc/3416/environ: Permission denied bas |
| GNOME: saying no installs nothing | pass | display: wayland-0 :0 Not installed. rc=1 bash: line 1: /proc/3416/environ: Permission denied bash: line 1: /proc/3418/environ: Permission denied0 |
| GNOME: a theme file without scripts installs without a warning | pass | display: wayland-0 :0 Installed: AjarTestClean (colors). Undo removes it again. rc=0 bash: line 1: /proc/3416/environ: Permission denied bash: line 1: /proc/3418/environ: Permission denied / AjarTestClean.colors |
| Test ran to the end | pass |  |
