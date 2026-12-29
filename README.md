# Phase 4 boot test: KDE Plasma

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461826524

| Check | Result | Detail |
|---|---|---|
| KDE Plasma: the installed system starts | pass |  |
| KDE Plasma: the image is the KDE Plasma image, with its own login screen | pass | ID=kde NAME=KDE Plasma SESSION=plasma SESSION_FILE=/usr/share/wayland-sessions/plasma.desktop DM=plasmalogin PROCESS=plasmashell PRETTY_NAME="Ajar 45 (KDE Plasma, based on Fedora)" alias /usr/lib/systemd/system/plasmalogin.service |
| KDE Plasma: automatic login set up for the test | pass |  |
| KDE Plasma: the test user is logged in through the login screen and the desktop is running | pass | 6987 colours; Remote=yes Type=tty Class=user ; Remote=no Type=unspecified Class=manager ; Remote=no Type=wayland Class=user ; PROC-RUNNING / 11    0 root   -     4344 user          -    no -; 12    0 root   -     4349 manager-early -    no -;  7 1000 tester -     3578 manager       -    no -;  9 100 |
| KDE Plasma: the screen shows a graphical desktop | pass | 6987 colours, see 01-kde-desktop.png |
| KDE Plasma: the Desktop Switcher lists every desktop and marks this one | pass | * kde            KDE Plasma       ghcr.io/theraghavraman/ajar-os:latest   gnome          GNOME            ghcr.io/theraghavraman/ajar-os-gnome:latest   cosmic         COSMIC           ghcr.io/theraghavraman/ajar-os-cosmic:latest   cinnamon       Cinnamon         ghcr.io/theraghavraman/ajar-os-cinnam |
| KDE Plasma: sample files open with a good app on double-click (9 of 9) | pass | sample.txt: org.kde.kate.desktop; sample.png: org.kde.gwenview.desktop; sample.svg: org.kde.gwenview.desktop; sample.pdf: org.kde.okular.desktop; sample.odt: libreoffice-writer.desktop; sample.zip: org.kde.ark.desktop; sample.srt: org.aegisub.Aegisub.desktop; sample.vtt: org.kde.kate.desktop; sample |
| KDE Plasma: a Windows program runs on double-click | warning | display: wayland-1 :2 bash: line 1: /proc/3578/environ: Permission denied bash: line 1: /proc/3580/environ: Permission denied bash: line 1: /proc/3787/environ: Permission denied cat: '/var/home/tester/.local/share/ajar/windows/*/prefix/drive_c/ajar-test/hello64.txt': No such file or directory |
| KDE Plasma: the settings keeper ran, and the partition manager and USB writer are installed | pass | active kde-partitionmanager-26.12.0-1.fc45.x86_64 mediawriter-5.3.2-3.fc45.x86_64 /usr/share/applications/ajar-desktops.desktop |
| Test ran to the end | pass |  |
