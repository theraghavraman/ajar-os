# Mac apps tried on Ajar (phase 6 test)

Results from the phase 6 test (GitHub Actions runs 52362086553 and 52381441508 (same results both times), Dec 28 2026). Mac Apps is experimental. Python's installer package now installs, but IDLE then stops: the package's after-install step needs a command Darling lacks, so a link IDLE needs is missing.

Each app was downloaded from its official site, checked by Ajar's Mac Apps helper, installed and started with Darling (experimental) in a virtual PC. "Shows a window" means the app was still running after 25 seconds and its window changed the screen; the screenshot shows what was on screen. Apps marked "can't run on a PC" are made only for Apple silicon and are refused before anything is installed.

| App | File | Made for | Darling's app database | Result | Screenshot |
|---|---|---|---|---|---|
| Firefox 162.0.2 | firefox.dmg | x86_64, arm64 | not listed | still running after 25 seconds, but no window appeared | 40-mac-firefox.png |
| VLC (Intel) 3.0.24 | vlc-intel64.dmg | x86_64 | gold | starts and shows a window | 40-mac-vlc-intel.png |
| VLC (Apple silicon) 3.0.24 | vlc-arm64.dmg | arm64 | gold | can't run on a PC (refused before installing, with alternatives offered) | 40-mac-vlc-apple-silicon.png |
| KeePassXC (Intel) 2.8.0 | keepassxc-x86_64.dmg | x86_64 | not listed | starts and shows a window | 40-mac-keepassxc-intel.png |
| KeePassXC (Apple silicon) 2.8.0 | keepassxc-arm64.dmg | arm64 | not listed | can't run on a PC (refused before installing, with alternatives offered) | 40-mac-keepassxc-apple-silicon.png |
| Transmission 4.1.5 | transmission.dmg | x86_64, arm64 | not listed | starts and shows a window | 40-mac-transmission.png |
| Rectangle 2.0.7 | rectangle.dmg | x86_64, arm64 | not listed | starts and shows a window | 40-mac-rectangle.png |
| Maccy 2.8.0 | maccy.zip | x86_64, arm64 | not listed | didn't start (Darling stopped it after 0.9 s); Linux alternatives offered | 40-mac-maccy.png |
| AltTab 11.12.0 | alttab.zip | x86_64, arm64 | not listed | didn't start (Darling stopped it after 2.5 s); Linux alternatives offered | 40-mac-alttab.png |
| Audacity 4.0.2 | audacity-x86_64.dmg | x86_64 | not listed | starts and shows a window | 40-mac-audacity.png |
| HandBrake 1.12.0 | handbrake.dmg | x86_64, arm64 | not listed | starts and shows a window | 40-mac-handbrake.png |
| iTerm2 3.7.11 | iterm2.zip | x86_64, arm64 | not listed | didn't start (Darling stopped it after 1.9 s); Linux alternatives offered | 40-mac-iterm2.png |
| Stats 3.1.6 | stats.dmg | x86_64, arm64 | not listed | didn't start (Darling stopped it after 1.1 s); Linux alternatives offered | 40-mac-stats.png |
| Python (installer package) 3.14.11 | python.pkg | x86_64, arm64 | gold | didn't start (Darling stopped it after 0.2 s); Linux alternatives offered | 40-mac-python-installer-package.png |
