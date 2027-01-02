"""AJAR-02 (and the Exec round trip it must not break): nothing an imported
app supplies can add or change keys in the .desktop file Ajar writes."""
import random
import string

import pytest

EVIL = [
    "Nice App\nExec=sh -c 'touch /tmp/pwned'",
    "Nice App\rExec=evil",
    "Nice App\r\nExec=evil\nTerminal=true",
    "Nice\x00App\x1b[31m\x7f",
    "Nice App\x85Exec=evil\u2028Icon=evil\u2029",
    "\nExec=evil",
    "Back\\slash\\nExec=evil",
]


def keys(path):
    """Every key=value line in the file, read strictly line by line."""
    out = []
    with open(path, newline="") as f:
        text = f.read()
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if "=" in line and not line.startswith(("#", "[")):
            out.append(line.split("=", 1)[0])
    return out


@pytest.fixture
def common(load, monkeypatch):
    c = load("common")
    monkeypatch.setattr(c, "refresh_menu", lambda: None)
    return c


@pytest.mark.parametrize("bad", EVIL)
def test_free_text_values_cannot_add_keys(common, bad):
    path = common.write_menu_entry("x", bad, ["/opt/app/run"], icon=bad, comment=bad,
                                   categories=bad, extra={"GenericName": bad, "X-AppImage-Path": bad})
    ks = keys(path)
    assert ks.count("Exec") == 1
    assert sorted(ks) == sorted(["Type", "Name", "Exec", "Categories", "X-Ajar-Installed",
                                 "Icon", "Comment", "GenericName", "X-AppImage-Path"])
    d = common.read_desktop(path)
    assert d["Exec"] == "/opt/app/run"
    assert "Terminal" not in d


def test_bad_extra_key_is_refused(common):
    with pytest.raises(ValueError):
        common.write_menu_entry("x", "App", ["/bin/true"], extra={"X-Foo\nExec": "evil"})


def test_fuzz_values(common):
    rnd = random.Random(2027)
    alphabet = string.printable + "\x00\x01\x1b\x7f\x85\u2028\u2029äß日本"
    for i in range(2000):
        name = "".join(rnd.choice(alphabet) for _ in range(rnd.randint(0, 40)))
        path = common.write_menu_entry("f", name, ["/bin/app", name], comment=name)
        ks = keys(path)
        want = ["Type", "Name", "Exec", "Categories", "X-Ajar-Installed"] + (["Comment"] if name else [])
        assert sorted(ks) == sorted(want), repr(name)
        assert common.split_exec(common.read_desktop(path)["Exec"]) == ["/bin/app", name]


def test_fuzz_exec_round_trip(common):
    """The Exec quoting keeps every argument intact, newlines included, and the
    written Exec stays on one line."""
    rnd = random.Random(7)
    alphabet = string.ascii_letters + string.digits + " \"'`$\\\t\n\r;&|<>()[]{}*?~#=.,:/-_@+!"
    for i in range(5000):
        args = ["".join(rnd.choice(alphabet) for _ in range(rnd.randint(0, 12)))
                for _ in range(rnd.randint(1, 4))]
        line = common.exec_line(args)
        assert "\n" not in line and "\r" not in line, repr(args)
        assert common.tokenize_exec(line) == args, repr(args)


# ---- AJAR-10: a literal % in a command is written as %% ---------------------

def test_percent_is_doubled(common):
    line = common.exec_line(["/opt/100%/app", "--zoom=50%", "%f"])
    assert "%f" not in line.replace("%%", "")      # no field code left for the launcher
    assert line.count("%%") == 3
    assert common.split_exec(line) == ["/opt/100%/app", "--zoom=50%", "%f"]


def test_percent_round_trip_through_file(common, tmp_path):
    path = common.write_menu_entry("p", "App", ["/opt/100% sure/app", "%U"])
    value = common.read_desktop(path)["Exec"]
    assert common.split_exec(value) == ["/opt/100% sure/app", "%U"]
    assert common.exec_with_file(value, "/tmp/a b") == ["/opt/100% sure/app", "%U", "/tmp/a b"]


def test_fuzz_exec_round_trip_with_percent(common):
    rnd = random.Random(10)
    alphabet = string.ascii_letters + " \"'`$\\\n%fFuU;"
    for i in range(5000):
        args = ["".join(rnd.choice(alphabet) for _ in range(rnd.randint(1, 10)))
                for _ in range(rnd.randint(1, 4))]
        line = common.exec_line(args)
        assert common.split_exec(line) == args, repr(args)
        # what the launcher sees: every % is part of a %% pair
        assert "%" not in common._unescape_string(line).replace("%%", ""), repr(args)
