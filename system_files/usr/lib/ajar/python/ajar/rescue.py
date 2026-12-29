"""Rescue Ajar: repair startup and recover files, from the USB stick.

Start the USB stick and pick "Rescue Ajar" in its boot menu; this window
opens by itself. It finds the Ajar system on the computer's disks and offers:
  - Start the previous version (when an update broke something)
  - Repair startup (when the computer no longer starts Ajar at all)
  - Get my files (opens the personal files read-only, to copy to a USB drive)
  - Check the disk (reads only; reports problems)
  - A terminal, for experts
"""
import argparse
import json
import os
import subprocess
import sys

from . import ui

HELPER = "/usr/libexec/ajar/rescue-system"


def helper(*args, input_text=None, timeout=1800):
    cmd = ([] if os.geteuid() == 0 else ["pkexec"]) + [HELPER] + list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, input=input_text, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def find():
    rc, out, err = helper("--find")
    try:
        return json.loads(out)
    except ValueError:
        return {"systems": [], "locked": [], "error": (err or out)[-500:]}


def window():
    from PyQt6 import QtWidgets
    ui._qt()
    w = QtWidgets.QWidget()
    w.setWindowTitle("Rescue Ajar")
    w.resize(720, 520)
    lay = QtWidgets.QVBoxLayout(w)
    head = QtWidgets.QLabel("<b>Rescue Ajar</b><br>This finds Ajar on this computer's disks and helps "
                            "you start it again or get your files out. Nothing is changed until you "
                            "press a button and confirm.")
    head.setWordWrap(True)
    lay.addWidget(head)
    sysl = QtWidgets.QListWidget()
    lay.addWidget(sysl, 1)
    out = QtWidgets.QPlainTextEdit()
    out.setReadOnly(True)
    out.setMaximumHeight(140)
    state = {"found": {}}

    def refresh():
        sysl.clear()
        f = find()
        state["found"] = f
        for s in f.get("systems", []):
            d = s["deployments"][0]
            sysl.addItem(f"{d['name']} {d['version']} on {s['id']} ({s['size'] / 1e9:.0f} GB disk part), "
                         f"{len(s['deployments'])} version(s)")
        for dev in f.get("locked", []):
            sysl.addItem(f"Encrypted partition {dev}: press Unlock to open it")
        if not sysl.count():
            sysl.addItem("No Ajar system was found on this computer's disks.")
        sysl.setCurrentRow(0)

    def current():
        i = sysl.currentRow()
        systems = state["found"].get("systems", [])
        return systems[i] if 0 <= i < len(systems) else None

    def show(rc, o, e):
        out.setPlainText((o + "\n" + e).strip()[-4000:])

    def do_prev():
        s = current()
        if s and ui.ask("rescue-previous", "Start the previous version?",
                        "Ajar keeps the version from before the last update. This makes the computer start "
                        "that one by default. Your files are not touched.", yes="Use the previous version")[0]:
            show(*helper("--previous", s["id"]))

    def do_boot():
        s = current()
        if s and ui.ask("rescue-boot", "Repair startup?",
                        f"This puts Ajar's startup files back on the EFI partition of {s['disk']}. "
                        "Other systems' startup files on that partition are left alone. Your files are "
                        "not touched.", yes="Repair startup")[0]:
            show(*helper("--repair-boot", s["id"]))

    def do_files():
        s = current()
        if not s:
            return
        rc, o, e = helper("--files", s["id"])
        show(rc, o, e)
        try:
            homes = json.loads(o)["homes"]
        except (ValueError, KeyError):
            homes = []
        if homes:
            subprocess.Popen(["xdg-open", homes[0]], start_new_session=True)
            ui.message("rescue-files", "Your files", "Your personal folders are open read-only. Plug in a "
                       "USB drive and copy what you need to it.")

    def do_unlock():
        locked = state["found"].get("locked", [])
        if not locked:
            return
        pw, ok = QtWidgets.QInputDialog.getText(w, "Unlock", f"Passphrase for {locked[0]}:",
                                                QtWidgets.QLineEdit.EchoMode.Password)
        if ok:
            show(*helper("--unlock", locked[0], input_text=pw + "\n"))
            refresh()

    def do_check():
        s = current()
        if s:
            show(*helper("--check", s["id"]))

    row = QtWidgets.QHBoxLayout()
    for label, fn in (("Start the previous version", do_prev), ("Repair startup", do_boot),
                      ("Get my files", do_files), ("Check the disk", do_check), ("Unlock", do_unlock),
                      ("Look again", refresh)):
        b = QtWidgets.QPushButton(label)
        b.clicked.connect(fn)
        row.addWidget(b)
    lay.addLayout(row)
    lay.addWidget(out)
    row2 = QtWidgets.QHBoxLayout()
    term = QtWidgets.QPushButton("Terminal (experts)")
    term.clicked.connect(lambda: subprocess.Popen(["konsole"], start_new_session=True))
    restart = QtWidgets.QPushButton("Restart the computer")
    restart.clicked.connect(lambda: (helper("--unmount"), subprocess.Popen(["systemctl", "reboot"])))
    row2.addWidget(term)
    row2.addStretch(1)
    row2.addWidget(restart)
    lay.addLayout(row2)
    refresh()
    ui.log_event("window", "rescue")
    w.show()
    return QtWidgets.QApplication.instance().exec()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Rescue Ajar: repair startup and recover files.")
    ap.add_argument("--if-rescue-boot", action="store_true", help="open only when started with the Rescue boot entry")
    ap.add_argument("--find", action="store_true", help="list installed systems as JSON")
    a = ap.parse_args(argv)
    if a.find:
        print(json.dumps(find(), indent=1))
        return 0
    if a.if_rescue_boot:
        with open("/proc/cmdline") as f:
            if "ajar.rescue" not in f.read():
                return 0
        # The live USB's own welcome window ("Install Ajar") starts in the same
        # session and would cover the Rescue window, so close it as it appears.
        subprocess.Popen(["sh", "-c", "for i in $(seq 45); do pkill -x plasma-welcome; sleep 2; done"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return window()


if __name__ == "__main__":
    sys.exit(main())
