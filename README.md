# Phase 4 boot test: LXDE

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461826524

| Check | Result | Detail |
|---|---|---|
| LXDE: the installed system starts | pass |  |
| LXDE: the image is the LXDE image, with its own login screen | pass | ID=lxde NAME=LXDE SESSION=LXDE SESSION_FILE=/usr/share/xsessions/LXDE.desktop DM=lightdm PROCESS=lxsession PRETTY_NAME="Ajar 45 (LXDE, based on Fedora)" alias /usr/lib/systemd/system/lightdm.service |
| LXDE: automatic login set up for the test | pass |  |
| LXDE: the test user is logged in through the login screen and the desktop is running | pass | 5835 colours; Remote=yes Type=tty Class=user ; Remote=no Type=unspecified Class=manager ; Remote=no Type=x11 Class=user ; PROC-RUNNING / 11    0 root   -     3395 user          - no -; 12    0 root   -     3402 manager-early - no -;  6 1000 tester -     2454 manager       - no -;  9 1000 tester seat |
| LXDE: the screen shows a graphical desktop | pass | 5835 colours, see 01-lxde-desktop.png |
| LXDE: the Desktop Switcher lists every desktop and marks this one | pass | kde            KDE Plasma       ghcr.io/theraghavraman/ajar-os:latest   gnome          GNOME            ghcr.io/theraghavraman/ajar-os-gnome:latest   cosmic         COSMIC           ghcr.io/theraghavraman/ajar-os-cosmic:latest   cinnamon       Cinnamon         ghcr.io/theraghavraman/ajar-os-cinnamon |
| LXDE: sample files open with a good app on double-click (9 of 9) | pass | sample.txt: org.kde.kate.desktop; sample.png: org.kde.gwenview.desktop; sample.svg: org.kde.gwenview.desktop; sample.pdf: org.kde.okular.desktop; sample.odt: libreoffice-writer.desktop; sample.zip: org.kde.ark.desktop; sample.srt: org.aegisub.Aegisub.desktop; sample.vtt: org.kde.kate.desktop; sample |
| LXDE: a Windows program runs on double-click | warning | 7/environ: Permission denied bash: line 1: /proc/2627/environ: Permission denied bash: line 1: /proc/2722/environ: Permission denied bash: line 1: /proc/5006/environ: Permission denied cat: '/var/home/tester/.local/share/ajar/windows/*/prefix/drive_c/ajar-test/hello64.txt': No such file or directory |
| LXDE: the settings keeper ran, and the partition manager and USB writer are installed | pass | active kde-partitionmanager-26.12.0-1.fc45.x86_64 mediawriter-5.3.2-3.fc45.x86_64 /usr/share/applications/ajar-desktops.desktop |
| Test ran to the end | pass |  |
