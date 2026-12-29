# Phase 4 switch test

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461826524

| Check | Result | Detail |
|---|---|---|
| KDE Plasma is running before the switch | pass |  |
| Desktop Switcher: GNOME is downloaded and waits for a restart | pass | rc=0, 413 s; {  "current": "kde",  "staged": "gnome",  "previous": null,  "deployments": [   {    "ref": "ostree-unverified-registry:10.0.2.2:5000/ajar-os-gnome:latest",    "image": "ajar-os-gnome",    "booted": false,    "staged": true,    "pinned": false   },   {    "ref": "ostree-unverified-regis |
| One restart starts the new system | pass | AVC avc:  denied  { open } for  pid=782 comm="bootupctl" path="/sysroot/.bootc-aleph.json" dev="vda3" ino=377325 scontext=system_u:system_r:bootupd_t:s0 tcontext=system_u:object_r:default_t:s0 tclass=file permissive=1 [  405.117195] ajar systemd[1]: Starting ostree-finalize-staged-hold.service - Hol |
| After the switch: GNOME is running and the test user is logged in | pass | ID=gnome NAME=GNOME SESSION=gnome SESSION_FILE=/usr/share/wayland-sessions/gnome.desktop DM=gdm PROCESS=gnome-shell my own file --- --- [Appearance] style=AjarTestKDELook |
| After the switch: personal files are still there | pass | ID=gnome NAME=GNOME SESSION=gnome SESSION_FILE=/usr/share/wayland-sessions/gnome.desktop DM=gdm PROCESS=gnome-shell my own file --- --- [Appearance] style=AjarTestKDELook |
| After the switch: KDE's look settings are kept aside, not used by GNOME | pass | ID=gnome NAME=GNOME SESSION=gnome SESSION_FILE=/usr/share/wayland-sessions/gnome.desktop DM=gdm PROCESS=gnome-shell my own file --- --- [Appearance] style=AjarTestKDELook |
| The Desktop Switcher offers to go back to KDE Plasma | pass | : "gnome",  "staged": null,  "previous": "kde",  "deployments": [   {    "ref": "ostree-unverified-registry:10.0.2.2:5000/ajar-os-gnome:latest",    "image": "ajar-os-gnome",    "booted": true,    "staged": false,    "pinned": false   },   {    "ref": "ostree-unverified-registry:10.0.2.2:5000/ajar-os |
| Go back: ready after one restart | pass |  |
| After going back: KDE Plasma is running again | pass | ID=kde NAME=KDE Plasma SESSION=plasma SESSION_FILE=/usr/share/wayland-sessions/plasma.desktop DM=plasmalogin PROCESS=plasmashell my own file --- [Appearance] style=AjarTestKDELook --- [Appearance] style=AjarTestGNOMELook |
| After going back: files are there and KDE's own look settings are back, GNOME's kept for later | pass | ID=kde NAME=KDE Plasma SESSION=plasma SESSION_FILE=/usr/share/wayland-sessions/plasma.desktop DM=plasmalogin PROCESS=plasmashell my own file --- [Appearance] style=AjarTestKDELook --- [Appearance] style=AjarTestGNOMELook |
| Test ran to the end | pass |  |
