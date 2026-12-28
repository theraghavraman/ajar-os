#!/usr/bin/env python3
"""Runs inside a test VM, as the logged-in user, on any desktop: makes a few
sample files, opens each the way a double-click does (xdg-open) and checks
that the desktop's default app for it starts. Prints JSON."""
import configparser
import json
import os
import shlex
import struct
import subprocess
import sys
import time
import zipfile
import zlib

D = os.path.expanduser("~/ajar-files-check")


def png(path):
    w, h = 32, 32
    raw = b"".join(b"\x00" + bytes([200, 120, 40]) * w for _ in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    open(path, "wb").write(data)


def pdf(path):
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Contents 4 0 R "
            b"/Resources << /Font << /F1 5 0 R >> >> >>",
            None, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    stream = b"BT /F1 18 Tf 30 100 Td (Ajar sample PDF) Tj ET"
    objs[3] = b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream"
    out = b"%PDF-1.4\n"
    offs = []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    x = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for o in offs:
        out += b"%010d 00000 n \n" % o
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
    open(path, "wb").write(out)


def odt(path):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/vnd.oasis.opendocument.text")
        z.writestr("META-INF/manifest.xml",
                   '<?xml version="1.0" encoding="UTF-8"?><manifest:manifest '
                   'xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">'
                   '<manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.text"/>'
                   '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
                   '</manifest:manifest>')
        z.writestr("content.xml",
                   '<?xml version="1.0" encoding="UTF-8"?><office:document-content '
                   'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
                   'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" office:version="1.2">'
                   '<office:body><office:text><text:p>Ajar sample document</text:p></office:text></office:body>'
                   '</office:document-content>')


def make():
    os.makedirs(D, exist_ok=True)
    open(f"{D}/sample.txt", "w").write("Ajar sample text\n")
    open(f"{D}/sample.svg", "w").write('<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64">'
                                       '<circle cx="32" cy="32" r="28" fill="#c87828"/></svg>\n')
    png(f"{D}/sample.png")
    pdf(f"{D}/sample.pdf")
    odt(f"{D}/sample.odt")
    open(f"{D}/sample.srt", "w").write("1\n00:00:01,000 --> 00:00:03,000\nAjar sample subtitle\n")
    open(f"{D}/sample.vtt", "w").write("WEBVTT\n\n00:00:01.000 --> 00:00:03.000\nAjar sample subtitle\n")
    open(f"{D}/sample.mbox", "w").write("From a@example.com Mon Jan  1 00:00:00 2026\nFrom: A <a@example.com>\n"
                                        "Subject: Ajar sample\n\nHello\n")
    with zipfile.ZipFile(f"{D}/sample.zip", "w") as z:
        z.writestr("readme.txt", "inside\n")


def desktop_exec(desktop_id):
    for base in [os.path.expanduser("~/.local/share/applications"), "/usr/local/share/applications",
                 "/usr/share/applications", "/var/lib/flatpak/exports/share/applications"]:
        p = os.path.join(base, desktop_id)
        if os.path.exists(p):
            cp = configparser.ConfigParser(interpolation=None, strict=False)
            cp.read(p)
            ex = cp.get("Desktop Entry", "Exec", fallback="")
            words = [w for w in shlex.split(ex) if not w.startswith("%") and "=" not in w.split("/")[0]]
            words = [w for w in words if w not in ("env",)]
            return os.path.basename(words[0]) if words else ""
    return ""


def my_procs():
    uid = os.getuid()
    out = {}
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            if os.stat(f"/proc/{pid}").st_uid != uid:
                continue
            out[int(pid)] = open(f"/proc/{pid}/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace")
        except OSError:
            pass
    return out


def check(name):
    path = f"{D}/{name}"
    mime = subprocess.run(["xdg-mime", "query", "filetype", path], capture_output=True, text=True).stdout.strip()
    app = subprocess.run(["xdg-mime", "query", "default", mime], capture_output=True, text=True).stdout.strip()
    exe = desktop_exec(app) if app else ""
    before = my_procs()
    subprocess.Popen(["xdg-open", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    found = ""
    end = time.time() + 30
    while time.time() < end and not found:
        time.sleep(2)
        for pid, cmd in my_procs().items():
            if pid in before or "xdg-open" in cmd or "files_check" in cmd:
                continue
            if (exe and exe in cmd) or (os.path.basename(name) in cmd and "xdg" not in cmd):
                found = cmd[:160]
                break
    time.sleep(3)
    for pid, cmd in my_procs().items():
        if pid not in before and "files_check" not in cmd and ((exe and exe in cmd) or os.path.basename(name) in cmd):
            try:
                os.kill(pid, 15)
            except OSError:
                pass
    return {"file": name, "mime": mime, "default": app, "started": found, "ok": bool(found)}


def main():
    make()
    res = [check(n) for n in ["sample.txt", "sample.png", "sample.svg", "sample.pdf", "sample.odt",
                              "sample.zip", "sample.srt", "sample.vtt", "sample.mbox"]]
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
