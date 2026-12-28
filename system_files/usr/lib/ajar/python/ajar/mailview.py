"""Mailbox Viewer: opens an .mbox file (a whole mail folder saved as one file)
and shows its messages, read-only. Thunderbird only reads .mbox files through
an add-on, so double-clicking one used to open Thunderbird without the mail."""
import argparse
import email
import email.policy
import html
import json
import mailbox
import re

from . import ui


def _text(msg):
    """The readable text of a message: the plain-text part, or HTML turned into text."""
    if msg.is_multipart():
        plain = htmlpart = None
        for part in msg.walk():
            if part.get_content_disposition() == "attachment":
                continue
            ctype = part.get_content_type()
            if ctype == "text/plain" and plain is None:
                plain = part
            elif ctype == "text/html" and htmlpart is None:
                htmlpart = part
        part = plain or htmlpart
        if part is None:
            return ""
    else:
        part = msg
    try:
        body = part.get_content()
    except (LookupError, KeyError, ValueError):
        payload = part.get_payload(decode=True) or b""
        body = payload.decode("utf-8", "replace")
    if part.get_content_type() == "text/html":
        body = re.sub(r"(?is)<(script|style).*?</\1>", "", body)
        body = re.sub(r"(?i)<br\s*/?>|</p>|</div>", "\n", body)
        body = html.unescape(re.sub(r"<[^>]+>", "", body))
    return body.strip()


def attachments(msg):
    return [p.get_filename() or "(unnamed)" for p in msg.walk() if p.get_content_disposition() == "attachment"]


def read(path):
    box = mailbox.mbox(path, factory=lambda f: email.message_from_binary_file(f, policy=email.policy.default),
                       create=False)
    out = []
    for msg in box:
        out.append({"from": str(msg.get("From", "")), "to": str(msg.get("To", "")),
                    "date": str(msg.get("Date", "")), "subject": str(msg.get("Subject", "(no subject)")),
                    "text": _text(msg), "attachments": attachments(msg)})
    return out


def window(path, messages):
    qw = ui._qt()
    if qw is None:
        for m in messages:
            print(f"{m['date']}  {m['from']}\n  {m['subject']}\n")
        return 0
    from PyQt6 import QtCore
    win = qw.QWidget()
    name = path.rsplit("/", 1)[-1]
    win.setWindowTitle(f"{name} - Mailbox Viewer")
    ui.log_event("window", "mailview", file=path, messages=len(messages))
    win.resize(1000, 650)
    lay = qw.QVBoxLayout(win)
    info = qw.QLabel(f"{len(messages)} messages in {name}. This viewer only reads the file; "
                     "to keep the mail in Thunderbird, use its ImportExportTools add-on.")
    info.setWordWrap(True)
    lay.addWidget(info)
    split = qw.QSplitter(QtCore.Qt.Orientation.Vertical)
    table = qw.QTreeWidget()
    table.setHeaderLabels(["Date", "From", "Subject"])
    table.setRootIsDecorated(False)
    for m in messages:
        qw.QTreeWidgetItem(table, [m["date"], m["from"], m["subject"]])
    body = qw.QPlainTextEdit()
    body.setReadOnly(True)
    split.addWidget(table)
    split.addWidget(body)
    lay.addWidget(split, 1)

    def show():
        i = table.indexOfTopLevelItem(table.currentItem())
        if 0 <= i < len(messages):
            m = messages[i]
            att = ("\nAttachments: " + ", ".join(m["attachments"])) if m["attachments"] else ""
            body.setPlainText(f"From: {m['from']}\nTo: {m['to']}\nDate: {m['date']}\nSubject: {m['subject']}"
                              f"{att}\n\n{m['text']}")
    table.currentItemChanged.connect(lambda *_: show())
    if messages:
        table.setCurrentItem(table.topLevelItem(0))
    win.show()
    return ui._app.exec()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Show the messages in an .mbox file.")
    ap.add_argument("file")
    ap.add_argument("--json", action="store_true", help="print the messages as JSON instead")
    a = ap.parse_args(argv)
    try:
        messages = read(a.file)
    except (OSError, mailbox.Error) as e:
        ui.message("mailview-error", "Mailbox Viewer", f"Ajar couldn't read this mailbox: {e}", level="error")
        return 1
    if a.json:
        print(json.dumps(messages, indent=1))
        return 0
    return window(a.file, messages)
