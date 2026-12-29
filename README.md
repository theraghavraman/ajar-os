# Phase 2 VM test results

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461768036

| Check | Result | Detail |
|---|---|---|
| Image installed onto a virtual disk with bootc | pass |  |
| Installed system starts and accepts SSH | pass |  |
| Test user logged in to KDE Plasma | pass | colours: 6990 |
| Wine, umu-launcher and the phase 2 apps are installed | pass | wine-11.23 (Staging) usage: python3 /usr/bin/umu-run [-h] [-v] [--config CONFIG] [winetricks]  wine 11.23-1.fc45 wine-mono 11.3.0-1.fc45 mingw32-wine-gecko 2.47.4-11.fc45 mingw64-wine-gecko 2.47.4-11.fc45 winetricks 20260125-2.fc45 python3-pefile 2024.8.26-9.fc45 icoutils 0.32.3-21.fc45 python3-pyqt |
| SELinux rule that lets 32-bit Windows programs load is installed | pass | ajar_wine32 |
| Apps started by KDE get the desktop's display settings | pass | service manager: ['DISPLAY=:2', 'WAYLAND_DISPLAY=wayland-1'] desktop: ['WAYLAND_DISPLAY=wayland-1', 'DISPLAY=:2'] |
| The test can see which windows are open | pass | ["Home \u2014 Dolphin"] |
| Windows diagnostics collected | pass | see windows-diagnostics.txt |
| Windows programs open with Ajar's Windows App Runner | pass | application/vnd.microsoft.portable-executable ajar-windows.desktop ajar-windows.desktop |
| Warning shown before a downloaded Windows program runs | pass | This file came from https://downloads.example.invalid/hello64.exe. Files from the internet can harm your computer or steal your information. Only continue if you trust where it came from.  hello64 is |
| 64-bit Windows program runs (double-click) | pass | ran name=hello64 arch=x64 home-visible=no docs-visible=no |
| Windows program can't see personal files by default | pass | ran name=hello64 arch=x64 home-visible=no docs-visible=no |
| Windows program added to the app menu with its icon | pass | /var/home/tester/.local/share/applications/ajar-win-hello64.desktop Icon=/var/home/tester/.local/share/ajar/icons/win-hello64.png |
| Windows program starts again from the menu | pass | 2 |
| No second warning for a file already allowed | pass | [] |
| 32-bit Windows program runs | pass | ran name=hello32 arch=x86 home-visible=no docs-visible=no |
| Windows program sees Documents when the user allows it | pass | ran name=allowed arch=x64 home-visible=no docs-visible=yes |
| Windows batch file (.bat) runs | pass | ran batch |
| .msi installer installs and adds a menu entry | pass | /var/home/tester/.local/share/applications/ajar-win-ajar-test-app-0.desktop [{"time": 1798526680.9823713, "kind": "message", "id": "windows-installed", "title": "ajar-test-app is installed", "text": "ajar-test-app is in your app menu: Ajar Test App.", "details": null, "level": "info"}] |
| App installed from the .msi starts from the menu | pass | ran msi-app |
| When a Windows program fails, Linux, web and virtual machine choices are offered | pass | [{"time": 1798526744.316861, "kind": "choose", "id": "windows-failed", "title": "broken didn't start", "text": "broken didn't start with Wine. Not every Windows program works on Linux. You can look for a Linux version, use a web version, or run Windows itself in a virtual machine with your own Windo |
| Game mode runs a Windows program with Proton (umu-launcher) | pass | ran name=game arch=x64 home-visible=no docs-visible=no |
| Game mode hides personal files | pass | ran name=game arch=x64 home-visible=no docs-visible=no |
| Packages from every Linux family open with the Universal Installer | pass | ajar-test-arch-1.0.0-1-any.pkg.tar.zst application/x-arch-package ajar-test-deb_1.0.0_all.deb application/vnd.debian.binary-package ajar-test-rpm-1.0.0-1.noarch.rpm application/x-rpm ajar-test-tar-1.0.tar.gz application/x-compressed-tar Ajar_Test-x86_64.AppImage application/vnd.appimage hello_1.0_am |
| deb: source, signature and contents shown before installing (with internet warning) | pass | [{"time": 1798526809.5553544, "kind": "install-info", "id": "install-info", "name": "ajar-test-deb", "downloaded": true, "signature": "Not signed (normal for single .deb files; apt only checks signatures of repositories)", "family": "ubuntu", "answer": true}] |
| deb: installed in the ubuntu box and added to the menu (102 s) | pass | [Desktop Entry] Type=Application Name=Ajar Test DEB (on ajar-ubuntu) Exec=/usr/bin/distrobox-enter  -n ajar-ubuntu  --   ajar-test-deb  Icon=utilities-terminal Categories=Utility; StartupWMClass=/usr/share/applications/ajar-test-deb.desktop |
| deb: app starts from the menu and its dependency (jq) works | pass | {   "kind": "deb",   "distro": "ubuntu" } |
| rpm: source, signature and contents shown before installing (with internet warning) | pass | [{"time": 1798526916.939305, "kind": "install-info", "id": "install-info", "name": "ajar-test-rpm", "downloaded": true, "signature": "Not signed", "family": "fedora", "answer": true}] |
| rpm: installed in the fedora box and added to the menu (46 s) | pass | [Desktop Entry] Type=Application Name=Ajar Test RPM (on ajar-fedora) Exec=/usr/bin/distrobox-enter  -n ajar-fedora  --   ajar-test-rpm  Icon=utilities-terminal Categories=Utility; StartupWMClass=/usr/share/applications/ajar-test-rpm.desktop |
| rpm: app starts from the menu and its dependency (jq) works | pass | {   "kind": "rpm",   "distro": "fedora" } |
| arch: source, signature and contents shown before installing (with internet warning) | pass | [{"time": 1798526968.3142297, "kind": "install-info", "id": "install-info", "name": "ajar-test-arch", "downloaded": true, "signature": "Not signed (no .sig file next to it)", "family": "arch", "answer": true}] |
| arch: installed in the arch box and added to the menu (69 s) | pass | [Desktop Entry] Type=Application Name=Ajar Test ARCH (on ajar-arch) Exec=/usr/bin/distrobox-enter  -n ajar-arch  --   ajar-test-arch  Icon=utilities-terminal Categories=Utility; StartupWMClass=/usr/share/applications/ajar-test-arch.desktop |
| arch: app starts from the menu and its dependency (jq) works | pass | {   "kind": "arch",   "distro": "arch" } |
| AppImage: copied to Applications and added to the menu with its icon | pass | [Desktop Entry] Type=Application Name=Ajar Test AppImage Exec=/var/home/tester/Applications/Ajar-Test-AppImage.AppImage Categories=Utility; X-Ajar-Installed=true Icon=/var/home/tester/.local/share/ajar/icons/appimage-ajar-test-appimage.png Comment=AppImage X-AppImage-Path=/var/home/tester/Applicatio |
| AppImage: app starts from the menu | pass | {"kind":"appimage"} |
| Flatpak (.flatpakref): installed from Flathub | pass | org.kde.kcalc |
| Flatpak: app starts from the menu | pass | org.kde.kcalc |
| App in a .tar.gz: unpacked, added to the menu and starts | pass | /var/home/tester/.local/share/applications/tar-ajar-test-tar.desktop {"kind":"tar"} |
| Ordinary .tar.gz archive is handed to the archive manager (Ark) | pass | [{"time": 1798527112.8779955, "kind": "install-detect", "id": "install-detect", "path": "/var/home/tester/ajar-samples/packages/photos.tar.gz", "detail_kind": "tar"}, {"time": 1798527112.8866224, "kind": "open-ark", "id": "open-ark", "path": "/var/home/tester/ajar-samples/packages/photos.tar.gz"}] |
| Snap package: explains why and offers to look for the app elsewhere | pass | Snap packages need the Snap service, which changes system folders that are read-only on Ajar. Ajar can look for hello on Flathub and in the other app sources instead. |
| Installer script (.sh): shown first, then runs without administrator rights | pass | [{"time": 1798527118.9986558, "kind": "choose", "id": "script-confirm", "title": "Run install-tool.sh?", "text": "This is an installer script. It runs with your normal permissions, not as administrato |
| dnf, apt and pacman in a terminal point to the compatibility boxes | pass | /usr/libexec/ajar/shims/dnf /usr/libexec/ajar/shims/apt /usr/libexec/ajar/shims/pacman bash: cannot set terminal process group (27366): Inappropriate ioctl for device bash: no job control in this shell |
| 'dnf install' in a terminal installs into the Fedora box and the command works | pass | [2/4] Prepare transaction               100% / 111.0   B/s /   2.0   B /  00m00s [3/4] Installing perl-File-Find-0:1.44- 100% /   6.9 MiB/s /  42.5 KiB /  00m00s [4/4] Installing cowsay-0:3.8.4-6.fc45. 100% / 779.2 KiB/s /  89.6 KiB /  00m00s Complete! [Ajar] New commands: animalsay, cowsay, cowthin |
| 'apt install' in a terminal installs into the Ubuntu box | pass | update-alternatives: using /usr/bin/figlet-utf8 to provide /usr/bin/figlet (figlet) in auto mode Processing triggers for man-db (2.13.1-1build1)… [Ajar] New commands: chkfont, figlet, figlet-figlet, figlet-utf8, figlist, showfigfonts     _     _                / \   (_) __ _ _ __    / _ \  / // _` / |
| Ajar Apps lists apps from every source in one place | pass | Ajar Test AppImage (AppImage), Ajar Test TAR (Unpacked archive), ajar-test-app (Windows app), ajar-test-arch (Arch Linux box), ajar-test-deb (Ubuntu box), ajar-test-deb (Ubuntu box), ajar-test-rpm (Fedora box), allowed-files (Windows app), another-program (Windows app), broken (Windows app), game (W |
| Ajar Apps search finds apps on Flathub and in the Linux boxes | pass | Arch Linux box, Fedora box, Flathub, Ubuntu box |
| Ajar Apps removes an AppImage and its menu entry | pass | ls: cannot access '/var/home/tester/Applications/Ajar-Test-AppImage.AppImage': No such file or directory ls: cannot access '/var/home/tester/.local/share/applications/appimage-ajar-test-appimage.desktop': No such file or directory |
| Ajar Apps removes a .deb app from its box and the menu | pass | dpkg-query: package 'ajar-test-deb' is not installed and no information is available Use dpkg --info (= dpkg-deb --info) to examine archive files. ls: cannot access '/var/home/tester/.local/share/applications/ajar-ubuntu-ajar-test-deb.desktop': No such file or directory |
| Every file type in Ajar's list has a default app in the image | pass | 205 types |
| File types: documents (16/16 open with a good default app) | pass | sample.odt [sample.odt — LibreOffice Writer], sample.ods [sample.ods — LibreOffice Calc], sample.odp [sample.odp — LibreOffice Impress], sample.odg [sample.odg — LibreOffice Draw], sample.docx [sample.docx — LibreOffice Writer], sample.xlsx [sample.xlsx — LibreOffice Calc], sample.pptx [sample.pptx  |
| File types: ebooks (3/3 open with a good default app) | pass | sample.epub [Ajar sample — Okular], sample.fb2 [Ajar sample — Okular], sample.djvu [sample.djvu — Okular] |
| File types: images (13/13 open with a good default app) | pass | sample.png [sample.png - 400x300 - 100% — Gwenview], sample.jpg [sample.jpg - 400x300 - 100% — Gwenview], sample.gif [sample.gif - 400x300 - 100% — Gwenview], sample.webp [sample.webp - 400x300 - 100% — Gwenview], sample.tiff [sample.tiff - 400x300 - 100% — Gwenview], sample.bmp [sample.bmp - 400x30 |
| File types: video (5/5 open with a good default app) | pass | sample.mp4 [sample.mp4 — Haruna], sample.mkv [sample.mkv — Haruna], sample.webm [sample.webm — Haruna], sample.avi [sample.avi — Haruna], sample.mov [sample.mov — Haruna] |
| File types: audio (6/6 open with a good default app) | pass | sample.mp3 [sample.mp3 — Elisa], sample.flac [sample.flac — Elisa], sample.ogg [sample.ogg — Elisa], sample.opus [sample.opus — Elisa], sample.wav [sample.wav — Elisa], sample.m4a [sample.m4a — Elisa] |
| File types: archives (4/4 open with a good default app) | pass | sample.zip [sample.zip — Ark], sample.7z [sample.7z — Ark], readme.txt.gz [app window only: Ark] |
| File types: 3d (7/7 open with a good default app) | pass | sample.stl [(1/1) sample.stl - F3D], sample.obj [(1/1) sample.obj - F3D], sample.ply [(1/1) sample.ply - F3D], sample.gltf [(1/1) sample.gltf - F3D], sample.glb [(1/1) sample.glb - F3D], sample.3mf [(1/1) sample.3mf - F3D], sample.dxf [sample.dxf — LibreOffice Draw] |
| File types: fonts (2/2 open with a good default app) | pass | sample.ttf [file:///var/home/tester/Samples/fonts/sample.ttf — Font View], sample.otf [file:///var/home/tester/Samples/fonts/sample.otf — Font View] |
| File types: code (10/10 open with a good default app) | pass | sample.py [sample.py — Kate], sample.c [sample.c — Kate], sample.js [sample.js — Kate], sample.json [sample.json — Kate], sample.yaml [sample.yaml — Kate], sample.md [sample.md — Kate], sample.txt [sample.txt — Kate], sample.rs [sample.rs — Kate], sample.sql [sample.sql — Kate], sample.html [app win |
| File types: databases (1/1 open with a good default app) | pass | sample.sqlite [DB Browser for SQLite - /var/home/tester/Samples/databases/s] |
| File types: email (2/2 open with a good default app) | pass | sample.eml [Ajar sample email - Mozilla Thunderbird] |
| File types: subtitles (3/3 open with a good default app) | pass | sample.srt [sample.srt - Aegisub 3.5.1], sample.vtt [sample.vtt — Kate], sample.ass [sample.ass — Kate] |
| File types: torrents (1/1 open with a good default app) | pass | sample.torrent [sample.mbox - Mailbox Viewer] |
| File types: disk-images (3/3 open with a good default app) | pass | sample.iso, sample.img, sample.qcow2 |
| Thumbnails for pictures, videos, PDFs, fonts and 3D models (27 of 27) | pass | all shown |
| Thumbnails for other files (28 of 66 in total) | pass | shown as icons: readme.txt.gz, sample.3mf, sample.7z, sample.ass, sample.csv, sample.djvu, sample.doc, sample.dxf, sample.eml, sample.epub, sample.fb2, sample.flac, sample.img, sample.iso, sample.key, sample.m4a, sample.mbox, sample.mp3, sample.numbers, sample.odg, sample.odp, sample.ods, sample.odt |
| A file with no name ending is identified by its content and opened with the right app | pass | [{"time": 1798528370.7991345, "kind": "whatis", "id": "whatis", "path": "/var/home/tester/ajar-samples/files/photo-without-ending", "mime": "image/png", "description": "PNG image data, 400 x 300, 16-bit/color RGBA, non-interlaced"}, {"time": 1798528370.9150376, "kind": "whatis", "id": "whatis", "pat |
| An unknown file gets a plain explanation and choices | pass | [{"time": 1798528370.9152217, "kind": "choose", "id": "whatis-unknown", "title": "Unknown file", "text": "Ajar couldn't tell what mystery.xyzq is. It may belong to a program that is the only one able to open it. You can try to open it as text, or search the web for its name ending.", "details": "dat |
| Disk image (.iso): the files inside can be opened | pass | [{"time": 1798528379.716371, "kind": "disk-mounted", "id": "disk-mounted", "mounts": ["/run/media/tester/AJARSAMPLE1"]}] |
