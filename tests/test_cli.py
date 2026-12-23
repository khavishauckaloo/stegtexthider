"""Command line tests. main() is called directly; a few run a real process."""

import subprocess
import sys
import types
from pathlib import Path

import pytest

from stegtexthider import __version__, decode_message, encode_message
from stegtexthider.cli import main

ROOT = Path(__file__).resolve().parent.parent


def run(monkeypatch, capsys, *args):
    """Run the command and return (exit status, stdout, stderr)."""
    monkeypatch.setattr(sys, "argv", ["stegtexthider", *map(str, args)])
    try:
        main()
        status = 0
    except SystemExit as exc:
        status = exc.code or 0
    out, err = capsys.readouterr()
    return status, out, err


@pytest.fixture
def cli(monkeypatch, capsys):
    monkeypatch.delenv("STEGTEXTHIDER_PASSWORD", raising=False)
    return lambda *args: run(monkeypatch, capsys, *args)


@pytest.fixture
def clipboard(monkeypatch):
    board = types.ModuleType("pyperclip")
    board.value = ""
    board.copy = lambda text: setattr(board, "value", text)
    board.paste = lambda: board.value
    monkeypatch.setitem(sys.modules, "pyperclip", board)
    return board


def test_encode_then_decode(cli, tmp_path):
    out = tmp_path / "m.txt"
    assert cli("encode", "-c", "a b c", "-m", "secret", "-p", "pw", "-o", out)[0] == 0
    status, stdout, _ = cli("decode", "-i", out, "-p", "pw")
    assert (status, stdout) == (0, "secret\n")


def test_line_endings_are_kept(cli, tmp_path):
    out = tmp_path / "m.txt"
    cli("encode", "-c", "a\nb", "-m", "secret", "-p", "pw", "-o", out)
    assert b"\r\n" not in out.read_bytes()


def test_password_from_environment(cli, monkeypatch, tmp_path):
    monkeypatch.setenv("STEGTEXTHIDER_PASSWORD", "env-pw")
    out = tmp_path / "m.txt"
    assert cli("encode", "-m", "secret", "-o", out)[0] == 0
    assert decode_message(out.read_text(encoding="utf-8"), "env-pw") == "secret"


def test_clipboard(cli, clipboard):
    assert cli("encode", "-m", "secret", "-p", "pw", "--clip")[0] == 0
    assert cli("decode", "--clip", "-p", "pw")[1] == "secret\n"


def test_clipboard_failure(cli, clipboard):
    def broken(*_):
        raise RuntimeError("no display")
    clipboard.copy = clipboard.paste = broken
    for args in (("encode", "-m", "s"), ("decode",)):
        status, _, err = cli(*args, "--clip", "-p", "pw")
        assert status == 1 and "clipboard" in err


def test_clipboard_not_installed(cli, monkeypatch):
    monkeypatch.setitem(sys.modules, "pyperclip", None)
    status, _, err = cli("decode", "--clip", "-p", "pw")
    assert status == 1 and "pyperclip" in err


@pytest.mark.parametrize("args,status,words", [
    (("encode", "-m", "s", "-o", "x"), 2, "no password"),
    (("encode", "-m", "", "-p", "p", "-o", "x"), 1, "must not be empty"),
    (("decode", "-i", "missing.txt", "-p", "p"), 1, "cannot read"),
    (("encode", "-m", "s", "-p", "p", "-o", "no/such/dir/x"), 1, "cannot write"),
    (("scan", "missing.txt"), 2, "cannot read"),
    (("scan", "x", "--clean"), 2, "go together"),
    (("scan", "a", "b", "--clean", "-o", "c"), 2, "one file"),
    (("--web-ui", "--port", "99999"), 1, "could not start"),
])
def test_errors_are_friendly(cli, tmp_path, monkeypatch, args, status, words):
    monkeypatch.chdir(tmp_path)
    got, _, err = cli(*args)
    assert got == status and words in err and "Traceback" not in err


def test_decode_errors(cli, tmp_path):
    plain = tmp_path / "plain.txt"
    plain.write_text("nothing here", encoding="utf-8")
    assert "No hidden data" in cli("decode", "-i", plain, "-p", "p")[2]
    stego = tmp_path / "s.txt"
    stego.write_bytes(encode_message("a", "s", "right").encode("utf-8"))
    assert "wrong password" in cli("decode", "-i", stego, "-p", "bad")[2]
    binary = tmp_path / "b.bin"
    binary.write_bytes(b"\xff\xfe\x00")
    assert "not a UTF-8" in cli("decode", "-i", binary, "-p", "p")[2]


def test_scan_file_and_folder(cli, tmp_path):
    (tmp_path / "clean.txt").write_text("fine", encoding="utf-8")
    (tmp_path / "image.bin").write_bytes(b"\xff\x00")
    assert cli("scan", tmp_path)[0] == 0
    (tmp_path / "bad.txt").write_text("a\u200bb\u200b", encoding="utf-8")
    status, out, _ = cli("scan", tmp_path, "--limit", "1")
    assert status == 1
    assert "bad.txt:1:2: U+200B" in out and "1 more" in out
    assert cli("scan", tmp_path / "image.bin")[0] == 2


def test_scan_clean(cli, tmp_path):
    source, target = tmp_path / "in.txt", tmp_path / "out.txt"
    source.write_bytes("a\u200bb\r\n".encode("utf-8"))
    assert cli("scan", source, "--clean", "-o", target)[0] == 0
    assert target.read_bytes() == b"ab\r\n"


def test_no_command_shows_help(cli):
    status, out, _ = cli()
    assert status == 1 and "usage:" in out


def test_version(cli):
    assert cli("--version")[1].strip() == f"stegtexthider {__version__}"


@pytest.mark.parametrize("command", [
    [str(ROOT / "stegtexthider.py")],
    ["-m", "stegtexthider"],
])
def test_real_process(command, tmp_path):
    result = subprocess.run([sys.executable, *command, "--help"], cwd=tmp_path,
                            capture_output=True, text=True, env=_env())
    assert result.returncode == 0 and "scan" in result.stdout


def test_example_script_runs(tmp_path):
    example = ROOT / "examples" / "integration_python.py"
    result = subprocess.run([sys.executable, str(example)], cwd=tmp_path,
                            capture_output=True, env=_env())
    assert result.returncode == 0, result.stderr


def _env():
    import os

    import stegtexthider
    source = str(Path(stegtexthider.__file__).resolve().parent.parent)
    return {**os.environ, "PYTHONPATH": source, "PYTHONUTF8": "1"}
