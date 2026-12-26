# STATUS

Last updated: 2026-12-26. Only things a test has shown are listed as working.

## Phase 1: a basic KDE Plasma ISO that boots, installs, updates and rolls back

| Item | State | Evidence |
|---|---|---|
| Image builds from `ghcr.io/ublue-os/kinoite-main:45` (Fedora 45) | works | Build Ajar image run 51907384340 (Dec 26 2026): build, rechunk and tagging passed |
| Ajar name and logo in os-release, no Fedora logos | untested | build log prints os-release and the logos check |
| Image signed with cosign and signature verified | left out for now | Raghav chose on Dec 26 2026 to go ahead without a signing key. Images are published unsigned and updates are not signature-checked. To turn signing on: add SIGNING_SECRET, commit `cosign.pub` and `system_files/etc/pki/containers/ajar-os.pub`. Systems installed before that need `sudo bootc switch --enforce-container-sigpolicy ghcr.io/theraghavraman/ajar-os:latest` once. |
| Live ISO builds (Titanoboa) | untested | ISO workflow |
| ISO size | unknown | measured by the ISO workflow; GitHub release files must be under 2 GiB |
| ISO boots through its menu with Secure Boot on, reaches a desktop | untested | VM test check 1 |
| Live KDE Plasma session starts | untested | VM test check 2 |
| Installer installs onto the chosen disk | untested | VM test (kickstart using the same install steps as the graphical installer) |
| A disk that was not chosen is unchanged | untested | VM test, sha256 of the whole disk before and after |
| Installed system boots with Secure Boot, shows login screen | untested | VM test |
| Installed system takes updates from `ghcr.io/theraghavraman/ajar-os` | untested | VM test |
| Background update service stages a new version | untested | VM test, local registry |
| Update applied after restart; previous version kept in boot menu | untested | VM test |
| Rollback with one command and a restart | untested | VM test |

### Known gaps in phase 1
- The graphical installer's clicks are not automated. The test drives the
  same installer (Anaconda) and the same install steps with a kickstart file.
  With only one disk in the computer, Anaconda pre-selects that disk on its
  disk screen; it still asks for confirmation before erasing. Phase 3 adds the
  full disk-choice screen that shows each disk's name, size and contents.
- The live USB has no extra apps yet (no Flatpaks embedded).
- The ISO file itself is not signed yet (it has a SHA-256 checksum). Signing
  ISOs is planned with phase 7's release work.
- Hosting: if the ISO is over 2 GiB, a free host is needed (decision for
  Raghav; nothing published without his yes).

## What comes next
1. Signing: left out for now (Raghav's choice). GitHub doesn't let Claude's sessions write Actions secrets, so the key has to come from Raghav.
2. Run both workflows, fix whatever fails, fill in the table above.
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
