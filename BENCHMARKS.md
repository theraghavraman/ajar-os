# Benchmarks

Measured Dec 28 2026 on GitHub's test machines. Every number here comes from a
run whose results are on the branches named below; nothing is estimated.

## 1. Ajar against Ubuntu, in identical virtual PCs

Each system ran in the same virtual PC: 4 CPU cores, 8 GB memory, UEFI, one
80 GB virtual disk on the same storage, the same virtual graphics card, and a
user logged in automatically by the system's own login screen. Each system
got one warm-up start and then 3 timed starts (the median is shown). All
three ran one after another on one test machine.

- Ajar: the published images `ghcr.io/theraghavraman/ajar-os` (KDE Plasma)
  and `ajar-os-gnome`, installed with `bootc install`.
- Ubuntu: the official Ubuntu 26.04.1 cloud image, made into a desktop with
  Ubuntu's own `ubuntu-desktop-minimal` (GNOME and Firefox).

Run 52226532818 (commit 7c3a1ed), branch `bench-results-vm`. Run 52216481678
(commit 6e277e6) showed the same direction for every row.

| Measure | Ajar KDE | Ajar GNOME | Ubuntu 26.04 GNOME | Better |
|---|---|---|---|---|
| Power on to desktop running (s) | 27.7 | 21.9 | 17.7 | lower |
| Startup to graphical target, after the kernel (s) | 13.3 | 20.5 | 6.4 | lower |
| Memory in use 2 min after login (MiB) | 1587 | 1211 | 1128 | lower |
| Processes running | 228 | 256 | 239 | lower |
| Disk space used by the system (GiB) | 12.1 | 11.9 | 6.0 | lower |
| Firefox first start after boot (s) | 1.51 | 1.24 | 3.20 | lower |
| Firefox second start (s) | 1.02 | 0.95 | 1.07 | lower |
| 7-Zip benchmark, all cores (MIPS) | 13,864 | 14,516 | 18,328 | higher |
| Python n-body (s) | 1.45 | 1.47 | 1.09 | lower |
| Python fannkuch (s) | 0.57 | 0.55 | 0.48 | lower |
| Disk sequential write (MB/s) | 455 | 450 | 457 | higher |
| Disk sequential read (MB/s) | 456 | 459 | 471 | higher |
| Disk random read, 4 KiB (IOPS) | 19,320 | 19,324 | 19,633 | higher |
| Disk random write, 4 KiB (IOPS) | 14,182 | 17,076 | 5,337 | higher |

What the numbers say:
- Ubuntu reaches the desktop 4 to 10 seconds sooner. On Ajar, the services
  that took longest to start were the Flatpak and app-store updates,
  systemd's name resolver and memory watchdog, and Ajar's own settings
  keeper (about 5 s, waiting for the user lookup service before the login
  screen). The settings keeper is fixed (commit 35a5218) but the effect is
  not measured yet.
- Ajar uses about twice the disk space because it ships the apps for
  Windows programs, office files, PDFs, pictures, video and more; Ubuntu's
  minimal desktop ships far fewer apps.
- Ajar KDE uses about 460 MB more memory than Ubuntu GNOME; Ajar GNOME is
  within 8% of Ubuntu.
- Firefox starts faster on Ajar, especially the first time after a start.
- Disk speed is the same, except random writes, where Ajar is 2.7 to 3.2
  times faster. The two use different disk layouts and file systems, which
  is the likely reason; this wasn't checked further.
- CPU scores are lower on Ajar. See section 2: this comes from Fedora's
  builds of 7-Zip and Python, not from Ajar.

## 2. Same machine, same kernel: Fedora 45's programs against Ubuntu 26.04's

To separate the system from the programs, the same benchmarks ran in
containers on one machine, taking turns 3 times. Ajar's programs are
Fedora 45's.

Run 52235799315, branch `cpu-compare-results` (median of 3).

| Measure | Fedora 45 (what Ajar ships) | Ubuntu 26.04 |
|---|---|---|
| 7-Zip benchmark (MIPS) | 16,394 (7-Zip 26.06) | 20,258 (7-Zip 26.00) |
| Python n-body (s) | 1.362 (Python 3.15.3); 1.293 (Python 3.14.11) | 1.054 (Python 3.14.4) |
| Python fannkuch (s) | 0.534 (3.15.3); 0.540 (3.14.11) | 0.466 (3.14.4) |

Fedora's builds are about 20% slower here even with the same Python
version (3.14). Changing this would mean shipping our own builds of
these programs instead of Fedora's, so it is left as it is for now.

## 3. Rough reference: Windows and Mac

GitHub's own Windows and Mac machines ran the same 7-Zip and Python
benchmarks (Python 3.13 on all). **These are different computers**, so they
show roughly where each system's test machine stands, not which system is
faster. A Mac can't run in a virtual PC here, and Windows can't be
installed by our test, so no identical-machine comparison is possible.

Run 52226532818, branches `bench-results-windows`, `bench-results-linux`,
`bench-results-macos` (Intel), and the job log for the Apple Silicon Mac.

| Machine | CPU cores | 7-Zip (MIPS) | Python n-body (s) | Python fannkuch (s) |
|---|---|---|---|---|
| Windows Server 2025 (x64) | 4 | 22,227 | 1.114 | 0.433 |
| macOS 26.7 (Apple Silicon) | 3 | 21,979 | 0.781 | 0.359 |
| macOS 15.8 (Intel) | 4 | 5,153 | 4.749 | 1.878 |
| Ubuntu (GitHub's own machine, no VM) | 4 | 23,394 | 0.696 | 0.418 |
| Ajar KDE (VM, section 1, other machine) | 4 | 13,864 | 1.454 | 0.565 |

## 4. Start-up time and memory (Jan 2 2027, AJAR-13 and AJAR-14)

From `tests/vm/fixes_test.py` (run 53288661203, branch `test-results-fixes`):
a KVM virtual PC with 4 CPU cores and **4 GB** memory. (The adversarial
test's 2 min 19 s was measured on a slower host with 2.5 GB.)

| Measure | Live USB | Installed (first start) |
|---|---|---|
| Start-up after the kernel to graphical target (s) | 16.7 | 32.2 |
| of which ldconfig.service (s) | 6.9 | 8.0 |
| of which first-start manual-page index (s) | - | 12.9 |
| Memory available at the desktop (MiB of 3,892 / 3,808) | 1,979 | 1,781 |
| Install finished at 4 GB | yes | - |

- ldconfig runs on the installed system only at the first start after an
  install or update; the live USB now builds the cache when the ISO is made
  and skips the unit (it ran at every live start).
- The first-start manual-page index is Fedora's own one-off job.
- The installed system's 2 min 26 s in the initrd is the test waiting before
  it types the disk passphrase, not start-up work.
- **Minimum memory: 4 GB.** The live USB, the installer and the installed
  desktop were all tested at 4 GB. 8 GB is recommended for Windows programs,
  Android apps and switching desktops. At 2.5 GB the adversarial test's live
  session had 66 MB free.

## How to run them again

- `.github/workflows/bench.yml`: sections 1 and 3 (about 1.5 hours).
- `.github/workflows/cpu-compare.yml`: section 2 (about 5 minutes).
- The scripts are in `tests/bench/` and `tests/cpu/`.
