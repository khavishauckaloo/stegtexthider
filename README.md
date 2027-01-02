<h1 align="center">stegtexthider</h1>

<p align="center"><i>Hide a secret message inside ordinary text.</i></p>

<p align="center">
  <a href="https://github.com/khavishauckaloo/stegtexthider/actions/workflows/tests.yml"><img src="https://github.com/khavishauckaloo/stegtexthider/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="https://pypi.org/project/stegtexthider/"><img src="https://img.shields.io/pypi/v/stegtexthider?color=8b2fd0" alt="PyPI"></a>
  <a href="https://github.com/khavishauckaloo/stegtexthider/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-8b2fd0" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/python-3.9%2B-8b2fd0" alt="Python 3.9+">
</p>

You write something normal, like *"See you at lunch tomorrow."* Your secret travels inside it, using characters that do not show on screen. A password locks the secret, so only someone with the password can read it.

<p align="center">
  <img src="https://raw.githubusercontent.com/khavishauckaloo/stegtexthider/main/.github/app/hide.png" alt="The Hide screen">
</p>

## Why I built this

I liked the spy-movie idea of hiding a message in plain sight. Not in a locked box or a strange code, but inside a boring sentence that anyone can read and nobody thinks twice about.

So I built it. "See you at lunch tomorrow" can really mean something else, and your eyes will never catch the difference. The password is there for anyone who looks closer with more than their eyes.

## Get started

Works on Linux and Windows. It may also run on macOS, but I do not test it there.

You need [Python](https://www.python.org/downloads/) 3.9 or newer. Open a terminal and run:

```bash
pip install stegtexthider
stegtexthider --web-ui
```

A page opens in your web browser. It runs on your own computer, and nothing is sent online. To stop it, press `Ctrl+C` in the terminal.

### On Ubuntu or Debian

Download [stegtexthider_all.deb](https://github.com/khavishauckaloo/stegtexthider/releases/latest/download/stegtexthider_all.deb), then:

```bash
sudo apt install ./stegtexthider_all.deb
stegtexthider --web-ui
```

### On Android

Download [stegtexthider.apk](https://github.com/khavishauckaloo/stegtexthider/releases/latest/download/stegtexthider.apk), open it and allow the install. It needs Android 8 or newer, works without an internet connection, and opens messages made on a computer.

## How to use it

### 1. Hide a message

1. Open the **Hide** tab.
2. Type some normal text. This is what people will see.
3. Type your secret message.
4. Choose a password and type it again to confirm. It needs at least 8 characters, with a digit, an uppercase letter and a lowercase letter.
5. Press **Hide message**, then **Download file**.

### 2. Send it

**Attach the file. Do not copy and paste the text into a chat or post.** Many apps remove hidden characters from typed or pasted text. Share the password a different way, for example in person.

### 3. Read a message

Open the **Reveal** tab, upload the file, type the password and press **Reveal message**.

<p align="center">
  <img src="https://raw.githubusercontent.com/khavishauckaloo/stegtexthider/main/.github/app/reveal.png" alt="The Reveal screen">
</p>

### 4. Check a text

The **Check** tab tells you if something is hidden in a text. You do not need the password, and it does not show the message.

<p align="center">
  <img src="https://raw.githubusercontent.com/khavishauckaloo/stegtexthider/main/.github/app/check.png" alt="The Check screen">
</p>

## How it works

```text
your secret  ->  make it smaller  ->  lock it with     ->  turn it into         ->  tuck it between the
                 (compress)           your password        invisible characters     letters of your text
```

1. **Smaller.** The message is compressed with zlib. Long text shrinks well. Very short text may not.
2. **Locked.** It is encrypted with AES-256-GCM. The key comes from your password using PBKDF2-HMAC-SHA256 (600,000 rounds).
3. **Invisible.** Every two bits become one of four characters with no width (U+2061 to U+2064).
4. **Tucked in.** Those characters sit after the spaces in your text, so words, emoji and accents stay whole.

Messages made with version 0.2 still open. Version 0.2 cannot open new messages.

Reading a message does the same steps backwards. A wrong password, or a changed file, shows an error instead of a broken message.

## Good to know

- **The message is locked, but not undetectable.** Anyone who looks for invisible characters can find that something is there.
- **Forgot the password?** The message cannot be recovered. Use a long password.
- **Some apps remove the hidden characters.** Test with a harmless message first.
- **One message per text.** Text that already holds a hidden message is refused.
- Read more in [SECURITY.md](https://github.com/khavishauckaloo/stegtexthider/blob/main/SECURITY.md).

## For the terminal

```bash
stegtexthider encode -c "See you at lunch tomorrow." -m "The key is under the pot." -o message.txt
stegtexthider decode -i message.txt
```

Set your password first in the `STEGTEXTHIDER_PASSWORD` environment variable, or add `-p "your password"`. The variable is safer, because `-p` can stay in your terminal history.

To use the clipboard instead of a file, install `pip install "stegtexthider[clipboard]"` and add `--clip`. Run `stegtexthider --help` to see every option.

## Find invisible characters

Hidden characters can also carry instructions aimed at AI tools, or make code read differently from how it runs. You can check any file or folder:

```bash
stegtexthider scan docs/
stegtexthider scan notes.txt --clean -o notes-clean.txt
```

`scan` exits with 0 when nothing is found, 1 when something is found and 2 on an error, so you can use it in scripts. Characters that emoji, Persian and similar text need are left alone. It looks for invisible characters only, not every possible trick.

## For Python developers

```python
from stegtexthider import encode_message, decode_message, has_hidden_data

text = encode_message("See you at lunch tomorrow.", "the real secret", "my-password")
has_hidden_data(text)                 # True
decode_message(text, "my-password")   # 'the real secret'
```

| Function | What it does | Errors |
|---|---|---|
| `encode_message(cover, message, password)` | Returns the cover text with the secret inside | `TypeError`, `ValueError` (empty message or password, or a cover that already holds hidden characters) |
| `decode_message(stego_text, password)` | Returns the secret | `NoHiddenDataError`, `WrongPasswordError`, `TypeError` |
| `has_hidden_data(stego_text)` | `True` if something is hidden | `TypeError` |
| `scan_text(text)` | Lists invisible characters, with line and column | `TypeError` |
| `clean_text(text)` | Returns the text without them | `TypeError` |

See [`examples/integration_python.py`](https://github.com/khavishauckaloo/stegtexthider/blob/main/examples/integration_python.py) for a full example.

## Test that it works

Anyone can run the tests. In a terminal:

```bash
git clone https://github.com/khavishauckaloo/stegtexthider.git
cd stegtexthider
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

`passed` at the end means everything checked is working. To also click through the web page in a real browser:

```bash
pip install -e ".[browser]"
playwright install chromium
pytest
```

Without this step the browser tests show as `skipped`.

| Test file | What it checks |
|---|---|
| [`test_core.py`](https://github.com/khavishauckaloo/stegtexthider/blob/main/tests/test_core.py) | Hiding and revealing, wrong passwords, empty input |
| [`test_format.py`](https://github.com/khavishauckaloo/stegtexthider/blob/main/tests/test_format.py) | Emoji, Persian, accents, damaged or changed text, messages from version 0.2 |
| [`test_properties.py`](https://github.com/khavishauckaloo/stegtexthider/blob/main/tests/test_properties.py) | Random input generated by Hypothesis |
| [`test_scan.py`](https://github.com/khavishauckaloo/stegtexthider/blob/main/tests/test_scan.py) | Finding and removing invisible characters |
| [`test_cli.py`](https://github.com/khavishauckaloo/stegtexthider/blob/main/tests/test_cli.py) | Every terminal command and its error messages |
| [`test_webui.py`](https://github.com/khavishauckaloo/stegtexthider/blob/main/tests/test_webui.py) | The local web server, including refusing other web sites |
| [`test_browser.py`](https://github.com/khavishauckaloo/stegtexthider/blob/main/tests/test_browser.py) | Buttons, download, upload and phone-sized screens |

GitHub runs them on Linux and Windows with Python 3.9 to 3.14 for every code change. macOS is not tested.

**Not covered:** whether a particular chat or email app keeps the hidden characters. To test one, send yourself a harmless message both as an attached file and as pasted text, then try to reveal each.

## How it is built

See [ARCHITECTURE.md](https://github.com/khavishauckaloo/stegtexthider/blob/main/ARCHITECTURE.md).

## License

[MIT](https://github.com/khavishauckaloo/stegtexthider/blob/main/LICENSE) © 2026 Khavish Auckaloo.
