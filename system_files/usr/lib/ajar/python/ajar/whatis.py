"""ajar-whatis: identify a file by its content and suggest an app."""
import argparse
import os
import subprocess

from . import common, ui

APP_DIRS = [os.path.join(common.HOME, ".local/share/applications"),
            "/var/lib/flatpak/exports/share/applications",
            os.path.join(common.HOME, ".local/share/flatpak/exports/share/applications"),
            "/usr/local/share/applications", "/usr/share/applications"]


def identify(path):
    def run(*args):
        try:
            return subprocess.run(["file", "--brief", *args, path], capture_output=True,
                                  text=True, timeout=30).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""
    return run("--mime-type"), run()


def default_app(mime):
    try:
        out = subprocess.run(["xdg-mime", "query", "default", mime], capture_output=True,
                             text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        out = ""
    if not out:
        return None
    for d in APP_DIRS:
        p = os.path.join(d, out)
        if os.path.exists(p):
            return p
    return None


def extension_for(mime):
    best = None
    try:
        with open("/usr/share/mime/globs2") as f:
            for line in f:
                parts = line.strip().split(":")
                if len(parts) >= 3 and parts[1] == mime and parts[2].startswith("*."):
                    weight = int(parts[0]) if parts[0].isdigit() else 0
                    ext = parts[2][1:]
                    if "*" in ext or "[" in ext:
                        continue
                    if best is None or weight > best[0]:
                        best = (weight, ext)
    except OSError:
        pass
    return best[1] if best else None


def launch(desktop, path):
    de = common.read_desktop(desktop)
    args = common.exec_with_file(de.get("Exec", ""), path)
    ui.log_event("whatis-open", "whatis-open", desktop=os.path.basename(desktop), args=args)
    if ui.test_mode():
        return
    subprocess.Popen(args, start_new_session=True)


def main(argv=None):
    p = argparse.ArgumentParser(prog="ajar-whatis", description="Identify a file by its content.")
    p.add_argument("file")
    a = p.parse_args(argv)
    path = os.path.realpath(a.file)
    mime, desc = identify(path)
    ui.log_event("whatis", "whatis", path=path, mime=mime, description=desc)
    generic = mime in ("", "application/octet-stream", "inode/x-empty")
    app = None if generic else default_app(mime)
    name = os.path.basename(path)
    if generic:
        choice = ui.choose(
            "whatis-unknown", "Unknown file",
            f"Ajar couldn't tell what {name} is. It may belong to a program that is the only "
            "one able to open it. You can try to open it as text, or search the web for its "
            "name ending.",
            [("text", "Open as text"), ("web", "Search the web")], details=desc)
        if choice == "text":
            launch("/usr/share/applications/org.kde.kate.desktop", path)
        elif choice == "web":
            from urllib.parse import quote_plus
            ext = os.path.splitext(name)[1] or name
            ui.open_url("https://duckduckgo.com/?q=" + quote_plus(f"{ext} file type"))
        return 0
    app_name = common.read_desktop(app).get("Name", "an app") if app else None
    ext = extension_for(mime)
    options = []
    if app:
        options.append(("open", f"Open with {app_name}"))
    if ext and not name.lower().endswith(ext.lower()):
        options.append(("rename", f"Rename to end in {ext} and open"))
    options.append(("text", "Open as text"))
    text = f"{name} is {desc[:200]} ({mime})."
    text += f" {app_name} can open it." if app else " No app on this computer opens this kind of file yet."
    if not app:
        options.insert(0, ("search", "Look for an app"))
    choice = ui.choose("whatis-known", f"What is {name}?", text, options, details=desc)
    if choice == "open" and app:
        launch(app, path)
    elif choice == "rename":
        new = path + ext
        if not os.path.exists(new):
            os.rename(path, new)
            path = new
        if app:
            launch(app, path)
    elif choice == "text":
        launch("/usr/share/applications/org.kde.kate.desktop", path)
    elif choice == "search":
        subprocess.Popen(["ajar-apps", "--search", mime.split("/")[-1]], start_new_session=True)
    return 0
