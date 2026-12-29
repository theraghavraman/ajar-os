# Phase 6 test: Extras on GNOME

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461831860

| Check | Result | Detail |
|---|---|---|
| GNOME: the installed system starts | pass |  |
| GNOME: the test user is logged in | pass |  |
| GNOME: phase 6 packages are in the image (Android, gaming, typing methods, fonts, screen reader, printing, scanning, backup, Mac app support, rescue tools) | pass | ALL-INSTALLED |
| GNOME: no tracking: Fedora's system counting is off and Firefox sends no telemetry | pass | masked countme=0 0 telemetry-off |
| GNOME: the new apps are in the menu (Mac Apps, Android Apps, Backup, Games, Drivers, Accessibility) | pass | 6 |
| GNOME: Backup finds the USB drive (and only removable drives) | pass | [{"path": "/dev/sda", "uuid": "7BB3-D515", "label": "MYSTICK", "fstype": "exfat", "size": 4294967296, "mountpoint": null, "model": "QEMU     QEMU HARDDISK"}] |
| GNOME: Backup copies the home folder to the USB drive | pass | Backup drive: MYSTICK (4 GB, exfat) Automatic backups on Backed up 32 files to MYSTICK (4 GB, exfat) in 1 seconds (3 MB new). / [  {   "id": "c747271b",   "time": "2026-12-29T06:37:15.283754879Z",   "host": "ip-10-0-2-15.us-west-2.compute.internal",   "label": "Tue 29 Dec 2026, 06:37  (ip-10-0-2-15. |
| GNOME: automatic backup: the timer is on and backs up again when the last backup is a day old | pass | enabled Result=success / te.internal",   "label": "Tue 29 Dec 2026, 06:37  (ip-10-0-2-15.us-west-2.compute.internal)"  },  {   "id": "c747271b",   "time": "2026-12-29T06:37:15.283754879Z",   "host": "ip-10-0-2-15.us-west-2.compute.internal",   "label": "Tue 29 Dec 2026, 06:37  (ip-10-0-2-15.us-west- |
| GNOME: restore puts the older backup back into a new folder, files identical, and nothing at home is overwritten | pass | Restored into: /var/home/tester/Restored Pictures/photo.jpg: OK Documents/letter.txt: OK Documents/Taxes/2026.txt: OK second version |
| GNOME: restore of a single file works | pass | Restored into: /var/home/tester/One second version |
| GNOME: the Backup window opens | pass | see 30-gnome-backup.png |
| GNOME: accessibility: screen reader (Orca) starts, magnifier and large text turn on | pass | es": "[('xkb', 'us'), ('ibus', 'libpinyin'), ('ibus', 'm17n:hi:inscript2'), ('ibus', 'm17n:ur:phonetic')]",  "ibus_engines": "['xkb:us::eng', 'libpinyin', 'm17n:hi:inscript2', 'm17n:ur:phonetic']",  "engines_available": [   "amharic",   "arabic",   "bengali",   "gujarati",   "hindi",   "hindi-phonet |
| GNOME: typing methods: Chinese (Pinyin), Hindi and Urdu are set up and available | pass | {"ibus_engines": "['xkb:us::eng', 'libpinyin', 'm17n:hi:inscript2', 'm17n:ur:phonetic']", "engines_available": ["amharic", "arabic", "bengali", "gujarati", "hindi", "hindi-phonetic", "japanese", "kannada", "korean", "malayalam", "persian", "pinyin", "suggestions", "tamil", "telugu", "thai", "urdu",  |
| GNOME: accessibility settings turn off again | pass | ",   "hindi-phonetic",   "japanese",   "kannada",   "korean",   "malayalam",   "persian",   "pinyin",   "suggestions",   "tamil",   "telugu",   "thai",   "urdu",   "vietnamese"  ],  "orca": true } bash: line 1: /proc/3100/environ: Permission denied bash: line 1: /proc/3102/environ: Permission denied |
| GNOME: Games: Lutris, GameMode, gamescope, MangoHud and controller support are ready; the performance overlay switch works | pass | {"lutris": true, "mangohud": true, "gamemode": true, "gamescope": true, "controller_rules": true, "steam": false, "heroic": false, "overlay_on": true, "controllers": []} |
| GNOME: Games: before installing Steam it says Steam isn't open source and isn't packaged by Valve; saying no installs nothing | pass | Steam is Valve's game store. It is not open source. Ajar installs it from Flathub, where it is packaged by the Flathub community rather than by Valve. The first time it starts, Steam asks you to accept Valve's Steam Subscriber Agreement.  Download size: several hundred MB. |
| GNOME: Drivers lists the graphics, Secure Boot and Bluetooth state, and finds nothing missing here | pass | {"graphics": [{"slot": "0000:00:01.0", "class": "0x030000", "vendor": "1af4", "device": "1050", "driver": "virtio-pci", "maker": "virtual (virtio)", "name": "Red Hat, Inc. Virtio 1.0 GPU (rev 01)"}], "nvidia_card": false, "nvidia_image": false, "nvidia_driver_loaded": false, "wifi": [], "secure_boot |
| GNOME: the Drivers window opens | pass | see 32-gnome-drivers.png |
| Test ran to the end | pass |  |
