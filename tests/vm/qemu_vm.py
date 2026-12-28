"""Small helpers to drive a QEMU virtual machine from Python.

Used by the phase 1 VM test. Talks to QEMU over two unix sockets:
  - QMP (machine control: screenshots, power off)
  - the first serial port (text console)
"""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import threading
import time
from pathlib import Path


class TestFailure(Exception):
    pass


class QMP:
    def __init__(self, path: Path, timeout: float = 60):
        deadline = time.time() + timeout
        while True:
            try:
                self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                self.sock.connect(str(path))
                break
            except OSError:
                if time.time() > deadline:
                    raise
                time.sleep(0.5)
        self.file = self.sock.makefile("rwb", buffering=0)
        self._read()  # greeting
        self.cmd("qmp_capabilities")

    def _read(self) -> dict:
        while True:
            line = self.file.readline()
            if not line:
                raise TestFailure("QMP connection closed")
            msg = json.loads(line)
            if "event" in msg:
                continue
            return msg

    def cmd(self, name: str, **args) -> dict:
        payload = {"execute": name}
        if args:
            payload["arguments"] = args
        self.file.write(json.dumps(payload).encode() + b"\n")
        reply = self._read()
        if "error" in reply:
            raise TestFailure(f"QMP {name} failed: {reply['error']}")
        return reply.get("return", {})

    def screenshot(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        # With the 3D card, the screen has no picture ("no surface") until the
        # guest's graphics driver sets a mode, and briefly when it changes.
        for attempt in range(5):
            try:
                self.cmd("screendump", filename=str(path), format="png")
                break
            except TestFailure as e:
                if "no surface" not in str(e) or attempt == 4:
                    raise
                time.sleep(2)
        # QEMU writes the file asynchronously on some versions
        for _ in range(20):
            if path.exists() and path.stat().st_size > 0:
                break
            time.sleep(0.25)
        return path

    def send_keys(self, keys: list[str], hold_ms: int = 80):
        self.cmd(
            "send-key",
            keys=[{"type": "qcode", "data": k} for k in keys],
            **{"hold-time": hold_ms},
        )

    def type_text(self, text: str):
        special = {
            " ": ["spc"], ",": ["comma"], "=": ["equal"], ".": ["dot"],
            "-": ["minus"], "/": ["slash"], "_": ["shift", "minus"], ":": ["shift", "semicolon"],
        }
        for ch in text:
            if ch in special:
                keys = special[ch]
            elif ch.isupper():
                keys = ["shift", ch.lower()]
            else:
                keys = [ch]
            self.send_keys(keys)
            time.sleep(0.05)

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


class Serial:
    """Expect-style access to the VM's first serial port."""

    def __init__(self, path: Path, log: Path, timeout: float = 60):
        deadline = time.time() + timeout
        while True:
            try:
                self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                self.sock.connect(str(path))
                break
            except OSError:
                if time.time() > deadline:
                    raise
                time.sleep(0.5)
        self.sock.settimeout(1.0)
        self.buf = ""
        self.closed = False
        self.lock = threading.Lock()
        self.log = open(log, "a", encoding="utf-8", errors="replace")
        # Always read the serial port in the background, so the VM never waits
        # on a full serial buffer.
        self.thread = threading.Thread(target=self._reader, daemon=True)
        self.thread.start()

    def _reader(self):
        while not self.closed:
            try:
                data = self.sock.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                break
            if not data:
                break
            text = data.decode("utf-8", errors="replace")
            with self.lock:
                self.log.write(text)
                self.log.flush()
                self.buf += text
                if len(self.buf) > 200_000:
                    self.buf = self.buf[-100_000:]
        self.closed = True

    def _pump(self):
        """Wait a little for more serial output (the reader thread collects it)."""
        if self.closed:
            raise TestFailure("serial console closed (VM stopped?)")
        time.sleep(0.2)

    def expect(self, pattern: str, timeout: float) -> re.Match:
        rx = re.compile(pattern)
        deadline = time.time() + timeout
        while True:
            with self.lock:
                m = rx.search(self.buf)
                if m:
                    self.buf = self.buf[m.end():]
                    return m
            if time.time() > deadline:
                raise TestFailure(f"timed out after {timeout:.0f}s waiting for {pattern!r}")
            self._pump()

    def send(self, text: str):
        try:
            self.sock.sendall(text.encode())
        except OSError as e:
            raise TestFailure(f"serial console closed (VM stopped?): {e}")

    def run(self, command: str, timeout: float = 300) -> tuple[int, str]:
        """Run a shell command at a logged-in prompt and return (rc, output)."""
        tag = f"AJ{int(time.time() * 1000) % 10_000_000}"
        with self.lock:
            self.buf = ""
        self.send(f"{command}; echo {tag}-RC=$?-END\n")
        rx = re.compile(rf"{tag}-RC=(\d+)-END")
        deadline = time.time() + timeout
        while True:
            with self.lock:
                m = rx.search(self.buf)
                if m:
                    out = self.buf[: m.start()]
                    self.buf = self.buf[m.end():]
                    return int(m.group(1)), out
            if time.time() > deadline:
                raise TestFailure(f"timed out after {timeout:.0f}s running {command!r}")
            self._pump()

    def close(self):
        self.closed = True
        try:
            self.sock.close()
        except OSError:
            pass
        self.thread.join(timeout=3)
        with self.lock:
            self.log.close()


class VM:
    def __init__(self, name: str, workdir: Path, args: list[str], memory_gb: int = 6, cpus: int = 4,
                 no_reboot: bool = True, gl: bool = False):
        self.name = name
        self.dir = workdir / name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.qmp_path = self.dir / "qmp.sock"
        self.serial_path = self.dir / "serial.sock"
        for p in (self.qmp_path, self.serial_path):
            if p.exists():
                p.unlink()
        cmd = [
            "qemu-system-x86_64",
            "-name", name,
            "-machine", "q35,accel=kvm,smm=on",
            "-global", "driver=cfi.pflash01,property=secure,value=on",
            "-cpu", "host",
            "-smp", str(cpus),
            "-m", f"{memory_gb}G",
            # gl: a virtual graphics card with 3D (rendered in software on the
            # test machine), for desktops that need it, like niri.
            # The test machine has no GPU render node, so the 3D card is shown
            # on a virtual X screen (Xvfb) with Mesa's software OpenGL.
            *(["-display", "sdl,gl=on", "-vga", "none", "-device", "virtio-vga-gl"] if gl
              else ["-display", "none", "-vga", "virtio"]),
            "-qmp", f"unix:{self.qmp_path},server=on,wait=off",
            "-chardev", f"socket,id=ser0,path={self.serial_path},server=on,wait=off",
            "-serial", "chardev:ser0",
        ] + (["-no-reboot"] if no_reboot else []) + args
        (self.dir / "qemu-command.txt").write_text(" ".join(cmd) + "\n")
        self.stderr = open(self.dir / "qemu-stderr.log", "w")
        env = None
        self.xvfb = None
        if gl:
            import os
            disp = f":{90 + (abs(hash(name)) % 9)}"
            self.xvfb = subprocess.Popen(["Xvfb", disp, "-screen", "0", "1920x1200x24", "+extension", "GLX"],
                                         stdout=self.stderr, stderr=subprocess.STDOUT)
            time.sleep(3)
            env = dict(os.environ, DISPLAY=disp, SDL_VIDEODRIVER="x11", LIBGL_ALWAYS_SOFTWARE="1")
        self.proc = subprocess.Popen(cmd, stdout=self.stderr, stderr=subprocess.STDOUT, env=env)
        self.qmp = QMP(self.qmp_path)
        self.serial = Serial(self.serial_path, self.dir / "serial.log")

    def running(self) -> bool:
        return self.proc.poll() is None

    def wait_exit(self, timeout: float) -> int:
        try:
            return self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            raise TestFailure(f"{self.name}: VM did not power off within {timeout:.0f}s")

    def kill(self):
        if self.running():
            try:
                self.qmp.cmd("quit")
            except Exception:
                pass
            try:
                self.proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.qmp.close()
        self.serial.close()
        self.stderr.close()


def unique_colors(png: Path) -> int:
    """Rough check that a screenshot shows a real graphical desktop."""
    from PIL import Image

    with Image.open(png) as img:
        small = img.convert("RGB").resize((320, 200))
        return len(set(small.getdata()))


def sha256(path: Path) -> str:
    out = subprocess.run(["sha256sum", str(path)], check=True, capture_output=True, text=True)
    return out.stdout.split()[0]


def env_flag(name: str, default: str = "1") -> bool:
    return os.environ.get(name, default) not in ("0", "false", "no", "")
