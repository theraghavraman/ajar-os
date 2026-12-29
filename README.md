# Phase 4 boot test: Miracle WM

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461826524

| Check | Result | Detail |
|---|---|---|
| Miracle WM: the installed system starts | pass |  |
| Miracle WM: the image is the Miracle WM image, with its own login screen | pass | ID=miracle NAME=Miracle WM SESSION=miracle-wm SESSION_FILE=/usr/share/wayland-sessions/miracle-wm.desktop DM=sddm PROCESS=miracle-wm PRETTY_NAME="Ajar 45 (Miracle WM, based on Fedora)" alias /usr/lib/systemd/system/sddm.service |
| Miracle WM: automatic login set up for the test | pass |  |
| Miracle WM: the test user is logged in through the login screen and the desktop is running | pass | 16025 colours; Remote=yes Type=tty Class=user ; Remote=no Type=unspecified Class=manager ; Remote=no Type=wayland Class=user ; PROC-RUNNING / 10    0 root   -     3318 user          -    no -; 11    0 root   -     3323 manager-early -    no -;  6 1000 tester -     2707 manager       -    no -;  8 10 |
| Miracle WM: the screen shows a graphical desktop | pass | 16025 colours, see 01-miracle-desktop.png |
| Miracle WM: the Desktop Switcher lists every desktop and marks this one | pass | kde            KDE Plasma       ghcr.io/theraghavraman/ajar-os:latest   gnome          GNOME            ghcr.io/theraghavraman/ajar-os-gnome:latest   cosmic         COSMIC           ghcr.io/theraghavraman/ajar-os-cosmic:latest   cinnamon       Cinnamon         ghcr.io/theraghavraman/ajar-os-cinnamon |
| Miracle WM: sample files open with a good app on double-click (9 of 9) | pass | sample.txt: org.kde.kate.desktop; sample.png: org.kde.gwenview.desktop; sample.svg: org.kde.gwenview.desktop; sample.pdf: org.kde.okular.desktop; sample.odt: libreoffice-writer.desktop; sample.zip: org.kde.ark.desktop; sample.srt: org.aegisub.Aegisub.desktop; sample.vtt: org.kde.kate.desktop; sample |
| Miracle WM: a Windows program runs on double-click | pass | display: wayland-0 :0 /var/home/tester/.local/share/ajar/windows/hello64/prefix/drive_c/ajar-test/hello64.txt ran name=hello64 arch=x64 home-visible=no docs-visible=no bash: line 1: /proc/2707/environ: Permission denied bash: line 1: /proc/2709/environ: Permission denied |
| Miracle WM: the settings keeper ran, and the partition manager and USB writer are installed | pass | active kde-partitionmanager-26.12.0-1.fc45.x86_64 mediawriter-5.3.2-3.fc45.x86_64 /usr/share/applications/ajar-desktops.desktop |
| Test ran to the end | pass |  |
