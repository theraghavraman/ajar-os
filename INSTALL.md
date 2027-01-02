# How to install Ajar

Ajar is a Linux system for 64-bit PCs (Intel or AMD). You put it on a USB
stick, try it, then install it. This guide takes about 30 to 60 minutes.

Every picture here comes from Ajar's automatic tests in a virtual machine, so
your screen will look much the same but your disks will have other names.

**Before you start**

- A USB stick of 8 GB or more. Everything on it will be erased.
- At least 40 GB free on the computer's disk (or a whole spare disk).
- At least 4 GB of memory (RAM); 8 GB is better for Windows programs and
  Android apps. Ajar's tests try the USB stick, the installer and the
  installed desktop at 4 GB.
- Back up anything important. The installer asks before it erases a disk,
  but a backup is still the safe choice.
- An internet connection helps (updates, apps), but isn't needed to install.

## 1. Download Ajar

1. Open the [Releases page](https://github.com/theraghavraman/ajar-os/releases)
   and pick the newest release.
2. Download every file named `ajar-live-amd64.iso.part1`, `.part2` and so
   on into one folder. GitHub only allows files under 2 GiB, so the USB
   image is split into parts.
3. Join the parts into one file.
   - **Windows:** open that folder, type `cmd` in the address bar and press
     Enter. Then type the `copy /b ...` line from the release notes, for
     example:

         copy /b ajar-live-amd64.iso.part1 + ajar-live-amd64.iso.part2 + ajar-live-amd64.iso.part3 + ajar-live-amd64.iso.part4 ajar-live-amd64.iso

   - **macOS or Linux:** open Terminal in that folder and type:

         cat ajar-live-amd64.iso.part* > ajar-live-amd64.iso

4. Check that the file arrived whole. Its SHA-256 must match the number in
   the release notes.
   - Windows: `certutil -hashfile ajar-live-amd64.iso SHA256`
   - macOS: `shasum -a 256 ajar-live-amd64.iso`
   - Linux: `sha256sum ajar-live-amd64.iso`

   If the numbers differ, download the parts again.

## 2. Write it to the USB stick

Use either tool. Both are free and work on Windows, macOS and Linux.

**Fedora Media Writer** ([download](https://github.com/FedoraQt/MediaWriter/releases)):
open it, choose the option to use an .iso file you already have, pick
`ajar-live-amd64.iso`, pick your USB stick and write it.

**balenaEtcher** ([download](https://etcher.balena.io/)): open it, press
**Flash from file** and pick `ajar-live-amd64.iso`, press **Select target**
and pick your USB stick, then press **Flash!**.

## 3. Start the computer from the USB stick

1. Plug the USB stick in and switch the computer on (or restart it).
2. Straight away, press the computer's boot menu key a few times. It is
   often **F12** (Dell, Lenovo, Acer), **F9** or **Esc** (HP), **F8** or
   **Esc** (ASUS) or **F11** (MSI). The computer's start screen usually
   shows the key for a moment.
3. Pick the USB stick (it may be called "UEFI: " and the stick's name).

Secure Boot can stay on. Ajar starts with Secure Boot on.

You then see Ajar's start menu:

![The USB stick's start menu](docs/install/00-usb-start-menu.png)

- **Try or install Ajar**: the normal choice. It starts by itself after 10 seconds.
- **Try or install Ajar (basic graphics)**: use this if the screen stays
  black or garbled with the first choice.
- **Rescue Ajar**: to repair an installed Ajar that doesn't start (see
  step 7).

After a minute or two the Ajar desktop appears with a welcome window.
Nothing is installed yet: you can close the window and try Ajar first.

![The desktop on the USB stick](docs/install/01-live-usb-desktop.png)

## 4. Install

1. Press **Install Ajar** in the welcome window, or double-click **Install
   Ajar** on the desktop.
2. **Pick the disk.** Each disk is listed with its size and what is on it.
   The USB stick itself is never offered, and disks under 40 GB are greyed
   out. Click the disk you want and press **Next**.

   ![Pick the disk](docs/install/10-installer-pick-disk.png)
   ![A disk is picked](docs/install/11-installer-disk-picked.png)

3. **Choose how to install.**
   - **Erase this disk and install Ajar**: for a new or spare disk.
     Everything on it is deleted.
   - **Install beside what is already there**: keeps Windows (or another
     system) and puts Ajar in the disk's unused space. This needs 40 GB of
     unused space. If there isn't enough, the window says so and offers
     **Open KDE Partition Manager**, where you can shrink a partition, then
     **Check again**.
   - **Partition it myself (advanced)**: opens Fedora's own installer with
     only the disk you picked.
   - Tick **Encrypt the disk** to protect your files with a passphrase. You
     type it each time the computer starts, and it can't be recovered if you
     forget it.

   ![Erase and install](docs/install/12-installer-how.png)
   ![Install beside Windows](docs/install/12b-installer-how-beside.png)

4. **Check and confirm.** The window says which disk is changed and that no
   other disk is touched. Tick the box and press **Erase and install** (or
   **Install**). Until this point nothing on your disks has changed.

   ![Confirm erasing](docs/install/12c-installer-confirm.png)
   ![Confirm installing beside](docs/install/12d-installer-confirm-beside.png)

5. Wait. The install takes about 10 to 30 minutes. When it says "Ajar is
   installed", press **Restart now** and take out the USB stick.

## 5. First start

1. If you chose encryption, type your passphrase.
2. KDE's setup opens. Press **Begin Setup**, then choose your language,
   keyboard and time zone, connect to Wi-Fi and create your account.

   ![First start](docs/install/20-first-start.png)
   ![Language](docs/install/21-first-start-language.png)

3. After you log in, **Welcome to Ajar** opens. It lets you pick a theme,
   copy files and bookmarks from a Windows or Mac drive (without changing
   that drive), turn on accessibility options and choose apps.

Ajar updates itself in the background. A new version is used the next time
you restart. If an update causes trouble, choose the previous version in
the menu that appears when the computer starts.

## 6. NVIDIA graphics cards

Ajar works on NVIDIA cards with the open drivers. For NVIDIA's own driver
(faster, needed for games and CUDA):

1. Open **Drivers** from the app menu and choose the NVIDIA version.
2. Restart when it asks.
3. If Secure Boot is on, a blue screen called **MOK management** appears
   once. Choose **Enroll MOK**, then **Continue**, then **Yes**, type the
   password `ajar1234` and choose **Reboot**. (This lets the computer trust
   the NVIDIA driver. The password is only used this once.)

## 7. If Ajar doesn't start: Rescue

1. Start the computer from the Ajar USB stick (step 3) and choose **Rescue
   Ajar** in the start menu.
2. The Rescue window opens by itself and finds Ajar on the disk. If the
   disk is encrypted, press **Unlock** and type your passphrase.

   ![Rescue Ajar](docs/install/07-rescue-window.png)

3. Choose what you need:
   - **Start the previous version**: makes the version before the last
     update the default.
   - **Repair startup**: puts the start-up files back.
   - **Get my files**: opens your files read-only so you can copy them to
     another drive.
   - **Check the disk**: checks for errors without changing anything.
4. Press **Restart the computer** and take out the USB stick.

## Help

- [Known problems](KNOWN-PROBLEMS.md): what doesn't work yet, with workarounds.
- [STATUS.md](STATUS.md): what is tested and how.
- Problems and questions: [open an issue](https://github.com/theraghavraman/ajar-os/issues).

Ajar is based on Fedora but is not made or endorsed by the Fedora Project.
