# Phase 4 boot test: Cinnamon

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461826524

| Check | Result | Detail |
|---|---|---|
| Cinnamon: the installed system starts | pass |  |
| Cinnamon: the image is the Cinnamon image, with its own login screen | pass | ID=cinnamon NAME=Cinnamon SESSION=cinnamon SESSION_FILE=/usr/share/xsessions/cinnamon.desktop DM=lightdm PROCESS=cinnamon PRETTY_NAME="Ajar 45 (Cinnamon, based on Fedora)" alias /usr/lib/systemd/system/lightdm.service |
| Cinnamon: automatic login set up for the test | pass |  |
| Cinnamon: the test user is logged in through the login screen and the desktop is running | pass | 9057 colours; Remote=yes Type=tty Class=user ; Remote=no Type=unspecified Class=manager ; Remote=no Type=x11 Class=user ; PROC-RUNNING / 11    0 root   -     4016 user          - no -; 12    0 root   -     4028 manager-early - no -;  6 1000 tester -     2789 manager       - no -;  9 1000 tester seat |
| Cinnamon: the screen shows a graphical desktop | pass | 9057 colours, see 01-cinnamon-desktop.png |
| Cinnamon: the Desktop Switcher lists every desktop and marks this one | pass | kde            KDE Plasma       ghcr.io/theraghavraman/ajar-os:latest   gnome          GNOME            ghcr.io/theraghavraman/ajar-os-gnome:latest   cosmic         COSMIC           ghcr.io/theraghavraman/ajar-os-cosmic:latest * cinnamon       Cinnamon         ghcr.io/theraghavraman/ajar-os-cinnamon |
| Cinnamon: sample files open with a good app on double-click (9 of 9) | pass | sample.txt: org.kde.kate.desktop; sample.png: org.kde.gwenview.desktop; sample.svg: org.kde.gwenview.desktop; sample.pdf: org.kde.okular.desktop; sample.odt: libreoffice-writer.desktop; sample.zip: org.kde.ark.desktop; sample.srt: org.aegisub.Aegisub.desktop; sample.vtt: org.kde.kate.desktop; sample |
| Cinnamon: a Windows program runs on double-click | pass | efix/drive_c/ajar-test/hello64.txt ran name=hello64 arch=x64 home-visible=no docs-visible=no bash: line 1: /proc/2789/environ: Permission denied bash: line 1: /proc/2792/environ: Permission denied bash: line 1: /proc/2968/environ: Permission denied bash: line 1: /proc/5663/environ: Permission denied |
| Cinnamon: the settings keeper ran, and the partition manager and USB writer are installed | pass | active kde-partitionmanager-26.12.0-1.fc45.x86_64 mediawriter-5.3.2-3.fc45.x86_64 /usr/share/applications/ajar-desktops.desktop |
| Test ran to the end | pass |  |
