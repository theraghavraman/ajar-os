# Phase 4 boot test: Xfce

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461826524

| Check | Result | Detail |
|---|---|---|
| Xfce: the installed system starts | pass |  |
| Xfce: the image is the Xfce image, with its own login screen | pass | ID=xfce NAME=Xfce SESSION=xfce SESSION_FILE=/usr/share/xsessions/xfce.desktop DM=lightdm PROCESS=xfce4-session PRETTY_NAME="Ajar 45 (Xfce, based on Fedora)" alias /usr/lib/systemd/system/lightdm.service |
| Xfce: automatic login set up for the test | pass |  |
| Xfce: the test user is logged in through the login screen and the desktop is running | pass | 6471 colours; Remote=yes Type=tty Class=user ; Remote=no Type=unspecified Class=manager ; Remote=no Type=x11 Class=user ; PROC-RUNNING / 11    0 root   -     3360 user          - no -; 12    0 root   -     3367 manager-early - no -;  6 1000 tester -     2468 manager       - no -;  9 1000 tester seat |
| Xfce: the screen shows a graphical desktop | pass | 6471 colours, see 01-xfce-desktop.png |
| Xfce: the Desktop Switcher lists every desktop and marks this one | pass | kde            KDE Plasma       ghcr.io/theraghavraman/ajar-os:latest   gnome          GNOME            ghcr.io/theraghavraman/ajar-os-gnome:latest   cosmic         COSMIC           ghcr.io/theraghavraman/ajar-os-cosmic:latest   cinnamon       Cinnamon         ghcr.io/theraghavraman/ajar-os-cinnamon |
| Xfce: sample files open with a good app on double-click (9 of 9) | pass | sample.txt: org.kde.kate.desktop; sample.png: org.kde.gwenview.desktop; sample.svg: org.kde.gwenview.desktop; sample.pdf: org.kde.okular.desktop; sample.odt: libreoffice-writer.desktop; sample.zip: org.kde.ark.desktop; sample.srt: org.aegisub.Aegisub.desktop; sample.vtt: org.kde.kate.desktop; sample |
| Xfce: a Windows program runs on double-click | pass | efix/drive_c/ajar-test/hello64.txt ran name=hello64 arch=x64 home-visible=no docs-visible=no bash: line 1: /proc/2468/environ: Permission denied bash: line 1: /proc/2470/environ: Permission denied bash: line 1: /proc/2643/environ: Permission denied bash: line 1: /proc/5140/environ: Permission denied |
| Xfce: the settings keeper ran, and the partition manager and USB writer are installed | pass | active kde-partitionmanager-26.12.0-1.fc45.x86_64 mediawriter-5.3.2-3.fc45.x86_64 /usr/share/applications/ajar-desktops.desktop |
| Test ran to the end | pass |  |
