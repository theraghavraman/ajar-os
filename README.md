# Phase 4 boot test: COSMIC

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461826524

| Check | Result | Detail |
|---|---|---|
| COSMIC: the installed system starts | pass |  |
| COSMIC: the image is the COSMIC image, with its own login screen | pass | ID=cosmic NAME=COSMIC SESSION=cosmic SESSION_FILE=/usr/share/wayland-sessions/cosmic.desktop DM=cosmic-greeter PROCESS=cosmic-comp PRETTY_NAME="Ajar 45 (COSMIC, based on Fedora)" alias /usr/lib/systemd/system/cosmic-greeter.service |
| COSMIC: automatic login set up for the test | pass | [terminal] vt = "1"  [general] service = "cosmic-greeter"  [default_session] command = "cosmic-greeter-start" user = "cosmic-greeter"  [initial_session] command = "start-cosmic" user = "tester" ExecStart=greetd --config /etc/greetd/cosmic-greeter.toml |
| COSMIC: the test user is logged in through the login screen and the desktop is running | pass | 1885 colours; Remote=no Type=wayland Class=user ; Remote=yes Type=tty Class=user ; Remote=no Type=unspecified Class=manager ; PROC-RUNNING / 35 1000 tester seat0 2955 user          tty1 no -; 37    0 root   -     5270 user          -    no -; 38    0 root   -     5275 manager-early -    no -;  6 100 |
| COSMIC: the screen shows a graphical desktop | pass | 1885 colours, see 01-cosmic-desktop.png |
| COSMIC: the Desktop Switcher lists every desktop and marks this one | pass | kde            KDE Plasma       ghcr.io/theraghavraman/ajar-os:latest   gnome          GNOME            ghcr.io/theraghavraman/ajar-os-gnome:latest * cosmic         COSMIC           ghcr.io/theraghavraman/ajar-os-cosmic:latest   cinnamon       Cinnamon         ghcr.io/theraghavraman/ajar-os-cinnamon |
| COSMIC: sample files open with a good app on double-click (9 of 9) | pass | sample.txt: com.system76.CosmicEdit.desktop; sample.png: org.kde.gwenview.desktop; sample.svg: org.kde.gwenview.desktop; sample.pdf: org.kde.okular.desktop; sample.odt: libreoffice-writer.desktop; sample.zip: org.kde.ark.desktop; sample.srt: org.aegisub.Aegisub.desktop; sample.vtt: org.kde.kate.desk |
| COSMIC: a Windows program runs on double-click | pass | display: wayland-1 :1 /var/home/tester/.local/share/ajar/windows/hello64/prefix/drive_c/ajar-test/hello64.txt ran name=hello64 arch=x64 home-visible=no docs-visible=no bash: line 1: /proc/2731/environ: Permission denied bash: line 1: /proc/2734/environ: Permission denied |
| COSMIC: the settings keeper ran, and the partition manager and USB writer are installed | pass | active kde-partitionmanager-26.12.0-1.fc45.x86_64 mediawriter-5.3.2-3.fc45.x86_64 /usr/share/applications/ajar-desktops.desktop |
| Test ran to the end | pass |  |
