"""ajar-apps: one place to find, update and remove apps from Flathub,
the compatibility boxes, AppImages, unpacked archives and Windows apps."""
import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys

from . import boxes, common, ui, windows

SOURCE_LABELS = {"flatpak": "Flathub", "appimage": "AppImage", "tar": "Unpacked archive",
                 "windows": "Windows app"}


def source_label(item):
    if item["kind"] == "box":
        return boxes.info(item["box"])[2] + " box"
    return SOURCE_LABELS.get(item["kind"], item["kind"])


def _run(cmd, timeout=600):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout)
        return p.returncode, p.stdout
    except (OSError, subprocess.SubprocessError) as e:
        return 1, str(e)


def flatpak_installed():
    rc, out = _run(["flatpak", "list", "--app",
                    "--columns=application,name,version,installation,origin"])
    items = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 5:
            continue
        app, name, ver, inst, origin = parts[:5]
        items.append({"id": f"flatpak:{inst}:{app}", "name": name or app, "kind": "flatpak",
                      "app": app, "installation": inst, "version": ver, "origin": origin})
    return items


def installed():
    items = [dict(i) for i in common.load_registry()]
    items += flatpak_installed()
    for i in items:
        i["source"] = source_label(i)
    return sorted(items, key=lambda i: i["name"].lower())


def remove(item_id, assume_yes=False):
    item = next((i for i in installed() if i["id"] == item_id), None)
    if not item:
        ui.message("apps-missing", "Not found", "That app isn't installed.", level="error")
        return 1
    if item["kind"] == "windows":
        return windows.remove_app(item["slug"], assume_yes)
    if not assume_yes:
        ok, _ = ui.ask("apps-remove", f"Remove {item['name']}?",
                       f"{item['name']} ({item['source']}) will be removed. Your personal files "
                       "are not touched.", yes="Remove", no="Cancel", warning=True)
        if not ok:
            return 1
    rc = 0
    if item["kind"] == "flatpak":
        rc, out = ui.run_with_progress("apps-remove-run", "Removing", f"Removing {item['name']}.",
                                       ["flatpak", "uninstall", "-y", "--noninteractive",
                                        f"--{item['installation']}", item["app"]])
    elif item["kind"] == "box":
        fam = item["box"]
        if item.get("package"):
            rc, out = boxes.run_with_progress(fam, "apps-remove-run", "Removing",
                                              f"Removing {item['name']}.",
                                              boxes.REMOVE[fam].format(p=shlex.quote(item["package"])))
        boxes.unexport(fam, item.get("desktop_files", []), item.get("bins", []))
    elif item["kind"] in ("appimage", "tar"):
        path = item.get("path")
        if path and os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
        elif path and os.path.exists(path):
            os.unlink(path)
        for p in item.get("desktop_files", []) + [item.get("icon")]:
            if p and os.path.exists(p):
                os.unlink(p)
        common.refresh_menu()
    if rc == 0 and item["kind"] != "flatpak":
        common.remove_from_registry(item_id)
    ui.log_event("apps-removed", "apps-removed", id=item_id, rc=rc)
    return rc


def update_all():
    results = {}
    rc, out = ui.run_with_progress("apps-update-flatpak", "Updating", "Updating Flatpak apps.",
                                   ["flatpak", "update", "-y", "--noninteractive"])
    results["flatpak"] = rc
    for fam in boxes.boxes():
        if boxes.exists(fam):
            label = boxes.info(fam)[2]
            rc, out = boxes.run_with_progress(fam, f"apps-update-{fam}", "Updating",
                                              f"Updating apps in the {label} box.", boxes.UPGRADE[fam])
            results[fam] = rc
    manual = [i["name"] for i in common.load_registry() if i["kind"] in ("appimage", "tar")]
    ui.log_event("apps-updated", "apps-updated", results=results)
    text = "Your apps are up to date. Ajar itself updates in the background."
    if manual:
        text += (" These apps can't be updated automatically; download a new version from "
                 "their websites when you need one: " + ", ".join(manual) + ".")
    ui.message("apps-update-done", "Updates finished", text)
    return 0 if all(v == 0 for v in results.values()) else 1


def search(query):
    results = []
    rc, out = _run(["flatpak", "search", "--columns=application,name,description,version,remotes", query], 120)
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) >= 5 and "." in parts[0]:
            results.append({"source": "Flathub", "kind": "flatpak", "id": parts[0], "name": parts[1],
                            "summary": parts[2], "version": parts[3], "remote": parts[4].split(",")[0]})
    for fam in boxes.boxes():
        if not boxes.exists(fam):
            continue
        rc, out = boxes.run(fam, boxes.SEARCH[fam].format(q=shlex.quote(query)))
        for line in out.splitlines()[:25]:
            line = line.strip()
            if not line:
                continue
            if fam in ("debian", "ubuntu"):
                name, _, summary = line.partition(" - ")
            elif fam == "arch":
                head, _, summary = line.partition("\t")
                name = head.split()[0].split("/")[-1] if head else ""
            elif fam == "void":
                bits = line.split(None, 2)
                name = bits[1].rsplit("-", 1)[0] if len(bits) > 1 else ""
                summary = bits[2] if len(bits) > 2 else ""
            elif fam == "opensuse":
                cols = [c.strip() for c in line.split("|")]
                name, summary = (cols[1], cols[2]) if len(cols) > 2 else ("", "")
            elif fam == "alpine":
                name, _, summary = line.partition(" - ")
                name = name.rsplit("-", 2)[0]
            else:
                name, _, summary = line.partition(" : ")
                name = name.split(".")[0]
            if name:
                results.append({"source": boxes.info(fam)[2] + " box", "kind": "box", "box": fam,
                                "id": name.strip(), "name": name.strip(), "summary": summary.strip()})
    return results


def install_result(res):
    if res["kind"] == "flatpak":
        rc, out = ui.run_with_progress("apps-install-run", f"Installing {res['name']}",
                                       f"Installing {res['name']} from Flathub.",
                                       ["flatpak", "install", "--user", "-y", "--noninteractive",
                                        res.get("remote", "flathub"), res["id"]])
        return rc
    fam = res["box"]
    if not boxes.ensure(fam):
        return 1
    before = boxes.snapshot(fam)
    rc, out = boxes.run_with_progress(fam, "apps-install-run", f"Installing {res['name']}",
                                      f"Installing {res['name']}.",
                                      boxes.INSTALL_NAME[fam].format(p=shlex.quote(res["id"])))
    if rc == 0:
        desktops, bins = boxes.export_new(fam, before)
        common.add_to_registry({"id": common.unique_id(fam, res["name"]), "name": res["name"],
                                "kind": "box", "box": fam, "package": res["id"],
                                "desktop_files": desktops, "bins": bins})
    return rc


# --- Window ----------------------------------------------------------------------------

def run_gui(initial_search=None):
    from PyQt6 import QtCore, QtGui, QtWidgets as qw
    ui._qt()

    win = qw.QMainWindow()
    win.setWindowTitle("Ajar Apps")
    win.setWindowIcon(QtGui.QIcon.fromTheme("ajar-logo-icon"))
    win.resize(900, 600)
    tabs = qw.QTabWidget()
    win.setCentralWidget(tabs)

    # Installed tab
    inst = qw.QWidget()
    il = qw.QVBoxLayout(inst)
    table = qw.QTableWidget(0, 4)
    table.setHorizontalHeaderLabels(["App", "From", "Version", ""])
    table.horizontalHeader().setSectionResizeMode(0, qw.QHeaderView.ResizeMode.Stretch)
    table.verticalHeader().hide()
    table.setEditTriggers(qw.QAbstractItemView.EditTrigger.NoEditTriggers)
    il.addWidget(table)
    row = qw.QHBoxLayout()
    upd = qw.QPushButton(QtGui.QIcon.fromTheme("system-software-update"), "Update everything")
    discover = qw.QPushButton(QtGui.QIcon.fromTheme("plasmadiscover"), "Open Discover")
    row.addWidget(upd)
    row.addStretch()
    row.addWidget(discover)
    il.addLayout(row)
    tabs.addTab(inst, "Installed")

    def fill():
        items = installed()
        table.setRowCount(len(items))
        for r, it in enumerate(items):
            table.setItem(r, 0, qw.QTableWidgetItem(it["name"]))
            table.setItem(r, 1, qw.QTableWidgetItem(it["source"]))
            table.setItem(r, 2, qw.QTableWidgetItem(it.get("version") or ""))
            b = qw.QPushButton("Remove")
            b.clicked.connect(lambda _=False, i=it["id"]: (remove(i), fill()))
            table.setCellWidget(r, 3, b)

    upd.clicked.connect(lambda: (update_all(), fill()))
    discover.clicked.connect(lambda: subprocess.Popen(["plasma-discover"], start_new_session=True))

    # Find tab
    find = qw.QWidget()
    fl = qw.QVBoxLayout(find)
    srow = qw.QHBoxLayout()
    box = qw.QLineEdit()
    box.setPlaceholderText("Search Flathub and your Linux boxes")
    go = qw.QPushButton("Search")
    srow.addWidget(box)
    srow.addWidget(go)
    fl.addLayout(srow)
    hint = qw.QLabel("Results come from Flathub and from the Linux boxes you have set up "
                     "(Debian, Ubuntu, Fedora, Arch, openSUSE, Alpine, Void).")
    hint.setWordWrap(True)
    fl.addWidget(hint)
    res = qw.QTableWidget(0, 4)
    res.setHorizontalHeaderLabels(["App", "From", "Description", ""])
    res.horizontalHeader().setSectionResizeMode(2, qw.QHeaderView.ResizeMode.Stretch)
    res.verticalHeader().hide()
    res.setEditTriggers(qw.QAbstractItemView.EditTrigger.NoEditTriggers)
    fl.addWidget(res)
    tabs.addTab(find, "Find apps")

    def do_search():
        q = box.text().strip()
        if not q:
            return
        qw.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
        try:
            found = search(q)
        finally:
            qw.QApplication.restoreOverrideCursor()
        res.setRowCount(len(found))
        for r, it in enumerate(found):
            res.setItem(r, 0, qw.QTableWidgetItem(it["name"]))
            res.setItem(r, 1, qw.QTableWidgetItem(it["source"]))
            res.setItem(r, 2, qw.QTableWidgetItem(it.get("summary", "")))
            b = qw.QPushButton("Install")
            b.clicked.connect(lambda _=False, i=it: (install_result(i), fill()))
            res.setCellWidget(r, 3, b)

    go.clicked.connect(do_search)
    box.returnPressed.connect(do_search)
    fill()
    if initial_search:
        tabs.setCurrentWidget(find)
        box.setText(initial_search)
        QtCore.QTimer.singleShot(100, do_search)
    win.show()
    return qw.QApplication.instance().exec()


def main(argv=None):
    p = argparse.ArgumentParser(prog="ajar-apps", description="Ajar Apps")
    p.add_argument("--list", action="store_true")
    p.add_argument("--search")
    p.add_argument("--remove")
    p.add_argument("--update-all", action="store_true")
    p.add_argument("--yes", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    yes = a.yes and ui.test_mode()
    if a.list:
        items = installed()
        if a.json:
            print(json.dumps(items, indent=1))
        else:
            for i in items:
                print(f"{i['name']}\t{i['source']}\t{i.get('version') or ''}\t{i['id']}")
        return 0
    if a.remove:
        return remove(a.remove, yes)
    if a.update_all:
        return update_all()
    if a.search and (a.json or not ui._have_display()):
        print(json.dumps(search(a.search), indent=1))
        return 0
    if not ui._have_display():
        print("Ajar Apps needs a desktop session. Use --list, --search, --remove or --update-all.",
              file=sys.stderr)
        return 2
    return run_gui(a.search)
