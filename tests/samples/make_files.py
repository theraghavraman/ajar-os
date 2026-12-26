#!/usr/bin/env python3
"""Make one sample of each common file type for the phase 2 VM test.

Writes the files and manifest.json (file name, expected type, group) into
the output folder.  Uses tools installed on the Ubuntu runner; a sample
whose tool is missing is listed as skipped instead of failing the build.
"""
import json
import os
import shutil
import sqlite3
import struct
import subprocess
import sys
import urllib.request
import zipfile

out, work = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
manifest, skipped = [], []


def add(name, mime, group):
    if os.path.exists(os.path.join(out, name)) and os.path.getsize(os.path.join(out, name)) > 0:
        manifest.append({"file": name, "mime": mime, "group": group})
    else:
        skipped.append(name)


def run(cmd, **kw):
    print("+", cmd if isinstance(cmd, str) else " ".join(cmd), flush=True)
    r = subprocess.run(cmd, shell=isinstance(cmd, str), **kw)
    return r.returncode == 0


def p(name):
    return os.path.join(out, name)


def w(name):
    return os.path.join(work, name)


TEXT = "Ajar sample document. If you can read this, the file opened."

# --- Documents -----------------------------------------------------------
try:
    from odf.opendocument import OpenDocumentText, OpenDocumentSpreadsheet, \
        OpenDocumentPresentation, OpenDocumentDrawing
    from odf.text import P
    from odf.table import Table, TableRow, TableCell
    from odf.draw import Page
    doc = OpenDocumentText(); doc.text.addElement(P(text=TEXT)); doc.save(p("sample.odt"))
    ss = OpenDocumentSpreadsheet(); t = Table(name="Sheet1"); r = TableRow(); c = TableCell()
    c.addElement(P(text="42")); r.addElement(c); t.addElement(r); ss.spreadsheet.addElement(t)
    ss.save(p("sample.ods"))
    from odf.style import MasterPage, PageLayout
    pres = OpenDocumentPresentation(); pl = PageLayout(name="PL"); pres.automaticstyles.addElement(pl)
    mp = MasterPage(name="Default", pagelayoutname=pl); pres.masterstyles.addElement(mp)
    pres.presentation.addElement(Page(masterpagename=mp)); pres.save(p("sample.odp"))
    dr = OpenDocumentDrawing(); pl2 = PageLayout(name="PL2"); dr.automaticstyles.addElement(pl2)
    mp2 = MasterPage(name="Default", pagelayoutname=pl2); dr.masterstyles.addElement(mp2)
    dr.drawing.addElement(Page(masterpagename=mp2)); dr.save(p("sample.odg"))
except Exception as e:  # noqa: BLE001
    print("odf:", e)
add("sample.odt", "application/vnd.oasis.opendocument.text", "documents")
add("sample.ods", "application/vnd.oasis.opendocument.spreadsheet", "documents")
add("sample.odp", "application/vnd.oasis.opendocument.presentation", "documents")
add("sample.odg", "application/vnd.oasis.opendocument.graphics", "documents")
try:
    import docx
    d = docx.Document(); d.add_paragraph(TEXT); d.save(p("sample.docx"))
    import openpyxl
    wb = openpyxl.Workbook(); wb.active["A1"] = 42; wb.save(p("sample.xlsx"))
    import pptx
    pr = pptx.Presentation(); s = pr.slides.add_slide(pr.slide_layouts[0])
    s.shapes.title.text = TEXT; pr.save(p("sample.pptx"))
except Exception as e:  # noqa: BLE001
    print("ooxml:", e)
add("sample.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "documents")
add("sample.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "documents")
add("sample.pptx", "application/vnd.openxmlformats-officedocument.presentationml.presentation", "documents")
# Older Microsoft formats and PDF, converted with LibreOffice on the runner
if shutil.which("soffice"):
    for src, fmt in (("sample.odt", "doc"), ("sample.ods", "xls"), ("sample.odp", "ppt"),
                     ("sample.odt", "pdf"), ("sample.odt", "rtf")):
        run(["soffice", "--headless", "--convert-to", fmt, "--outdir", out, p(src)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
add("sample.doc", "application/msword", "documents")
add("sample.xls", "application/vnd.ms-excel", "documents")
add("sample.ppt", "application/vnd.ms-powerpoint", "documents")
add("sample.rtf", "application/rtf", "documents")
add("sample.pdf", "application/pdf", "documents")
with open(p("sample.csv"), "w") as f:
    f.write("name,value\napples,3\npears,5\n")
add("sample.csv", "text/csv", "documents")
# Apple iWork: LibreOffice's own test files (MPL-2.0), fetched for the test
iwork = {
    "sample.pages": ("application/vnd.apple.pages", "writerperfect/qa/unit/data/writer/libetonyek"),
    "sample.numbers": ("application/vnd.apple.numbers", "writerperfect/qa/unit/data/calc/libetonyek"),
    "sample.key": ("application/vnd.apple.keynote", "writerperfect/qa/unit/data/impress/libetonyek"),
}
for name, (mime, folder) in iwork.items():
    ext = name.rsplit(".", 1)[1]
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/LibreOffice/core/contents/{folder}",
                                     headers={"Accept": "application/vnd.github+json",
                                              **({"Authorization": "Bearer " + os.environ["GH_TOKEN"]}
                                                 if os.environ.get("GH_TOKEN") else {})})
        entries = json.load(urllib.request.urlopen(req, timeout=60))
        cand = [e for e in entries if e["type"] == "file" and e["name"].endswith("." + ext)]
        if cand:
            cand.sort(key=lambda e: e["size"])
            urllib.request.urlretrieve(cand[0]["download_url"], p(name))
            print("iwork:", name, "<-", cand[0]["path"])
    except Exception as e:  # noqa: BLE001
        print("iwork:", name, e)
    add(name, mime, "documents")

# --- E-books ---------------------------------------------------------------
with zipfile.ZipFile(p("sample.epub"), "w") as z:
    z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip")
    z.writestr("META-INF/container.xml", '<?xml version="1.0"?><container version="1.0" '
               'xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile '
               'full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>'
               '</rootfiles></container>')
    z.writestr("OEBPS/content.opf", '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" '
               'version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
               '<dc:identifier id="id">ajar-sample</dc:identifier><dc:title>Ajar sample</dc:title>'
               '<dc:language>en</dc:language><meta property="dcterms:modified">2026-12-26T00:00:00Z</meta>'
               '</metadata><manifest><item id="c" href="c.xhtml" media-type="application/xhtml+xml"/>'
               '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
               '</manifest><spine><itemref idref="c"/></spine></package>')
    z.writestr("OEBPS/nav.xhtml", '<?xml version="1.0"?><html xmlns="http://www.w3.org/1999/xhtml" '
               'xmlns:epub="http://www.idpf.org/2007/ops"><body><nav epub:type="toc"><ol><li>'
               '<a href="c.xhtml">Start</a></li></ol></nav></body></html>')
    z.writestr("OEBPS/c.xhtml", f'<?xml version="1.0"?><html xmlns="http://www.w3.org/1999/xhtml">'
               f'<head><title>Ajar</title></head><body><p>{TEXT}</p></body></html>')
add("sample.epub", "application/epub+zip", "ebooks")
with open(p("sample.fb2"), "w") as f:
    f.write('<?xml version="1.0" encoding="utf-8"?><FictionBook xmlns="http://www.gribuser.ru/xml/fictionbook/2.0">'
            '<description><title-info><book-title>Ajar sample</book-title><lang>en</lang></title-info>'
            f'</description><body><section><p>{TEXT}</p></section></body></FictionBook>')
add("sample.fb2", "application/x-fictionbook+xml", "ebooks")
run(["convert", "-size", "300x400", "xc:white", "-fill", "black", "-pointsize", "20",
     "-annotate", "+20+60", "Ajar sample", w("page.pgm")])
run(["c44", w("page.pgm"), p("sample.djvu")]) or run(["cjb2", w("page.pgm"), p("sample.djvu")])
add("sample.djvu", "image/vnd.djvu", "ebooks")

# --- Images ------------------------------------------------------------------
run(["convert", "-size", "400x300", "gradient:#2a6df4-#f4b42a", "-fill", "white", "-pointsize", "36",
     "-annotate", "+40+160", "Ajar", w("base.png")])
for ext in ("png", "jpg", "gif", "webp", "tiff", "bmp", "psd", "ico"):
    src = w("base.png")
    if ext == "ico":
        run(["convert", src, "-resize", "64x64", p("sample.ico")])
    else:
        run(["convert", src, p(f"sample.{ext}")])
mimes = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp",
         "tiff": "image/tiff", "bmp": "image/bmp", "psd": "image/vnd.adobe.photoshop",
         "ico": "image/vnd.microsoft.icon"}
for ext, mime in mimes.items():
    add(f"sample.{ext}", mime, "images")
with open(p("sample.svg"), "w") as f:
    f.write('<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200"><rect width="200" '
            'height="200" rx="30" fill="#2a6df4"/><text x="40" y="115" font-size="48" fill="white">'
            'Ajar</text></svg>')
add("sample.svg", "image/svg+xml", "images")
run(["heif-enc", "-q", "60", "-o", p("sample.heic"), w("base.png")]) or \
    run(["heif-enc", "-o", p("sample.heic"), w("base.jpg") if os.path.exists(w("base.jpg")) else p("sample.jpg")])
add("sample.heic", "image/heif", "images")
run(["heif-enc", "-A", "-o", p("sample.avif"), w("base.png")]) or run(["convert", w("base.png"), p("sample.avif")])
add("sample.avif", "image/avif", "images")
run(["cjxl", w("base.png"), p("sample.jxl")])
add("sample.jxl", "image/jxl", "images")
try:  # a real camera RAW (DNG) made with pidng
    import numpy as np
    from pidng.core import RAW2DNG, DNGTags, Tag
    from pidng.defs import CFAPattern, CalibrationIlluminant, DNGVersion, PhotometricInterpretation
    h, wd = 256, 384
    raw = (np.random.rand(h, wd) * 4095).astype(np.uint16)
    t = DNGTags()
    for tag, val in ((Tag.ImageWidth, wd), (Tag.ImageLength, h), (Tag.TileWidth, wd), (Tag.TileLength, h),
                     (Tag.Orientation, 1), (Tag.PhotometricInterpretation, PhotometricInterpretation.Color_Filter_Array),
                     (Tag.SamplesPerPixel, 1), (Tag.BitsPerSample, 12), (Tag.CFARepeatPatternDim, [2, 2]),
                     (Tag.CFAPattern, CFAPattern.RGGB), (Tag.BlackLevel, 0), (Tag.WhiteLevel, 4095),
                     (Tag.ColorMatrix1, [[1, 1], [0, 1], [0, 1], [0, 1], [1, 1], [0, 1], [0, 1], [0, 1], [1, 1]]),
                     (Tag.CalibrationIlluminant1, CalibrationIlluminant.D65),
                     (Tag.AsShotNeutral, [[1, 1], [1, 1], [1, 1]]), (Tag.Make, "Ajar"), (Tag.Model, "Test"),
                     (Tag.DNGVersion, DNGVersion.V1_4), (Tag.DNGBackwardVersion, DNGVersion.V1_2)):
        t.set(tag, val)
    conv = RAW2DNG(); conv.options(t, path="", compress=False)
    conv.convert(raw, filename=os.path.splitext(p("sample.dng"))[0])
except Exception as e:  # noqa: BLE001
    print("dng:", e)
add("sample.dng", "image/x-adobe-dng", "images")

# --- Video and audio ----------------------------------------------------------
ff = ["ffmpeg", "-y", "-loglevel", "error"]
vsrc = ["-f", "lavfi", "-i", "testsrc=duration=3:size=320x240:rate=25"]
asrc = ["-f", "lavfi", "-i", "sine=frequency=440:duration=3"]
videos = {"sample.mp4": (["-c:v", "libx264", "-pix_fmt", "yuv420p"], "video/mp4"),
          "sample.mkv": (["-c:v", "libvpx-vp9"], "video/x-matroska"),
          "sample.webm": (["-c:v", "libvpx"], "video/webm"),
          "sample.avi": (["-c:v", "mjpeg"], "video/x-msvideo"),
          "sample.mov": (["-c:v", "libx264", "-pix_fmt", "yuv420p"], "video/quicktime")}
for name, (codec, mime) in videos.items():
    run(ff + vsrc + codec + [p(name)])
    add(name, mime, "video")
audios = {"sample.mp3": (["-c:a", "libmp3lame"], "audio/mpeg"),
          "sample.flac": (["-c:a", "flac"], "audio/flac"),
          "sample.ogg": (["-c:a", "libvorbis"], "audio/x-vorbis+ogg"),
          "sample.opus": (["-c:a", "libopus"], "audio/x-opus+ogg"),
          "sample.wav": ([], "audio/x-wav"),
          "sample.m4a": (["-c:a", "aac"], "audio/mp4")}
for name, (codec, mime) in audios.items():
    run(ff + asrc + codec + [p(name)])
    add(name, mime, "audio")

# --- Archives -------------------------------------------------------------------
with zipfile.ZipFile(p("sample.zip"), "w") as z:
    z.writestr("readme.txt", TEXT)
add("sample.zip", "application/zip", "archives")
with open(w("readme.txt"), "w") as f:
    f.write(TEXT)
run(["7z", "a", "-bd", p("sample.7z"), w("readme.txt")], stdout=subprocess.DEVNULL)
add("sample.7z", "application/x-7z-compressed", "archives")
run(f"cd {work} && tar -cJf {p('sample.tar.xz')} readme.txt")
add("sample.tar.xz", "application/x-xz-compressed-tar", "archives")
run(f"gzip -c {w('readme.txt')} > {p('readme.txt.gz')}")
add("readme.txt.gz", "application/gzip", "archives")

# --- 3D and CAD --------------------------------------------------------------------
cube_v = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
cube_f = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5),
          (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
with open(p("sample.stl"), "w") as f:
    f.write("solid cube\n")
    for a, b, c in cube_f:
        f.write(" facet normal 0 0 0\n  outer loop\n")
        for i in (a, b, c):
            f.write("   vertex %d %d %d\n" % cube_v[i])
        f.write("  endloop\n endfacet\n")
    f.write("endsolid cube\n")
add("sample.stl", "model/stl", "3d")
with open(p("sample.obj"), "w") as f:
    f.write("# cube\n" + "".join("v %d %d %d\n" % v for v in cube_v) +
            "".join("f %d %d %d\n" % (a + 1, b + 1, c + 1) for a, b, c in cube_f))
add("sample.obj", "model/obj", "3d")
with open(p("sample.ply"), "w") as f:
    f.write("ply\nformat ascii 1.0\nelement vertex 8\nproperty float x\nproperty float y\n"
            "property float z\nelement face 12\nproperty list uchar int vertex_indices\nend_header\n" +
            "".join("%d %d %d\n" % v for v in cube_v) + "".join("3 %d %d %d\n" % f_ for f_ in cube_f))
add("sample.ply", "application/x-ply", "3d")
verts = b"".join(struct.pack("<3f", *v) for v in cube_v)
idx = b"".join(struct.pack("<3H", *f_) for f_ in cube_f)
buf = verts + idx
gltf = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
        "buffers": [{"byteLength": len(buf)}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(verts)},
                        {"buffer": 0, "byteOffset": len(verts), "byteLength": len(idx)}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 8, "type": "VEC3",
                       "min": [0, 0, 0], "max": [1, 1, 1]},
                      {"bufferView": 1, "componentType": 5123, "count": 36, "type": "SCALAR"}]}
import base64
g2 = dict(gltf); g2["buffers"] = [{"byteLength": len(buf),
                                    "uri": "data:application/octet-stream;base64," + base64.b64encode(buf).decode()}]
with open(p("sample.gltf"), "w") as f:
    json.dump(g2, f)
add("sample.gltf", "model/gltf+json", "3d")
js = json.dumps(gltf).encode()
js += b" " * ((4 - len(js) % 4) % 4)
bin_ = buf + b"\0" * ((4 - len(buf) % 4) % 4)
glb = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_)) + \
    struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(bin_), 0x004E4942) + bin_
with open(p("sample.glb"), "wb") as f:
    f.write(glb)
add("sample.glb", "model/gltf-binary", "3d")
model = ('<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" '
         'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources>'
         '<object id="1" type="model"><mesh><vertices>' +
         "".join('<vertex x="%d" y="%d" z="%d"/>' % tuple(10 * c for c in v) for v in cube_v) +
         "</vertices><triangles>" + "".join('<triangle v1="%d" v2="%d" v3="%d"/>' % f_ for f_ in cube_f) +
         '</triangles></mesh></object></resources><build><item objectid="1"/></build></model>')
with zipfile.ZipFile(p("sample.3mf"), "w") as z:
    z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns='
               '"http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" '
               'ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default '
               'Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns='
               '"http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target='
               '"/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
               '</Relationships>')
    z.writestr("3D/3dmodel.model", model)
add("sample.3mf", "model/3mf", "3d")
with open(p("sample.dxf"), "w") as f:
    f.write("0\nSECTION\n2\nENTITIES\n0\nLINE\n8\n0\n10\n0.0\n20\n0.0\n30\n0.0\n11\n100.0\n21\n100.0\n31\n0.0\n"
            "0\nENDSEC\n0\nEOF\n")
add("sample.dxf", "image/vnd.dxf", "3d")

# --- Fonts ---------------------------------------------------------------------------
for src in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",):
    if os.path.exists(src):
        shutil.copy(src, p("sample.ttf"))
add("sample.ttf", "font/ttf", "fonts")
otf = subprocess.run("fc-list --format '%{file}\\n' | grep -i '\\.otf$' | head -1", shell=True,
                     capture_output=True, text=True).stdout.strip()
if otf:
    shutil.copy(otf, p("sample.otf"))
add("sample.otf", "font/otf", "fonts")

# --- Code and text ------------------------------------------------------------------
code = {"sample.py": ("print('hello from Ajar')\n", "text/x-python3"),
        "sample.c": ("#include <stdio.h>\nint main(void){puts(\"hi\");}\n", "text/x-csrc"),
        "sample.js": ("console.log('hi');\n", "text/javascript"),
        "sample.json": ('{"hello": "Ajar"}\n', "application/json"),
        "sample.yaml": ("hello: Ajar\n", "application/yaml"),
        "sample.md": ("# Ajar\n\nHello.\n", "text/markdown"),
        "sample.txt": (TEXT + "\n", "text/plain"),
        "sample.rs": ('fn main() { println!("hi"); }\n', "text/rust"),
        "sample.sql": ("SELECT 1;\n", "application/sql"),
        "sample.html": (f"<!doctype html><title>Ajar</title><p>{TEXT}</p>\n", "text/html")}
for name, (body, mime) in code.items():
    with open(p(name), "w") as f:
        f.write(body)
    add(name, mime, "code")

# --- Database, email, subtitles, torrent ----------------------------------------------
con = sqlite3.connect(p("sample.sqlite"))
con.execute("create table fruit(name text, qty int)")
con.execute("insert into fruit values ('apples', 3)")
con.commit(); con.close()
add("sample.sqlite", "application/vnd.sqlite3", "databases")
eml = ("From: Sample Sender <sender@example.invalid>\r\nTo: you@example.invalid\r\n"
       "Subject: Ajar sample email\r\nDate: Sat, 26 Dec 2026 10:00:00 +0000\r\n"
       "Message-ID: <sample@example.invalid>\r\nMIME-Version: 1.0\r\nContent-Type: text/plain; charset=utf-8\r\n"
       f"\r\n{TEXT}\r\n")
with open(p("sample.eml"), "w", newline="") as f:
    f.write(eml)
add("sample.eml", "message/rfc822", "email")
with open(p("sample.mbox"), "w", newline="") as f:
    f.write("From sender@example.invalid Sat Dec 26 10:00:00 2026\n" + eml.replace("\r\n", "\n") + "\n")
add("sample.mbox", "application/mbox", "email")
subs = {"sample.srt": ("1\n00:00:01,000 --> 00:00:03,000\nHello from Ajar\n\n", "application/x-subrip"),
        "sample.vtt": ("WEBVTT\n\n00:01.000 --> 00:03.000\nHello from Ajar\n", "text/vtt"),
        "sample.ass": ("[Script Info]\nScriptType: v4.00+\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize\n"
                       "Style: Default,Arial,20\n\n[Events]\nFormat: Layer, Start, End, Style, Text\n"
                       "Dialogue: 0,0:00:01.00,0:00:03.00,Default,Hello from Ajar\n", "text/x-ssa")}
for name, (body, mime) in subs.items():
    with open(p(name), "w") as f:
        f.write(body)
    add(name, mime, "subtitles")


def bencode(x):
    if isinstance(x, int):
        return b"i%de" % x
    if isinstance(x, (bytes, str)):
        x = x.encode() if isinstance(x, str) else x
        return b"%d:%s" % (len(x), x)
    if isinstance(x, list):
        return b"l" + b"".join(bencode(i) for i in x) + b"e"
    return b"d" + b"".join(bencode(k) + bencode(v) for k, v in sorted(x.items())) + b"e"


import hashlib
data = TEXT.encode()
torrent = {"announce": "udp://tracker.example.invalid:80",
           "info": {"name": "readme.txt", "length": len(data), "piece length": 16384,
                    "pieces": hashlib.sha1(data).digest()}}
with open(p("sample.torrent"), "wb") as f:
    f.write(bencode(torrent))
add("sample.torrent", "application/x-bittorrent", "torrents")

# --- Disk images ---------------------------------------------------------------------
os.makedirs(w("iso"), exist_ok=True)
with open(w("iso/readme.txt"), "w") as f:
    f.write(TEXT)
run(["xorriso", "-as", "mkisofs", "-quiet", "-V", "AJARSAMPLE", "-J", "-R", "-o", p("sample.iso"), w("iso")])
add("sample.iso", "application/vnd.efi.iso", "disk-images")
run(f"truncate -s 32M {p('sample.img')} && mkfs.vfat -n AJARIMG {p('sample.img')} >/dev/null && "
    f"mcopy -i {p('sample.img')} {w('readme.txt')} ::/readme.txt")
add("sample.img", "application/vnd.efi.img", "disk-images")
run(["qemu-img", "create", "-q", "-f", "qcow2", p("sample.qcow2"), "64M"])
add("sample.qcow2", "application/x-qemu-disk", "disk-images")

# --- Files that need identifying by content -------------------------------------------------
with open(p("mystery.xyzq"), "wb") as f:
    f.write(os.urandom(4096))
add("mystery.xyzq", "application/octet-stream", "unknown")
shutil.copy(p("sample.png"), p("photo-without-ending"))
add("photo-without-ending", "image/png", "unknown")

with open(os.path.join(out, "manifest.json"), "w") as f:
    json.dump({"files": manifest, "skipped": skipped}, f, indent=1)
print(f"{len(manifest)} samples, skipped: {skipped}")
