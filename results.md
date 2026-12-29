| Check | Result | Detail |
|---|---|---|
| KDE Plasma: the installed system starts | pass |  |
| KDE Plasma: the test user is logged in | pass |  |
| Mac Apps: Darling is downloaded from Darling's own server, checked against its checksums and installed | pass | 43 s; : 80%   darling-20261228-589edfaa27-macho.tar.xz: 90%   darling-20261228-589edfaa27-macho.tar.xz: 100%   checked darling-20261228-589edfaa27-macho.tar.xz   darling-20261228-589edfaa27-host-x86_64.tar.xz: 15%   darling-20261228-589edfaa27-host-x86_64.tar.xz: 31%   darling-20261228-589edfaa27-ho |
| Mac Apps: Darling reports itself ready | pass | {"installed": true, "real_mac": false, "schema": 1, "darling": {"branch": "master", "commit": "589edfaa27", "install_prefix": "/opt/darling", "libexec": "/opt/darling/libexec/darling", "setuid": true}, "mode": {"selected": "root", "reason": "setuid-install", "privilege": "privileged"}, "host": {"use |
| Mac Apps: Darling's macOS shell starts (sw_vers, uname) | pass | ProductName:    macOS ProductVersion: 26.4 BuildVersion:   25E246 Darwin ajar 25.4.0 Darwin Kernel Version 25.4.0 x86_64 Setting up a new Darling prefix at /var/home/tester/.darling |
| Mac Apps: no macOS virtual machine is offered on a PC | pass | real_mac=False |
| Mac Apps: 14 real Mac apps tried, results published (failures included) | pass | 6 showed a window, 2 refused as Apple-silicon only, 6 didn't (see MAC-APPS.md) |
| Mac Apps: at least one real Mac app starts and shows its window | pass | VLC (Intel), KeePassXC (Intel), Transmission, Rectangle, Audacity, HandBrake |
| Mac Apps: an app made only for Apple silicon is refused before installing, with an explanation | pass | [{"name": "VLC (Apple silicon)", "file": "vlc-arm64.dmg", "source": "https://plug-mirror.rcac.purdue.edu/vlc/vlc/3.0.24/macosx/vlc-3.0.24-arm64.dmg", "kind": "arm64-only", "archs": ["arm64"], "version": "3.0.24", "can_run": false, "why": "Its code is only for Apple silicon (M1 and newer Macs). A PC' |
| Mac Apps: every app's processor type is detected before installing | pass | [["Firefox", ["x86_64", "arm64"]], ["VLC (Intel)", ["x86_64"]], ["VLC (Apple silicon)", ["arm64"]], ["KeePassXC (Intel)", ["x86_64"]], ["KeePassXC (Apple silicon)", ["arm64"]], ["Transmission", ["x86_64", "arm64"]], ["Rectangle", ["x86_64", "arm64"]], ["Maccy", ["x86_64", "arm64"]], ["AltTab", ["x86 |
| Test ran to the end | pass |  |
