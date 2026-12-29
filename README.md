# Phase 6 test: Android apps with Waydroid

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461831860

| Check | Result | Detail |
|---|---|---|
| KDE Plasma: the installed system starts | pass |  |
| KDE Plasma: the test user is logged in | pass |  |
| Android: Waydroid is installed and the kernel has Android's binder driver | pass | {"installed": true, "initialized": false, "raw": "Waydroid is not initialized, run \"waydroid init\"", "software_rendering_needed": true} |
| Android: Android is downloaded from Waydroid's server and set up | pass | 40 s;  enable waydroid-container.service + waydroid upgrade --offline Waydroid now draws in software. + systemctl restart waydroid-container.service [06:38:00] Downloading https://sourceforge.net/projects/waydroid/files/images/system/lineage/waydroid_x86_64/lineage-20.0-20260927-VANILLA-waydroid_x86 |
| Android: opening an .apk installs it (F-Droid) | pass | 35 s; display: wayland-1 :2 rc=0 bash: line 1: /proc/3585/environ: Permission denied bash: line 1: /proc/3592/environ: Permission denied bash: line 1: /proc/3804/environ: Permission deniedName": "com.android.calculator2",   "categories": ""  },  {   "Name": "Clock",   "packageName": "com.android.des |
| Android: the Android app is in the normal app menu | pass | roid.deskclock.desktop waydroid.com.android.documentsui.desktop waydroid.com.android.gallery3d.desktop waydroid.com.android.inputmethod.latin.desktop waydroid.com.android.settings.desktop waydroid.org.fdroid.fdroid.desktop waydroid.org.lineageos.aperture.desktop waydroid.org.lineageos.eleven.desktop |
| Android: the app starts in a window | pass | see 50-android-fdroid.png |
| Test ran to the end | pass |  |
