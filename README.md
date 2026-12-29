# Phase 4 boot test: MATE

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461826524

| Check | Result | Detail |
|---|---|---|
| MATE: the installed system starts | pass |  |
| MATE: the image is the MATE image, with its own login screen | pass | ID=mate NAME=MATE SESSION=mate SESSION_FILE=/usr/share/xsessions/mate.desktop DM=lightdm PROCESS=mate-session PRETTY_NAME="Ajar 45 (MATE, based on Fedora)" alias /usr/lib/systemd/system/lightdm.service |
| MATE: automatic login set up for the test | pass |  |
| MATE: the test user is logged in through the login screen and the desktop is running | pass | 6049 colours; Remote=yes Type=tty Class=user ; Remote=no Type=unspecified Class=manager ; Remote=no Type=x11 Class=user ; PROC-RUNNING / 11    0 root   -     3532 user          - no -; 12    0 root   -     3539 manager-early - no -;  6 1000 tester -     2511 manager       - no -;  9 1000 tester seat |
| MATE: the screen shows a graphical desktop | pass | 6049 colours, see 01-mate-desktop.png |
| MATE: the Desktop Switcher lists every desktop and marks this one | pass | kde            KDE Plasma       ghcr.io/theraghavraman/ajar-os:latest   gnome          GNOME            ghcr.io/theraghavraman/ajar-os-gnome:latest   cosmic         COSMIC           ghcr.io/theraghavraman/ajar-os-cosmic:latest   cinnamon       Cinnamon         ghcr.io/theraghavraman/ajar-os-cinnamon |
| MATE: sample files open with a good app on double-click (9 of 9) | pass | sample.txt: pluma.desktop; sample.png: eom.desktop; sample.svg: eom.desktop; sample.pdf: atril.desktop; sample.odt: libreoffice-writer.desktop; sample.zip: engrampa.desktop; sample.srt: org.aegisub.Aegisub.desktop; sample.vtt: org.kde.kate.desktop; sample.mbox: ajar-mail-viewer.desktop |
| MATE: a Windows program runs on double-click | pass | efix/drive_c/ajar-test/hello64.txt ran name=hello64 arch=x64 home-visible=no docs-visible=no bash: line 1: /proc/2511/environ: Permission denied bash: line 1: /proc/2514/environ: Permission denied bash: line 1: /proc/2686/environ: Permission denied bash: line 1: /proc/5405/environ: Permission denied |
| MATE: the settings keeper ran, and the partition manager and USB writer are installed | pass | active kde-partitionmanager-26.12.0-1.fc45.x86_64 mediawriter-5.3.2-3.fc45.x86_64 /usr/share/applications/ajar-desktops.desktop |
| Test ran to the end | pass |  |
