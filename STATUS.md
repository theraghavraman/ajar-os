# STATUS

Last updated: 2026-12-26. Only things a test has shown are listed as working.
Latest VM test results and screenshots: the `test-results` branch.

## Phase 1: a basic KDE Plasma ISO that boots, installs, updates and rolls back

| Item | State | Evidence |
|---|---|---|
| Image builds from `ghcr.io/ublue-os/kinoite-main:45` (Fedora 45) | works | daily "Build Ajar image" runs since Dec 26 2026 |
| Ajar name and logo in os-release, no Fedora logos | works | build log: `fedora-logos` not installed, `generic-logos` installed; VM test reads `NAME="Ajar"` |
| Daily image published to `ghcr.io/theraghavraman/ajar-os` | works | public tags `latest`, `latest-YYYYMMDD` |
| Image signed with cosign | left out for now | Raghav's choice on Dec 26 2026; see "Signing" below |
| Live ISO builds (Titanoboa) | works | ISO workflow |
| ISO size | 4.55 GiB | measured: 4,881,534,976 bytes; too big for one GitHub release file (2 GiB) |
| ISO boots through its menu with Secure Boot on, reaches a desktop | works | VM test run 51945154851 |
| Live KDE Plasma session starts, named Ajar | works | VM test, screenshot 02 |
| Installer (Anaconda) installs onto the chosen disk | works (automated) | VM test: Anaconda with a kickstart and Ajar's own install steps reported "Installation complete" |
| A disk that was not chosen is unchanged | works | VM test: sha256 of the whole second disk identical after install, updates and rollback |
| Installed system boots with Secure Boot | works | VM test: `SecureBoot enabled`, boot in 19 s |
| Installed system takes updates from `ghcr.io/theraghavraman/ajar-os` | works | VM test: origin `ostree-unverified-registry:ghcr.io/theraghavraman/ajar-os:latest` |
| Background update service stages a new version | works | VM test: staged by `rpm-ostreed-automatic` from a test registry |
| Update applied after restart; previous version kept in boot menu | works | VM test: marker file present, two boot entries |
| Rollback with one command and a restart | works | VM test: `bootc rollback` then restart, marker gone |
| Graphical first start on the installed system | works, partly tested | VM test run 51945154851: display manager active; screenshot 03 shows KDE's first-start setup ("Begin Setup", where you create your account). Completing that setup is not tested yet (phase 3). |

### Known gaps in phase 1
- The graphical installer's clicks are not automated. Live-mode installs
  ignore kickstart files, so the test runs Anaconda in its normal mode with a
  kickstart and the same install steps (`/usr/share/anaconda/ajar-payload.ks`)
  that the graphical installer uses.
  With only one disk in the computer, Anaconda pre-selects that disk on its
  disk screen; it still asks for confirmation before erasing. Phase 3 adds the
  full disk-choice screen that shows each disk's name, size and contents.
- The live USB has no extra apps yet (no Flatpaks embedded).
- Signing: the post-install step that turns on signature checks failed in the
  VM test ("Switching: No such file or directory") and is switched off while
  images are unsigned. It must be fixed and tested before signing is turned on.
- The ISO file itself is not signed yet (it has a SHA-256 checksum). Signing
  ISOs is planned with phase 7's release work.
- Hosting: if the ISO is over 2 GiB, a free host is needed (decision for
  Raghav; nothing published without his yes).

Phase 1 is finished: every required check in the VM test passed in run
51945154851 (ISO built in the same run, 4.55 GiB).

## What comes next
1. Hosting: Raghav chose a GitHub release in 3 parts. Phase 1 preview published as pre-release `phase1-20261226` (Dec 26 2026), parts of 1,627,176,960 bytes each, made by the "Publish an ISO as a release" workflow from tested run 51945154851.
2. Signing: left out for now (Raghav's choice). GitHub doesn't let Claude's sessions write Actions secrets, so the key has to come from Raghav.
3. Phase 2: Windows apps, the Universal Installer and file types.

## Decisions made
- Working name: Ajar (others: Hingeway, Keyfold, Unlatch, Openmere; see NAMES.md).
- Base: Universal Blue `kinoite-main:45`, the newest Fedora release they build (checked 2026-12-26: `latest` and `45` are both 45.20261222.0).
- ISO: Titanoboa live ISO with Anaconda, the method Universal Blue's Bazzite uses.
- Updates: `rpm-ostreed-automatic.timer` with `AutomaticUpdatePolicy=stage`.
- Publishing only happens from a public repository's main branch.

## Limits checked (2026-12-26)
- GitHub-hosted runner, public repo: 4 CPUs, 16 GB RAM, 14 GB SSD; private: 2 CPUs, 8 GB.
- Job time limit 6 hours; release files must be under 2 GiB; up to 1,000 assets per release.
- Free-plan artifact storage for private repositories: 500 MB.
