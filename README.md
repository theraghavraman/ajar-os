# Phase 4 boot test: Sway

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461826524

| Check | Result | Detail |
|---|---|---|
| Sway: the installed system starts | pass |  |
| Sway: the image is the Sway image, with its own login screen | pass | ID=sway NAME=Sway SESSION=sway SESSION_FILE=/usr/share/wayland-sessions/sway.desktop DM=sddm PROCESS=sway PRETTY_NAME="Ajar 45 (Sway, based on Fedora)" alias /usr/lib/systemd/system/sddm.service |
| Sway: automatic login set up for the test | pass |  |
| Sway: the test user is logged in through the login screen and the desktop is running | pass | 1581 colours; Remote=yes Type=tty Class=user ; Remote=no Type=unspecified Class=manager ; Remote=no Type=wayland Class=user ; PROC-RUNNING / 10    0 root   -     3135 user          -    no -; 11    0 root   -     3140 manager-early -    no -;  6 1000 tester -     2659 manager       -    no -;  8 100 |
| Sway: the screen shows a graphical desktop | pass | 1581 colours, see 01-sway-desktop.png |
| Sway: the Desktop Switcher lists every desktop and marks this one | pass | kde            KDE Plasma       ghcr.io/theraghavraman/ajar-os:latest   gnome          GNOME            ghcr.io/theraghavraman/ajar-os-gnome:latest   cosmic         COSMIC           ghcr.io/theraghavraman/ajar-os-cosmic:latest   cinnamon       Cinnamon         ghcr.io/theraghavraman/ajar-os-cinnamon |
| Sway: sample files open with a good app on double-click (8 of 9) | warning | sample.txt: org.kde.kate.desktop; sample.png: org.kde.gwenview.desktop; sample.svg: org.kde.gwenview.desktop; sample.pdf: org.kde.okular.desktop; sample.odt: libreoffice-writer.desktop; sample.zip: org.kde.ark.desktop; sample.srt: org.aegisub.Aegisub.desktop (did not start); sample.vtt: org.kde.kate |
| Sway: a Windows program runs on double-click | pass | var/home/tester/.local/share/ajar/windows/hello64/prefix/drive_c/ajar-test/hello64.txt ran name=hello64 arch=x64 home-visible=no docs-visible=no bash: line 1: /proc/2659/environ: Permission denied bash: line 1: /proc/2661/environ: Permission denied bash: line 1: /proc/2742/environ: Permission denied |
| Sway: the settings keeper ran, and the partition manager and USB writer are installed | pass | active kde-partitionmanager-26.12.0-1.fc45.x86_64 mediawriter-5.3.2-3.fc45.x86_64 /usr/share/applications/ajar-desktops.desktop |
| Test ran to the end | pass |  |
