"""ajar-installer: install Ajar from the live USB.

Three steps a person can follow: pick a disk (each shown with its name,
size and what is on it, nothing picked in advance), pick how (erase it,
install beside the system already there, or partition it by hand, with
optional encryption), then confirm. Fedora's installer (Anaconda) does the
work, limited to the disk that was picked.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

from . import diskinstall as di
from . import ui

WORK = "/run/ajar-installer"
DEFAULTS_KS = "/usr/share/anaconda/interactive-defaults.ks"
RUN_ANACONDA = "/usr/lib/ajar/installer-bin/ajar-run-anaconda"


def sudo(args, **kw):
    """The live USB's user may run administrator commands without a password."""
    if os.geteuid() == 0:
        return subprocess.run(args, **kw)
    return subprocess.run(["sudo", "-n", *args], **kw)


def write_root_file(path, text):
    sudo(["install", "-d", "-m", "700", os.path.dirname(path)])
    sudo(["tee", path], input=text, text=True, stdout=subprocess.DEVNULL, check=True)
    sudo(["chmod", "600", path])


def unmount_disk(disk):
    for p in disk["partitions"]:
        for mp in p["mounted"]:
            sudo(["umount", mp], capture_output=True)


def run_anaconda(disk, mode, encrypt, passphrase, on_line=None, keyboard=None, lang=None):
    """Install with a kickstart naming only the chosen disk. Returns (ok, output).
    keyboard and lang default to the live session's (see di.kickstart)."""
    ks = di.kickstart(disk, mode, encrypt, passphrase, keyboard=keyboard, lang=lang)
    path = os.path.join(WORK, "ajar-install.ks")
    write_root_file(path, ks)
    unmount_disk(disk)
    out = []
    try:
        # ajar-run-anaconda runs Anaconda with a systemctl that won't restart
        # the computer (the person restarts with the button), deletes the
        # kickstart and unmounts the new system, all in one root process.
        cmd = [RUN_ANACONDA, path]
        if os.geteuid() != 0:
            cmd = ["sudo", "-n", *cmd]
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, errors="replace", bufsize=1)
        for line in proc.stdout:
            line = line.rstrip()
            out.append(line)
            if on_line:
                on_line(line)
        rc = proc.wait()
    finally:
        # ajar-run-anaconda has already deleted it; this covers a failed start.
        sudo(["rm", "-f", path], capture_output=True)
    text = "\n".join(out)
    # Anaconda can restart the computer itself at the very end; "Installation
    # complete" in its output is the success message either way.
    return rc == 0 or "Installation complete" in text, text


def run_manual(disk):
    """Fedora's own installer for partitioning by hand, offered only the chosen disk."""
    backup = os.path.join(WORK, "interactive-defaults.ks.orig")
    sudo(["install", "-d", "-m", "700", WORK])
    sudo(["cp", "-f", DEFAULTS_KS, backup])
    sudo(["sh", "-c", f"printf '\\nignoredisk --only-use=%s\\n' '{disk['by_id']}' >> {DEFAULTS_KS}"])
    try:
        return subprocess.run(["liveinst"]).returncode == 0
    finally:
        sudo(["cp", "-f", backup, DEFAULTS_KS])


# --- Scripted mode (automatic tests only) ------------------------------------

def scripted(dry_run=False):
    """Follows the answers file in Ajar's test mode, writing every step to the
    test log, so the VM test checks the same rules a person relies on."""
    ans = ui._test_answer("installer", {})
    disks = [d for d in di.disks() if not d["is_live_usb"]]
    ui.log_event("installer-disks", "installer-disks",
                 disks=[{"path": d["path"], "serial": d["serial"], "title": d["title"],
                         "description": di.describe(d), "free": d["free"]} for d in disks])
    chosen = [d for d in disks if d["serial"] == ans.get("disk_serial")]
    if not chosen:
        ui.log_event("installer-stopped", "installer-stopped", reason="no disk picked")
        return 1
    disk, mode = chosen[0], ans.get("mode", "")
    if mode == "beside":
        ok, why = di.can_install_beside(disk)
        ui.log_event("installer-beside-check", "installer-beside-check", possible=ok, text=why)
        if not ok:
            return 1
    summary = confirm_text(disk, mode, bool(ans.get("encrypt")))
    ui.log_event("installer-confirm", "installer-confirm", disk=disk["path"], mode=mode, text=summary,
                 answer=bool(ans.get("confirm")))
    if not ans.get("confirm"):
        return 1
    if dry_run:
        print(di.kickstart(disk, mode, bool(ans.get("encrypt")), ans.get("passphrase", ""),
                           keyboard=ans.get("keyboard"), lang=ans.get("lang")))
        return 0
    ok, text = run_anaconda(disk, mode, bool(ans.get("encrypt")), ans.get("passphrase", ""),
                            keyboard=ans.get("keyboard"), lang=ans.get("lang"))
    ui.log_event("installer-done", "installer-done", ok=ok, tail=text[-1500:])
    return 0 if ok else 1


def confirm_text(disk, mode, encrypt):
    if mode == "erase":
        parts = [p for p in disk["partitions"]]
        lines = [f"Everything on {disk['title']} ({disk['path']}) will be erased."]
        if parts:
            lines.append("These will be deleted:")
            lines += ["• " + ", ".join(x for x in [p["label"], di.human(p["size"]), p["kind"],
                                                    ("has " + p["system"]) if p["system"] else ""] if x)
                      for p in parts]
    else:
        lines = [f"Ajar will be installed in the {di.human(disk['free'])} that is not used on "
                 f"{disk['title']} ({disk['path']}). Nothing that is already there will be changed."]
    lines.append("The disk will be encrypted: you'll type your passphrase each time the computer starts."
                 if encrypt else "The disk will not be encrypted.")
    if encrypt:
        kb = di.live_locale()
        name = kb.get("layout") or kb.get("vckeymap") or "us"
        if kb.get("layout") and kb.get("variant"):
            name += f" ({kb['variant']})"
        lines.append(f"At start-up the passphrase is typed with the “{name}” keyboard layout, the one in use "
                     "now. To use another, change it in Welcome Center before installing.")
    lines.append("No other disk will be touched.")
    return "\n".join(lines)


# --- The window ----------------------------------------------------------------

def gui(preview=None):
    """preview: {"page": "how"|"confirm", "serial": ..., "mode": ...} opens the
    window already at that step, for the install guide's pictures. A preview
    never installs: the last step only says so."""
    from PyQt6 import QtCore, QtGui, QtWidgets

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv[:1])
    app.setDesktopFileName("ajar-installer")
    app.setWindowIcon(QtGui.QIcon.fromTheme("ajar-logo-icon"))

    class Wizard(QtWidgets.QWizard):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("Install Ajar")
            self.setWizardStyle(QtWidgets.QWizard.WizardStyle.ModernStyle)
            self.resize(760, 560)
            self.disks = []
            self.addPage(DiskPage(self))
            self.addPage(HowPage(self))
            self.addPage(ConfirmPage(self))
            self.addPage(ProgressPage(self))
            self.setButtonText(QtWidgets.QWizard.WizardButton.CancelButton, "Quit")

        def disk(self):
            return self.page(0).chosen()

    class DiskPage(QtWidgets.QWizardPage):
        def __init__(self, wiz):
            super().__init__()
            self.wiz = wiz
            self.setTitle("Where should Ajar go?")
            self.setSubTitle("Pick the disk to install Ajar on. Nothing is changed until you confirm at the end.")
            lay = QtWidgets.QVBoxLayout(self)
            self.list = QtWidgets.QListWidget()
            self.list.setWordWrap(True)
            self.list.setSpacing(4)
            self.list.itemSelectionChanged.connect(self.completeChanged)
            lay.addWidget(self.list)
            row = QtWidgets.QHBoxLayout()
            again = QtWidgets.QPushButton("Look for disks again")
            again.clicked.connect(self.refresh)
            row.addStretch(1)
            row.addWidget(again)
            lay.addLayout(row)
            self.refresh()

        def refresh(self):
            self.list.clear()
            self.wiz.disks = [d for d in di.disks() if not d["is_live_usb"]]
            for d in self.wiz.disks:
                item = QtWidgets.QListWidgetItem(di.describe(d))
                item.setData(QtCore.Qt.ItemDataRole.UserRole, d["path"])
                item.setIcon(QtGui.QIcon.fromTheme("drive-removable-media-usb" if d["removable"] else "drive-harddisk"))
                if d["size"] < di.MIN_BYTES:
                    item.setFlags(item.flags() & ~QtCore.Qt.ItemFlag.ItemIsEnabled)
                    item.setText(item.text() + f"\nToo small: Ajar needs at least {di.human(di.MIN_BYTES)}.")
                self.list.addItem(item)
            self.list.clearSelection()
            self.list.setCurrentRow(-1)

        def chosen(self):
            items = self.list.selectedItems()
            if not items:
                return None
            path = items[0].data(QtCore.Qt.ItemDataRole.UserRole)
            return next((d for d in self.wiz.disks if d["path"] == path), None)

        def isComplete(self):
            return self.chosen() is not None

    class HowPage(QtWidgets.QWizardPage):
        def __init__(self, wiz):
            super().__init__()
            self.wiz = wiz
            self.setTitle("How should Ajar be installed?")
            lay = QtWidgets.QVBoxLayout(self)
            self.group = QtWidgets.QButtonGroup(self)
            self.erase = QtWidgets.QRadioButton("Erase this disk and install Ajar")
            self.beside = QtWidgets.QRadioButton("Install beside what is already there")
            self.manual = QtWidgets.QRadioButton("Partition it myself (advanced)")
            self.beside_text = QtWidgets.QLabel()
            self.beside_text.setWordWrap(True)
            self.pm = QtWidgets.QPushButton("Open KDE Partition Manager")
            self.pm.clicked.connect(lambda: subprocess.Popen(["partitionmanager"]))
            again = QtWidgets.QPushButton("Check again")
            again.clicked.connect(self.check_again)
            for i, b in enumerate((self.erase, self.beside, self.manual)):
                self.group.addButton(b, i)
            self.group.buttonToggled.connect(lambda *a: self.completeChanged.emit())
            lay.addWidget(self.erase)
            lay.addWidget(self._note("Deletes everything on the disk. Best for a new or spare disk."))
            lay.addWidget(self.beside)
            lay.addWidget(self.beside_text)
            row = QtWidgets.QHBoxLayout()
            row.addWidget(self.pm)
            row.addWidget(again)
            row.addStretch(1)
            lay.addLayout(row)
            lay.addWidget(self.manual)
            lay.addWidget(self._note("Opens Fedora's installer, where you create the partitions yourself. "
                                     "Only the disk you picked is offered."))
            lay.addSpacing(12)
            self.encrypt = QtWidgets.QCheckBox("Encrypt the disk (you type a passphrase each time the computer starts)")
            self.pass1 = QtWidgets.QLineEdit()
            self.pass2 = QtWidgets.QLineEdit()
            for w, ph in ((self.pass1, "Passphrase"), (self.pass2, "Passphrase again")):
                w.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
                w.setPlaceholderText(ph)
                w.textChanged.connect(self.completeChanged)
            self.encrypt.toggled.connect(self._toggle)
            # AJAR-07: the passphrase is typed at start-up with the keyboard
            # layout written into the install, which is the live session's.
            # Changing it here changes the live session too, so the passphrase
            # typed below is typed with the same layout as at start-up.
            from . import welcome
            self._welcome = welcome
            self.kb_label = QtWidgets.QLabel("Keyboard layout for the passphrase (also used when the computer starts):")
            self.kb = QtWidgets.QComboBox()
            live = di.live_locale()
            layouts = welcome.keyboards()
            current = live.get("layout") or "us"
            if current not in layouts:
                layouts.insert(0, current)
            self.kb.addItems(layouts)
            self.kb.setCurrentText(current)
            self.kb.activated.connect(self._layout_changed)
            self.kb_note = self._note("Type your passphrase with this layout. Try it in the boxes below first.")
            lay.addWidget(self.encrypt)
            lay.addWidget(self.kb_label)
            lay.addWidget(self.kb)
            lay.addWidget(self.kb_note)
            lay.addWidget(self.pass1)
            lay.addWidget(self.pass2)
            lay.addStretch(1)
            self._toggle(False)

        def _layout_changed(self, _index):
            errors = self._welcome.set_keyboard(self.kb.currentText())
            self.kb_note.setText("; ".join(errors) if errors else
                                 "Type your passphrase with this layout. Try it in the boxes below first.")
            # the passphrase typed so far may have been typed with another layout
            self.pass1.clear()
            self.pass2.clear()

        def _note(self, text):
            label = QtWidgets.QLabel(text)
            label.setWordWrap(True)
            label.setContentsMargins(26, 0, 0, 6)
            label.setStyleSheet("color: palette(placeholder-text);")
            return label

        def _toggle(self, on):
            for w in (self.pass1, self.pass2, self.kb_label, self.kb, self.kb_note):
                w.setVisible(on)
            self.completeChanged.emit()

        def initializePage(self):
            self.group.setExclusive(False)
            for b in self.group.buttons():
                b.setChecked(False)
            self.group.setExclusive(True)
            self.check_again(refresh=False)

        def check_again(self, refresh=True):
            disk = self.wiz.disk()
            if refresh and disk:
                fresh = [d for d in di.disks() if d["path"] == disk["path"]]
                if fresh:
                    idx = self.wiz.disks.index(disk)
                    self.wiz.disks[idx] = fresh[0]
                    disk = fresh[0]
            ok, why = di.can_install_beside(disk) if disk else (False, "")
            self.beside.setEnabled(ok)
            self.beside_text.setText(why)
            self.beside_text.setContentsMargins(26, 0, 0, 6)
            self.pm.setVisible(not ok and bool(disk and disk["partitions"]))
            self.completeChanged.emit()

        def mode(self):
            return {0: "erase", 1: "beside", 2: "manual"}.get(self.group.checkedId(), "")

        def isComplete(self):
            if not self.mode():
                return False
            if self.encrypt.isChecked() and self.mode() != "manual":
                return len(self.pass1.text()) >= 8 and self.pass1.text() == self.pass2.text()
            return True

    class ConfirmPage(QtWidgets.QWizardPage):
        def __init__(self, wiz):
            super().__init__()
            self.wiz = wiz
            self.setTitle("Please check before Ajar starts")
            lay = QtWidgets.QVBoxLayout(self)
            self.text = QtWidgets.QLabel()
            self.text.setWordWrap(True)
            self.text.setTextFormat(QtCore.Qt.TextFormat.PlainText)
            lay.addWidget(self.text)
            self.sure = QtWidgets.QCheckBox()
            self.sure.toggled.connect(self.completeChanged)
            lay.addWidget(self.sure)
            lay.addStretch(1)
            self.setCommitPage(True)

        def initializePage(self):
            disk, how = self.wiz.disk(), self.wiz.page(1)
            mode = how.mode()
            self.sure.setChecked(False)
            if mode == "manual":
                self.text.setText(f"Fedora's installer will open with only {disk['title']} ({disk['path']}) "
                                  "offered. Nothing is changed until you finish there.")
                self.sure.setText("Open Fedora's installer")
                self.setButtonText(QtWidgets.QWizard.WizardButton.CommitButton, "Open installer")
            else:
                self.text.setText(confirm_text(disk, mode, how.encrypt.isChecked()))
                self.sure.setText("Yes, erase this disk" if mode == "erase" else "Yes, install beside it")
                self.setButtonText(QtWidgets.QWizard.WizardButton.CommitButton,
                                   "Erase and install" if mode == "erase" else "Install")

        def isComplete(self):
            return self.sure.isChecked()

    class ProgressPage(QtWidgets.QWizardPage):
        line = QtCore.pyqtSignal(str)
        finished = QtCore.pyqtSignal(bool, str)

        def __init__(self, wiz):
            super().__init__()
            self.wiz = wiz
            self.done = False
            self.setTitle("Installing Ajar")
            lay = QtWidgets.QVBoxLayout(self)
            self.status = QtWidgets.QLabel("Starting…")
            self.status.setWordWrap(True)
            self.bar = QtWidgets.QProgressBar()
            self.bar.setRange(0, 0)
            self.log = QtWidgets.QPlainTextEdit()
            self.log.setReadOnly(True)
            lay.addWidget(self.status)
            lay.addWidget(self.bar)
            lay.addWidget(self.log, 1)
            self.restart = QtWidgets.QPushButton("Restart now")
            self.restart.clicked.connect(lambda: subprocess.run(["systemctl", "reboot"]))
            self.restart.hide()
            lay.addWidget(self.restart)
            self.line.connect(self._line)
            self.finished.connect(self._finished)

        def initializePage(self):
            disk, how = self.wiz.disk(), self.wiz.page(1)
            self.wiz.button(QtWidgets.QWizard.WizardButton.BackButton).setEnabled(False)
            if preview:
                self._finished(False, "")
                self.status.setText("This was a preview for pictures. Nothing was installed.")
                return
            if how.mode() == "manual":
                self.status.setText("Fedora's installer is open in its own window.")
                import threading
                threading.Thread(target=lambda: self.finished.emit(run_manual(disk), ""), daemon=True).start()
                return
            args = (disk, how.mode(), how.encrypt.isChecked(), how.pass1.text())
            import threading

            def work():
                ok, text = run_anaconda(*args, on_line=self.line.emit)
                self.finished.emit(ok, text)
            threading.Thread(target=work, daemon=True).start()

        def _line(self, text):
            self.log.appendPlainText(text)
            m = di.ANACONDA_PROGRESS.search(text)
            if m:
                self.status.setText(m.group(0))

        def _finished(self, ok, text):
            self.done = True
            self.bar.setRange(0, 1)
            self.bar.setValue(1)
            if ok:
                self.status.setText("Ajar is installed. Remove the USB stick and restart. When the computer "
                                    "starts, it will ask for your language and create your account.")
                self.restart.show()
            else:
                self.status.setText("The installation did not finish. Nothing on other disks was touched. "
                                    "The details below say what went wrong.")
            self.completeChanged.emit()

        def isComplete(self):
            return self.done

    w = Wizard()
    w.show()
    if preview:
        page = w.page(0)
        for i in range(page.list.count()):
            d = next((x for x in w.disks if x["path"] == page.list.item(i).data(QtCore.Qt.ItemDataRole.UserRole)), {})
            if d.get("serial") == preview.get("serial"):
                page.list.setCurrentRow(i)
        if preview.get("page") in ("how", "confirm") and page.isComplete():
            w.next()
            how = w.page(1)
            {"erase": how.erase, "beside": how.beside, "manual": how.manual}.get(
                preview.get("mode", "erase"), how.erase).setChecked(True)
            if preview.get("page") == "confirm" and how.isComplete():
                w.next()
                w.page(2).sure.setChecked(True)
    return app.exec()


def main(argv=None):
    p = argparse.ArgumentParser(prog="ajar-installer")
    p.add_argument("--list", action="store_true", help="show the disks and what is on them")
    p.add_argument("--json", action="store_true")
    p.add_argument("--dry-run", action="store_true", help="test mode: print the kickstart instead of installing")
    p.add_argument("--preview", metavar="PAGE:SERIAL:MODE", help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    if a.preview:
        page, serial, mode = (a.preview.split(":") + ["", "", ""])[:3]
        return gui({"page": page, "serial": serial, "mode": mode or "erase"})
    if a.list:
        disks = di.disks()
        if a.json:
            print(json.dumps(disks, indent=2))
        else:
            for d in disks:
                print(("(the live USB) " if d["is_live_usb"] else "") + di.describe(d) + "\n")
        return 0
    if ui.test_mode():
        return scripted(a.dry_run)
    return gui()


if __name__ == "__main__":
    sys.exit(main())
