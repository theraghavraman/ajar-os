# Phase 6 test: Extras on KDE Plasma

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461831860

| Check | Result | Detail |
|---|---|---|
| KDE Plasma: the installed system starts | pass |  |
| KDE Plasma: the test user is logged in | pass |  |
| KDE Plasma: phase 6 packages are in the image (Android, gaming, typing methods, fonts, screen reader, printing, scanning, backup, Mac app support, rescue tools) | pass | ALL-INSTALLED |
| KDE Plasma: no tracking: Fedora's system counting is off and Firefox sends no telemetry | pass | masked countme=0 0 telemetry-off |
| KDE Plasma: the new apps are in the menu (Mac Apps, Android Apps, Backup, Games, Drivers, Accessibility) | pass | 6 |
| KDE Plasma: Backup finds the USB drive (and only removable drives) | pass | [{"path": "/dev/sda", "uuid": "6BF3-DA0A", "label": "MYSTICK", "fstype": "exfat", "size": 4294967296, "mountpoint": null, "model": "QEMU     QEMU HARDDISK"}] |
| KDE Plasma: Backup copies the home folder to the USB drive | pass | Backup drive: MYSTICK (4 GB, exfat) Automatic backups on Backed up 78 files to MYSTICK (4 GB, exfat) in 1 seconds (3 MB new). / [  {   "id": "236a50c4",   "time": "2026-12-29T06:58:23.92837338Z",   "host": "ajar",   "label": "Tue 29 Dec 2026, 06:58  (ajar)"  } ] |
| KDE Plasma: automatic backup: the timer is on and backs up again when the last backup is a day old | pass | enabled Result=success / [  {   "id": "ef6868f1",   "time": "2026-12-29T06:58:28.521341711Z",   "host": "ajar",   "label": "Tue 29 Dec 2026, 06:58  (ajar)"  },  {   "id": "236a50c4",   "time": "2026-12-29T06:58:23.92837338Z",   "host": "ajar",   "label": "Tue 29 Dec 2026, 06:58  (ajar)"  } ] |
| KDE Plasma: restore puts the older backup back into a new folder, files identical, and nothing at home is overwritten | pass | Restored into: /var/home/tester/Restored Pictures/photo.jpg: OK Documents/letter.txt: OK Documents/Taxes/2026.txt: OK second version |
| KDE Plasma: restore of a single file works | pass | Restored into: /var/home/tester/One second version |
| KDE Plasma: the Backup window opens | pass | see 30-kde-backup.png |
| KDE Plasma: accessibility: screen reader (Orca) starts, magnifier and large text turn on | pass | ications/org.freedesktop.IBus.Panel.Wayland.Gtk3.desktop",  "ibus_engines": "['xkb:us::', 'libpinyin', 'm17n:hi:inscript2', 'm17n:ur:phonetic']",  "engines_available": [   "amharic",   "arabic",   "bengali",   "gujarati",   "hindi",   "hindi-phonetic",   "japanese",   "kannada",   "korean",   "malay |
| KDE Plasma: typing methods: Chinese (Pinyin), Hindi and Urdu are set up and available | pass | {"ibus_engines": "['xkb:us::', 'libpinyin', 'm17n:hi:inscript2', 'm17n:ur:phonetic']", "engines_available": ["amharic", "arabic", "bengali", "gujarati", "hindi", "hindi-phonetic", "japanese", "kannada", "korean", "malayalam", "persian", "pinyin", "suggestions", "tamil", "telugu", "thai", "urdu", "vi |
| KDE Plasma: accessibility settings turn off again | pass | "korean",   "malayalam",   "persian",   "pinyin",   "suggestions",   "tamil",   "telugu",   "thai",   "urdu",   "vietnamese"  ],  "orca": true } bash: line 1: /proc/3328/environ: Permission denied bash: line 1: /proc/3349/environ: Permission denied bash: line 1: /proc/3679/environ: Permission denied |
| KDE Plasma: Games: Lutris, GameMode, gamescope, MangoHud and controller support are ready; the performance overlay switch works | pass | {"lutris": true, "mangohud": true, "gamemode": true, "gamescope": true, "controller_rules": true, "steam": false, "heroic": false, "overlay_on": true, "controllers": []} |
| KDE Plasma: Games: before installing Steam it says Steam isn't open source and isn't packaged by Valve; saying no installs nothing | pass | Steam is Valve's game store. It is not open source. Ajar installs it from Flathub, where it is packaged by the Flathub community rather than by Valve. The first time it starts, Steam asks you to accept Valve's Steam Subscriber Agreement.  Download size: several hundred MB. |
| KDE Plasma: Drivers lists the graphics, Secure Boot and Bluetooth state, and finds nothing missing here | pass | {"graphics": [{"slot": "0000:00:01.0", "class": "0x030000", "vendor": "1af4", "device": "1050", "driver": "virtio-pci", "maker": "virtual (virtio)", "name": "Red Hat, Inc. Virtio 1.0 GPU (rev 01)"}], "nvidia_card": false, "nvidia_image": false, "nvidia_driver_loaded": false, "wifi": [], "secure_boot |
| KDE Plasma: the Drivers window opens | pass | see 32-kde-drivers.png |
| Test ran to the end | pass |  |
