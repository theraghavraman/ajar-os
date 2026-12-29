# Phase 4 boot test: i3

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461826524

| Check | Result | Detail |
|---|---|---|
| i3: the installed system starts | pass |  |
| i3: the image is the i3 image, with its own login screen | pass | ID=i3 NAME=i3 SESSION=i3 SESSION_FILE=/usr/share/xsessions/i3.desktop DM=lightdm PROCESS=i3 PRETTY_NAME="Ajar 45 (i3, based on Fedora)" alias /usr/lib/systemd/system/lightdm.service |
| i3: automatic login set up for the test | pass |  |
| i3: the test user is logged in through the login screen and the desktop is running | pass | 1047 colours; Remote=yes Type=tty Class=user ; Remote=no Type=unspecified Class=manager ; Remote=no Type=x11 Class=user ; PROC-RUNNING / 11    0 root   -     3403 user          - no -; 12    0 root   -     3408 manager-early - no -;  6 1000 tester -     2471 manager       - no -;  9 1000 tester seat |
| i3: the screen shows a graphical desktop | pass | 1047 colours, see 01-i3-desktop.png |
| i3: the Desktop Switcher lists every desktop and marks this one | pass | kde            KDE Plasma       ghcr.io/theraghavraman/ajar-os:latest   gnome          GNOME            ghcr.io/theraghavraman/ajar-os-gnome:latest   cosmic         COSMIC           ghcr.io/theraghavraman/ajar-os-cosmic:latest   cinnamon       Cinnamon         ghcr.io/theraghavraman/ajar-os-cinnamon |
| i3: sample files open with a good app on double-click (9 of 9) | pass | sample.txt: org.kde.kate.desktop; sample.png: org.kde.gwenview.desktop; sample.svg: org.kde.gwenview.desktop; sample.pdf: org.kde.okular.desktop; sample.odt: libreoffice-writer.desktop; sample.zip: org.kde.ark.desktop; sample.srt: org.aegisub.Aegisub.desktop; sample.vtt: org.kde.kate.desktop; sample |
| i3: a Windows program runs on double-click | pass | var/home/tester/.local/share/ajar/windows/hello64/prefix/drive_c/ajar-test/hello64.txt ran name=hello64 arch=x64 home-visible=no docs-visible=no bash: line 1: /proc/2471/environ: Permission denied bash: line 1: /proc/2474/environ: Permission denied bash: line 1: /proc/5824/environ: Permission denied |
| i3: the settings keeper ran, and the partition manager and USB writer are installed | pass | active kde-partitionmanager-26.12.0-1.fc45.x86_64 mediawriter-5.3.2-3.fc45.x86_64 /usr/share/applications/ajar-desktops.desktop |
| Test ran to the end | pass |  |
