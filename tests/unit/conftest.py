"""Unit tests for the ajar Python package (system_files/usr/lib/ajar/python).

Each test gets its own empty $HOME, and the ajar modules are reloaded so their
module-level paths (HOME, CONF_DIR, ...) point into it.  Nothing outside the
temporary folder is read or written.

Run with:  pytest tests/unit
"""
import importlib
import os
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "system_files/usr/lib/ajar/python"))


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "home" / "tester"
    h.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(h))
    monkeypatch.delenv("RESTIC_PASSWORD", raising=False)
    monkeypatch.delenv("RESTIC_PASSWORD_FILE", raising=False)
    monkeypatch.delenv("RESTIC_REPOSITORY", raising=False)
    return h


@pytest.fixture
def load(home):
    """load("backup") -> the ajar.backup module, reloaded for the test's $HOME."""
    def _load(name):
        return importlib.reload(importlib.import_module("ajar." + name))
    return _load


def restic_ok():
    """restic 0.17 or newer (needed for --insecure-no-password)."""
    exe = shutil.which("restic")
    if not exe:
        return False
    out = subprocess.run([exe, "version"], capture_output=True, text=True).stdout.split()
    try:
        major, minor = (int(x) for x in out[1].split(".")[:2])
    except (IndexError, ValueError):
        return False
    return (major, minor) >= (0, 17)


needs_restic = pytest.mark.skipif(not restic_ok(), reason="restic 0.17 or newer is not installed")
