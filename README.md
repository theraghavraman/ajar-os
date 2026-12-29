# Phase 6 test: NVIDIA version (KDE)

- Commit: c393c2d (main)
- Run: https://github.com/theraghavraman/ajar-os/actions/runs/52461831860

| Check | Result | Detail |
|---|---|---|
| KDE Plasma (NVIDIA version): the installed system starts | pass |  |
| KDE Plasma (NVIDIA version): the test user is logged in | pass |  |
| KDE Plasma (NVIDIA version): NVIDIA's driver is built for this system's kernel and signed | pass | 3.fc45.x86_64 nvidia-driver-620.85.02-1.fc45.x86_64 version:        620.85.02 vermagic:       7.3.10-300.fc45.x86_64 SMP preempt mod_unload  signer:         ublue kernel nvidia-driver-620.85.02-1.fc45.x86_64 kmod-nvidia-620.85.02-3.fc45.x86_64 BOOT_IMAGE=(hd0,gpt3)/boot/ostree/default-8b1563dfdf5bcb |
| KDE Plasma (NVIDIA version): the NVIDIA kernel settings are used when the system starts | pass | -3592-42f3-88b3-ed22a983abb1 rw console=tty0 console=ttyS0,115200 systemd.wants=sshd.service rd.driver.blacklist=nouveau modprobe.blacklist=nouveau nvidia-drm.modeset=1 nvidia-drm.fbdev=1 ostree=/ostree/boot.1/default/8b1563dfdf5bcb5e292429e7a0ecddc9abf6ed1970c1dd28cacf937dc2c7ba49/0 kargs = ["rd.dr |
| KDE Plasma (NVIDIA version): NVIDIA's driver is in the start-up files | pass | 557 |
| KDE Plasma (NVIDIA version): without an NVIDIA card it still starts the desktop | pass | see 60-kde-nvidia-desktop.png |
| KDE Plasma (NVIDIA version): the Drivers app knows this is the NVIDIA version | pass | {"graphics": [{"slot": "0000:00:01.0", "class": "0x030000", "vendor": "1af4", "device": "1050", "driver": "virtio-pci", "maker": "virtual (virtio)", "name": "Red Hat, Inc. Virtio 1.0 GPU (rev 01)"}], "nvidia_card": false, "nvidia_image": true, "nvidia_driver_loaded": false, "wifi": [], "secure_boot" |
| Test ran to the end | pass |  |
