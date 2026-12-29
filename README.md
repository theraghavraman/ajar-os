# Phase 4 boot test: niri

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461826524

| Check | Result | Detail |
|---|---|---|
| niri: the installed system starts | pass |  |
| niri: the image is the niri image, with its own login screen | pass | ID=niri NAME=niri SESSION=niri SESSION_FILE=/usr/share/wayland-sessions/niri.desktop DM=sddm PROCESS=niri PRETTY_NAME="Ajar 45 (niri, based on Fedora)" alias /usr/lib/systemd/system/sddm.service |
| niri: automatic login set up for the test | pass |  |
| niri: the test user is logged in through the login screen and the desktop is running | pass | 6561 colours; Remote=yes Type=tty Class=user ; Remote=no Type=unspecified Class=manager ; Remote=no Type=wayland Class=user ; PROC-RUNNING / 12    0 root   -     2972 user          -    no -; 13    0 root   -     2977 manager-early -    no -;  6 1000 tester -     2323 manager       -    no -;  8 100 |
| niri: the screen shows a graphical desktop | pass | 6561 colours, see 01-niri-desktop.png |
| niri: the Desktop Switcher lists every desktop and marks this one | pass | kde            KDE Plasma       ghcr.io/theraghavraman/ajar-os:latest   gnome          GNOME            ghcr.io/theraghavraman/ajar-os-gnome:latest   cosmic         COSMIC           ghcr.io/theraghavraman/ajar-os-cosmic:latest   cinnamon       Cinnamon         ghcr.io/theraghavraman/ajar-os-cinnamon |
| niri: sample files open with a good app on double-click (9 of 9) | pass | sample.txt: org.kde.kate.desktop; sample.png: org.kde.gwenview.desktop; sample.svg: org.kde.gwenview.desktop; sample.pdf: org.kde.okular.desktop; sample.odt: libreoffice-writer.desktop; sample.zip: org.kde.ark.desktop; sample.srt: org.aegisub.Aegisub.desktop; sample.vtt: org.kde.kate.desktop; sample |
| niri: a Windows program runs on double-click | pass | display: wayland-1 :0 /var/home/tester/.local/share/ajar/windows/hello64/prefix/drive_c/ajar-test/hello64.txt ran name=hello64 arch=x64 home-visible=no docs-visible=no bash: line 1: /proc/2323/environ: Permission denied bash: line 1: /proc/2325/environ: Permission denied |
| niri: the settings keeper ran, and the partition manager and USB writer are installed | pass | active kde-partitionmanager-26.12.0-1.fc45.x86_64 mediawriter-5.3.2-3.fc45.x86_64 /usr/share/applications/ajar-desktops.desktop |
| Test ran to the end | pass |  |
