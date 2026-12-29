# Phase 4 boot test: Budgie

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461826524

| Check | Result | Detail |
|---|---|---|
| Budgie: the installed system starts | pass |  |
| Budgie: the image is the Budgie image, with its own login screen | pass | ID=budgie NAME=Budgie SESSION=budgie-desktop SESSION_FILE=/usr/share/wayland-sessions/budgie-desktop.desktop DM=lightdm PROCESS=budgie-panel PRETTY_NAME="Ajar 45 (Budgie, based on Fedora)" alias /usr/lib/systemd/system/lightdm.service |
| Budgie: automatic login set up for the test | pass |  |
| Budgie: the test user is logged in through the login screen and the desktop is running | pass | 4703 colours; Remote=no Type=wayland Class=user ; Remote=yes Type=tty Class=user ; Remote=no Type=unspecified Class=manager ; PROC-RUNNING / 36 1000 tester seat0 2960 user          - no -; 38    0 root   -     5113 user          - no -; 39    0 root   -     5118 manager-early - no -;  6 1000 tester  |
| Budgie: the screen shows a graphical desktop | pass | 4703 colours, see 01-budgie-desktop.png |
| Budgie: the Desktop Switcher lists every desktop and marks this one | pass | kde            KDE Plasma       ghcr.io/theraghavraman/ajar-os:latest   gnome          GNOME            ghcr.io/theraghavraman/ajar-os-gnome:latest   cosmic         COSMIC           ghcr.io/theraghavraman/ajar-os-cosmic:latest   cinnamon       Cinnamon         ghcr.io/theraghavraman/ajar-os-cinnamon |
| Budgie: sample files open with a good app on double-click (9 of 9) | pass | sample.txt: org.kde.kate.desktop; sample.png: org.kde.gwenview.desktop; sample.svg: org.kde.gwenview.desktop; sample.pdf: org.kde.okular.desktop; sample.odt: libreoffice-writer.desktop; sample.zip: org.kde.ark.desktop; sample.srt: org.aegisub.Aegisub.desktop; sample.vtt: org.kde.kate.desktop; sample |
| Budgie: a Windows program runs on double-click | pass | var/home/tester/.local/share/ajar/windows/hello64/prefix/drive_c/ajar-test/hello64.txt ran name=hello64 arch=x64 home-visible=no docs-visible=no bash: line 1: /proc/2734/environ: Permission denied bash: line 1: /proc/2736/environ: Permission denied bash: line 1: /proc/4193/environ: Permission denied |
| Budgie: the settings keeper ran, and the partition manager and USB writer are installed | pass | active kde-partitionmanager-26.12.0-1.fc45.x86_64 mediawriter-5.3.2-3.fc45.x86_64 /usr/share/applications/ajar-desktops.desktop |
| Test ran to the end | pass |  |
