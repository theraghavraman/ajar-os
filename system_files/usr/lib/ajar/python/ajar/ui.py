"""Small dialog layer used by all Ajar helpers.

Uses Qt (PyQt6) when a desktop session is available, plain terminal
prompts when run from a terminal, and a scripted mode for the automatic
tests.  The scripted mode only works when the file /etc/ajar/test-mode
exists (only an administrator can create it) and AJAR_TEST_ANSWERS points
to a JSON file of answers.  Every dialog shown in that mode is written to
AJAR_TEST_LOG so the tests can check that warnings really appear.
"""
import json
import os
import subprocess
import sys
import time

TEST_FLAG = "/etc/ajar/test-mode"
APP_ICON = "ajar-logo-icon"

_app = None
_answers = None


def _test_file(env, name):
    """Test answers and the dialog log come from the environment, or from
    fixed files in the user's data folder (apps started by the desktop do
    not always inherit the test's environment)."""
    if os.environ.get(env):
        return os.environ[env]
    p = os.path.join(os.path.expanduser("~/.local/share/ajar/test"), name)
    return p if (name == "log.jsonl" or os.path.exists(p)) and \
        os.path.exists(os.path.expanduser("~/.local/share/ajar/test/answers.json")) else None


def test_mode():
    return os.path.exists(TEST_FLAG) and bool(_test_file("AJAR_TEST_ANSWERS", "answers.json"))


def _test_answer(dialog_id, default):
    global _answers
    if _answers is None:
        try:
            with open(_test_file("AJAR_TEST_ANSWERS", "answers.json")) as f:
                _answers = json.load(f)
        except (OSError, ValueError):
            _answers = {}
    return _answers.get(dialog_id, default)


def log_event(event, dialog_id, **fields):
    path = _test_file("AJAR_TEST_LOG", "log.jsonl")
    if not path or not os.path.exists(TEST_FLAG):
        return
    entry = {"time": time.time(), "kind": event, "id": dialog_id}
    entry.update({("detail_" + k if k in ("kind", "id", "time") else k): v for k, v in fields.items()})
    with open(path, "a") as f:
        f.write(json.dumps(entry) + "\n")


def _have_display():
    return bool(os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY"))


def _qt():
    """Return the QtWidgets module, creating the application once."""
    global _app
    if not _have_display():
        return None
    try:
        from PyQt6 import QtGui, QtWidgets
    except ImportError:
        return None
    if _app is None:
        _app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv[:1])
        _app.setWindowIcon(QtGui.QIcon.fromTheme(APP_ICON))
        _app.setDesktopFileName("ajar-apps")
    return QtWidgets


def _use_terminal():
    return sys.stdin.isatty() and (os.environ.get("AJAR_PREFER_TERMINAL") == "1" or not _have_display())


def message(dialog_id, title, text, details=None, level="info"):
    log_event("message", dialog_id, title=title, text=text, details=details, level=level)
    if test_mode():
        return
    if _use_terminal():
        print(f"\n{title}\n{text}")
        if details:
            print(details)
        return
    qw = _qt()
    if qw is None:
        print(f"{title}: {text}", file=sys.stderr)
        return
    box = qw.QMessageBox()
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon({"info": qw.QMessageBox.Icon.Information,
                 "warning": qw.QMessageBox.Icon.Warning,
                 "error": qw.QMessageBox.Icon.Critical}[level])
    if details:
        box.setDetailedText(details)
    box.exec()


def ask(dialog_id, title, text, details=None, yes="OK", no="Cancel",
        checkboxes=None, warning=False):
    """Ask a yes/no question.  checkboxes is a list of (key, label, default).

    Returns (answer, {key: checked}).
    """
    checkboxes = checkboxes or []
    defaults = {k: d for k, _, d in checkboxes}
    if test_mode():
        ans = _test_answer(dialog_id, {"answer": False})
        if isinstance(ans, bool):
            ans = {"answer": ans}
        states = dict(defaults)
        states.update(ans.get("checkboxes", {}))
        log_event("ask", dialog_id, title=title, text=text, details=details,
                  warning=warning, answer=bool(ans.get("answer")), checkboxes=states)
        return bool(ans.get("answer")), states
    log_event("ask", dialog_id, title=title, text=text, warning=warning)
    if _use_terminal():
        print(f"\n{title}\n{text}")
        if details:
            print(details)
        states = dict(defaults)
        for key, label, default in checkboxes:
            r = input(f"{label} [{'Y/n' if default else 'y/N'}] ").strip().lower()
            if r:
                states[key] = r.startswith("y")
        r = input(f"{yes}? [y/N] ").strip().lower()
        return r.startswith("y"), states
    qw = _qt()
    if qw is None:
        return False, defaults
    box = qw.QMessageBox()
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(qw.QMessageBox.Icon.Warning if warning else qw.QMessageBox.Icon.Question)
    if details:
        box.setDetailedText(details)
    yes_btn = box.addButton(yes, qw.QMessageBox.ButtonRole.AcceptRole)
    box.addButton(no, qw.QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(None if warning else yes_btn)
    widgets = {}
    if checkboxes:
        holder = qw.QWidget()
        lay = qw.QVBoxLayout(holder)
        lay.setContentsMargins(0, 0, 0, 0)
        for key, label, default in checkboxes:
            cb = qw.QCheckBox(label)
            cb.setChecked(default)
            lay.addWidget(cb)
            widgets[key] = cb
        grid = box.layout()
        grid.addWidget(holder, grid.rowCount(), 0, 1, grid.columnCount())
    box.exec()
    states = {k: w.isChecked() for k, w in widgets.items()} or defaults
    return box.clickedButton() is yes_btn, states


def choose(dialog_id, title, text, options, details=None, warning=False):
    """options: list of (key, label).  Returns the chosen key or None."""
    if test_mode():
        ans = _test_answer(dialog_id, None)
        log_event("choose", dialog_id, title=title, text=text, details=details,
                  options=[k for k, _ in options], answer=ans)
        return ans
    log_event("choose", dialog_id, title=title, text=text)
    if _use_terminal():
        print(f"\n{title}\n{text}")
        for i, (_, label) in enumerate(options, 1):
            print(f"  {i}. {label}")
        r = input("Choose a number (Enter to cancel): ").strip()
        if r.isdigit() and 1 <= int(r) <= len(options):
            return options[int(r) - 1][0]
        return None
    qw = _qt()
    if qw is None:
        return None
    box = qw.QMessageBox()
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(qw.QMessageBox.Icon.Warning if warning else qw.QMessageBox.Icon.Question)
    if details:
        box.setDetailedText(details)
    buttons = {}
    for key, label in options:
        buttons[box.addButton(label, qw.QMessageBox.ButtonRole.ActionRole)] = key
    box.addButton("Close", qw.QMessageBox.ButtonRole.RejectRole)
    box.exec()
    return buttons.get(box.clickedButton())


def run_with_progress(dialog_id, title, text, cmd, env=None, cwd=None):
    """Run cmd, showing its output.  Returns (returncode, output)."""
    log_event("progress", dialog_id, title=title, text=text, cmd=cmd)
    qw = None if (test_mode() or _use_terminal()) else _qt()
    if qw is None:
        if _use_terminal() and not test_mode():
            print(f"\n{text}")
            proc = subprocess.run(cmd, env=env, cwd=cwd)
            return proc.returncode, ""
        proc = subprocess.run(cmd, env=env, cwd=cwd, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, errors="replace")
        log_event("progress-done", dialog_id, rc=proc.returncode, output=proc.stdout[-4000:])
        return proc.returncode, proc.stdout
    from PyQt6 import QtCore
    dlg = qw.QDialog()
    dlg.setWindowTitle(title)
    dlg.resize(640, 360)
    lay = qw.QVBoxLayout(dlg)
    label = qw.QLabel(text)
    label.setWordWrap(True)
    lay.addWidget(label)
    bar = qw.QProgressBar()
    bar.setRange(0, 0)
    lay.addWidget(bar)
    out = qw.QPlainTextEdit()
    out.setReadOnly(True)
    lay.addWidget(out)
    close = qw.QPushButton("Cancel")
    lay.addWidget(close)
    proc = QtCore.QProcess()
    if env is not None:
        penv = QtCore.QProcessEnvironment()
        for k, v in env.items():
            penv.insert(k, v)
        proc.setProcessEnvironment(penv)
    if cwd:
        proc.setWorkingDirectory(cwd)
    proc.setProcessChannelMode(QtCore.QProcess.ProcessChannelMode.MergedChannels)
    chunks = []

    def read():
        data = bytes(proc.readAll()).decode(errors="replace")
        chunks.append(data)
        out.moveCursor(out.textCursor().MoveOperation.End)
        out.insertPlainText(data)

    result = {"rc": None}

    def done(rc, _status):
        result["rc"] = rc
        bar.setRange(0, 1)
        bar.setValue(1)
        if rc == 0:
            dlg.accept()
        else:
            label.setText(text + "\n\nThis didn't work. The details are below.")
            close.setText("Close")

    def cancel():
        if proc.state() != QtCore.QProcess.ProcessState.NotRunning:
            proc.kill()
        dlg.reject()

    proc.readyRead.connect(read)
    proc.finished.connect(done)
    close.clicked.connect(cancel)
    proc.start(cmd[0], cmd[1:])
    dlg.exec()
    if result["rc"] is None:
        proc.waitForFinished(3000)
        return 1, "".join(chunks)
    return result["rc"], "".join(chunks)


def open_url(url):
    if test_mode():
        log_event("open-url", "open-url", url=url)
        return
    subprocess.Popen(["xdg-open", url], start_new_session=True)
