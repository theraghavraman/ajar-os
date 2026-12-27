# Phase 4 switch test

- Commit: eed92fa (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52163246276

| Check | Result | Detail |
|---|---|---|
| KDE Plasma is running before the switch | pass |  |
| Desktop Switcher: GNOME is downloaded and waits for a restart | pass | rc=0, 192 s; {  "current": "kde",  "staged": "gnome",  "previous": null,  "deployments": [   {    "ref": "ostree-unverified-registry:ghcr.io/theraghavraman/ajar-os-gnome:latest",    "image": "ajar-os-gnome",    "booted": false,    "staged": true,    "pinned": false   },   {    "ref": "ostree-unverif |
| One restart starts the new system | pass | t   60 Dec 27 20:11 .private -rw-r--r--.  1 root root  664 Dec 27 20:14 staged-deployment ● ostree-finalize-staged.service - OSTree Finalize Staged Deployment      Loaded: loaded (/usr/lib/systemd/system/ostree-finalize-staged.service; static)     Drop-In: /usr/lib/systemd/system/service.d           |
| After the switch: GNOME is running and the test user is logged in | pass | ID=gnome NAME=GNOME SESSION=gnome SESSION_FILE=/usr/share/wayland-sessions/gnome.desktop DM=gdm PROCESS=gnome-shell my own file --- --- [Appearance] style=AjarTestKDELook |
| After the switch: personal files are still there | pass | ID=gnome NAME=GNOME SESSION=gnome SESSION_FILE=/usr/share/wayland-sessions/gnome.desktop DM=gdm PROCESS=gnome-shell my own file --- --- [Appearance] style=AjarTestKDELook |
| After the switch: KDE's look settings are kept aside, not used by GNOME | pass | ID=gnome NAME=GNOME SESSION=gnome SESSION_FILE=/usr/share/wayland-sessions/gnome.desktop DM=gdm PROCESS=gnome-shell my own file --- --- [Appearance] style=AjarTestKDELook |
| The Desktop Switcher offers to go back to KDE Plasma | pass | d": null,  "previous": "kde",  "deployments": [   {    "ref": "ostree-unverified-registry:ghcr.io/theraghavraman/ajar-os-gnome:latest",    "image": "ajar-os-gnome",    "booted": true,    "staged": false,    "pinned": false   },   {    "ref": "ostree-unverified-registry:ghcr.io/theraghavraman/ajar-os |
| Go back: ready after one restart | pass |  |
| After going back: KDE Plasma is running again | pass | ID=kde NAME=KDE Plasma SESSION=plasma SESSION_FILE=/usr/share/wayland-sessions/plasma.desktop DM=plasmalogin PROCESS=plasmashell my own file --- [Appearance] style=AjarTestKDELook --- [Appearance] style=AjarTestGNOMELook |
| After going back: files are there and KDE's own look settings are back, GNOME's kept for later | pass | ID=kde NAME=KDE Plasma SESSION=plasma SESSION_FILE=/usr/share/wayland-sessions/plasma.desktop DM=plasmalogin PROCESS=plasmashell my own file --- [Appearance] style=AjarTestKDELook --- [Appearance] style=AjarTestGNOMELook |
| Test ran to the end | pass |  |
