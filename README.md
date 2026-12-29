# Phase 6 test: Mac apps with Darling

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461831860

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

# Mac apps tried on Ajar (phase 6 test)

Each app was downloaded from its official site, checked by Ajar's Mac Apps helper, installed and started with Darling (experimental) in a virtual PC. "Shows a window" means the app was still running after 25 seconds and its window changed the screen; the screenshot shows what was on screen. Apps marked "can't run on a PC" are made only for Apple silicon and are refused before anything is installed.

| App | File | Made for | Darling's app database | Result | Screenshot |
|---|---|---|---|---|---|
| Firefox 162.0.2 | firefox.dmg | x86_64, arm64 | not listed | still running after 25 seconds, but no window appeared | 40-mac-firefox.png |
| VLC (Intel) 3.0.24 | vlc-intel64.dmg | x86_64 | not listed | starts and shows a window | 40-mac-vlc-intel.png |
| VLC (Apple silicon) 3.0.24 | vlc-arm64.dmg | arm64 | not listed | can't run on a PC (refused before installing, with alternatives offered) | 40-mac-vlc-apple-silicon.png |
| KeePassXC (Intel) 2.8.0 | keepassxc-x86_64.dmg | x86_64 | not listed | starts and shows a window | 40-mac-keepassxc-intel.png |
| KeePassXC (Apple silicon) 2.8.0 | keepassxc-arm64.dmg | arm64 | not listed | can't run on a PC (refused before installing, with alternatives offered) | 40-mac-keepassxc-apple-silicon.png |
| Transmission 4.1.5 | transmission.dmg | x86_64, arm64 | not listed | starts and shows a window | 40-mac-transmission.png |
| Rectangle 2.0.7 | rectangle.dmg | x86_64, arm64 | not listed | starts and shows a window | 40-mac-rectangle.png |
| Maccy 2.8.0 | maccy.zip | x86_64, arm64 | not listed | didn't start (Darling stopped it after 1.0 s); Linux alternatives offered | 40-mac-maccy.png |
| AltTab 11.12.0 | alttab.zip | x86_64, arm64 | not listed | didn't start (Darling stopped it after 2.6 s); Linux alternatives offered | 40-mac-alttab.png |
| Audacity 4.0.2 | audacity-x86_64.dmg | x86_64 | not listed | starts and shows a window | 40-mac-audacity.png |
| HandBrake 1.12.0 | handbrake.dmg | x86_64, arm64 | not listed | starts and shows a window | 40-mac-handbrake.png |
| iTerm2 3.7.11 | iterm2.zip | x86_64, arm64 | not listed | didn't start (Darling stopped it after 1.4 s); Linux alternatives offered | 40-mac-iterm2.png |
| Stats 3.1.6 | stats.dmg | x86_64, arm64 | not listed | didn't start (Darling stopped it after 1.1 s); Linux alternatives offered | 40-mac-stats.png |
| Python (installer package) 3.14.11 | python.pkg | x86_64, arm64 | not listed | didn't start (Darling stopped it after 0.2 s); Linux alternatives offered | 40-mac-python-installer-package.png |
