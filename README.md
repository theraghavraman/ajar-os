# Phase 4 boot test: LXQt

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461826524

| Check | Result | Detail |
|---|---|---|
| LXQt: the installed system starts | pass |  |
| LXQt: the image is the LXQt image, with its own login screen | pass | ID=lxqt NAME=LXQt SESSION=lxqt SESSION_FILE=/usr/share/xsessions/lxqt.desktop DM=sddm PROCESS=lxqt-session PRETTY_NAME="Ajar 45 (LXQt, based on Fedora)" alias /usr/lib/systemd/system/sddm.service |
| LXQt: automatic login set up for the test | pass |  |
| LXQt: the test user is logged in through the login screen and the desktop is running | pass | 4110 colours; Remote=yes Type=tty Class=user ; Remote=no Type=unspecified Class=manager ; Remote=no Type=x11 Class=user ; PROC-RUNNING / 11    0 root   -     2887 user          -    no -; 12    0 root   -     2894 manager-early -    no -;  6 1000 tester -     2331 manager       -    no -;  9 1000 te |
| LXQt: the screen shows a graphical desktop | pass | 4110 colours, see 01-lxqt-desktop.png |
| LXQt: the Desktop Switcher lists every desktop and marks this one | pass | kde            KDE Plasma       ghcr.io/theraghavraman/ajar-os:latest   gnome          GNOME            ghcr.io/theraghavraman/ajar-os-gnome:latest   cosmic         COSMIC           ghcr.io/theraghavraman/ajar-os-cosmic:latest   cinnamon       Cinnamon         ghcr.io/theraghavraman/ajar-os-cinnamon |
| LXQt: sample files open with a good app on double-click (9 of 9) | pass | sample.txt: org.kde.kate.desktop; sample.png: org.kde.gwenview.desktop; sample.svg: org.kde.gwenview.desktop; sample.pdf: org.kde.okular.desktop; sample.odt: libreoffice-writer.desktop; sample.zip: org.kde.ark.desktop; sample.srt: org.aegisub.Aegisub.desktop; sample.vtt: org.kde.kate.desktop; sample |
| LXQt: a Windows program runs on double-click | pass | efix/drive_c/ajar-test/hello64.txt ran name=hello64 arch=x64 home-visible=no docs-visible=no bash: line 1: /proc/2331/environ: Permission denied bash: line 1: /proc/2333/environ: Permission denied bash: line 1: /proc/2501/environ: Permission denied bash: line 1: /proc/4040/environ: Permission denied |
| LXQt: the settings keeper ran, and the partition manager and USB writer are installed | pass | active kde-partitionmanager-26.12.0-1.fc45.x86_64 mediawriter-5.3.2-3.fc45.x86_64 /usr/share/applications/ajar-desktops.desktop |
| Test ran to the end | pass |  |
