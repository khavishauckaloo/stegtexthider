# stegtexthider

Hide a **password-encrypted** secret message inside ordinary "cover" text,
using invisible Unicode characters. Import it directly into your own
Python code, or use the bundled CLI.

```python
from stegtexthider import encode_message, decode_message

stego_text = encode_message("Ordinary looking text.", "the real secret", "my-password")
secret = decode_message(stego_text, "my-password")
```

- **Cover text** — the ordinary text a third party will actually see.
- **Message** — the secret you want to hide.
- **Password** — used to encrypt the message before hiding it. The same
  password is required to decrypt it later.

Even if someone suspects a message is hidden and manages to extract the
invisible characters, all they get is compressed, encrypted ciphertext —
useless without the correct password.

---

## Table of contents

1. [How it works](#how-it-works)
2. [Installation](#installation)
3. [Using it as a library (recommended)](#using-it-as-a-library-recommended)
   - [Function reference](#function-reference)
4. [Using the CLI](#using-the-cli)
   - [`encode` — arguments explained](#encode--arguments-explained)
   - [`decode` — arguments explained](#decode--arguments-explained)
5. [Using the local web UI](#using-the-local-web-ui)
6. [Sharing stego text safely: upload the file, don't paste the text](#sharing-stego-text-safely-upload-the-file-dont-paste-the-text)
7. [Running the tests](#running-the-tests)
8. [Security notes & limitations](#security-notes--limitations)
9. [Project structure](#project-structure)

---

## How it works

1. **Compression** — Your message is compressed with zlib before anything
   else. For typical text (prose, JSON, code, repeated structure) this
   often shrinks the payload by 70–95%, which directly reduces how many
   invisible characters need to be embedded in the cover text.
2. **Encryption** — The compressed bytes are encrypted with your password
   using PBKDF2-HMAC-SHA256 (390,000 iterations) to derive a 256-bit key,
   then **AES-256-GCM** (an authenticated encryption mode — confidentiality
   and tamper-detection are inseparable, not an optional add-on). A random
   salt and nonce are generated on every run, so encoding the same message
   with the same password twice produces different output each time.
3. **Hiding** — The encrypted bytes are converted to a bitstream. Each bit
   is represented by an invisible zero-width Unicode character, which is
   interleaved between the visible characters of your cover text,
   followed by an end marker. The character set was deliberately chosen
   to avoid U+200B (ZERO WIDTH SPACE), which is known to be stripped by
   some major platforms (e.g. Gmail) — that would silently corrupt the
   hidden payload.
4. **Result** — The output text renders identically to the cover text in
   virtually any font, editor, browser, or word processor — the invisible
   characters simply don't display. But the encrypted payload travels
   along with it.
5. **Decoding** reverses the process: invisible characters are extracted,
   decrypted with the supplied password, and decompressed. A wrong
   password fails cleanly (no garbled output, no partial leak).

---

## Installation

```bash
pip install stegtexthider
```

Optional clipboard support for the CLI (`--clip`):

```bash
pip install stegtexthider[clipboard]
```

**Prefer to run it from source instead?** Clone the repo and either run
it directly with no install (`pip install -r requirements.txt` then
`python stegtexthider.py ...`), or install it in editable mode
(`pip install -e .`) to get the `stegtexthider` command and library
imports from your own copy of the source.

---

Requires Python 3.8+. The only required dependency is
[`cryptography`](https://pypi.org/project/cryptography/); `pyperclip` is
only needed for the optional clipboard feature.

---

## Using it as a library (recommended)

This is the primary way to use the package: import the functions straight
into whatever other Python code needs to hide or reveal a secret.

```python
from stegtexthider import (
    encode_message, decode_message, has_hidden_data,
    NoHiddenDataError, WrongPasswordError,
)

# Hide a secret
stego_text = encode_message(cover="Ordinary looking text.",
                             message="the real secret",
                             password="my-password")

# stego_text now looks identical to "Ordinary looking text." when
# displayed, but carries the hidden encrypted message. Store it, send
# it, write it to a file, put it in a database field, etc.

# Later, check if some arbitrary text contains a hidden payload at all
# (without needing the password):
if has_hidden_data(stego_text):
    try:
        secret = decode_message(stego_text, "my-password")
    except WrongPasswordError:
        secret = None   # payload exists but this password can't open it
    except NoHiddenDataError:
        secret = None   # (won't happen here since has_hidden_data was True)
```

See `examples/integration_python.py` for a complete, runnable example
showing another tool's own functions calling into `stegtexthider`.

### Function reference

| Function | Returns | Raises |
|---|---|---|
| `encode_message(cover: str, message: str, password: str) -> str` | The stego text (looks like `cover`, carries the hidden compressed + encrypted `message`) | `TypeError` for wrong argument types; `ValueError` if `message` or `password` is empty |
| `decode_message(stego_text: str, password: str) -> str` | The decrypted, decompressed message | `NoHiddenDataError` if no payload is found in `stego_text`; `WrongPasswordError` if a payload is found but the password is wrong (or the data is corrupted) |
| `has_hidden_data(stego_text: str) -> bool` | Whether any payload is embedded in `stego_text` (password is not checked) | `TypeError` for wrong argument type |

**Important:** the string returned by `encode_message()` contains invisible
Unicode characters. Pass it around programmatically (write it to a file, a
clipboard, a database field, an API payload, etc.) — avoid printing it to a
terminal or retyping/pasting it by hand, since terminals and shells can
silently strip or mangle invisible characters.

---

## Using the CLI

Installing the package also installs a `stegtexthider` command.

```bash
stegtexthider --help
stegtexthider encode --help
stegtexthider decode --help
```

The stego text is always read/written via a **file** or the **clipboard**
— never printed to, or pasted from, the terminal directly — since
invisible characters are easily mangled by terminals and shells.

### `encode` — arguments explained

| Argument | Required? | Description |
|---|---|---|
| `-c`, `--cover TEXT` | No | The visible carrier text that the secret will be hidden inside. May be omitted (or passed as `""`) if you don't need a visible carrier. |
| `-m`, `--message TEXT` | **Yes** | The secret plaintext message to hide. |
| `-p`, `--password PASSWORD` | No* | The password used to encrypt the message. Case-sensitive. *If omitted, the `STEGTEXTHIDER_PASSWORD` environment variable is used instead — one of the two is required. |
| `-o`, `--output PATH` | One of `-o` / `--clip` | File path to write the resulting stego text to. |
| `--clip` | One of `-o` / `--clip` | Copy the resulting stego text directly to the system clipboard instead of a file. Requires `pip install stegtexthider[clipboard]`. |

Example:
```bash
stegtexthider encode -c "The weather is lovely today." \
    -m "meet at the old bridge, midnight" -p "correcthorse" -o stego.txt
```

Using the clipboard instead of a file:
```bash
stegtexthider encode -c "The weather is lovely today." \
    -m "meet at the old bridge, midnight" -p "correcthorse" --clip
```

Using an environment variable instead of `-p` (handy for scripts, keeps
the password out of shell history):
```bash
export STEGTEXTHIDER_PASSWORD="correcthorse"
stegtexthider encode -c "cover text" -m "secret" -o stego.txt
```

### `decode` — arguments explained

| Argument | Required? | Description |
|---|---|---|
| `-i`, `--input PATH` | One of `-i` / `--clip` | Path to a file containing the stego text to decode. |
| `--clip` | One of `-i` / `--clip` | Read the stego text directly from the system clipboard instead of a file. Requires `pip install stegtexthider[clipboard]`. |
| `-p`, `--password PASSWORD` | No* | The password to decrypt the hidden message. *If omitted, the `STEGTEXTHIDER_PASSWORD` environment variable is used instead. |

Example:
```bash
stegtexthider decode -i stego.txt -p "correcthorse"
```
Output (just the plain decoded message — safe to print, since it contains
no invisible characters):
```
meet at the old bridge, midnight
```

---

## Using the local web UI

For a point-and-click interface instead of code or the terminal:

```bash
stegtexthider --web-ui
```

This starts a local web server (pure Python standard library — no extra
dependencies) and opens a dark, terminal-styled browser page with three
tabs: **Encode**, **Decode**, and **Check** — covering exactly the same
functionality as the CLI and library:

- **Encode**: cover text (optional), secret message, password → produces
  the stego text, with buttons to copy it to your clipboard or download
  it as a `.txt` file. Both happen client-side in the browser (no file
  ever touches the server's disk).
- **Decode**: paste stego text or upload a `.txt` file, enter the
  password → reveals the decoded message, with a copy-to-clipboard
  button.
- **Check**: paste any text → reports whether it contains a hidden
  payload at all, without needing the password.

Options:

| Argument | Description |
|---|---|
| `--web-ui` | Launch the web UI. No subcommand needed alongside it. |
| `--port PORT` | Port to listen on (default: `8765`). |
| `--host HOST` | Interface to bind to (default: `127.0.0.1`, i.e. localhost-only — not reachable from other devices). Only change this if you understand the exposure, since this page handles secrets and passwords. |
| `--no-browser` | Don't automatically open a browser tab; just start the server and print the URL. |

Example with a custom port:
```bash
stegtexthider --web-ui --port 9000
```

Everything runs locally — nothing is sent anywhere outside your machine.
Press `Ctrl+C` in the terminal to stop the server.

---

## Sharing stego text safely: upload the file, don't paste the text

**Recommendation: when sending stego text to someone else (or posting it
somewhere), send/upload it as a `.txt` file rather than pasting or typing
it directly into a text box, chat window, comment field, or social media
post.**

Why this matters: the hidden payload lives entirely in invisible
zero-width Unicode characters. Many platforms run pasted or typed text
through spam-cleanup, autocorrect, or normalization filters as part of
handling a text *input field* — and stripping "unusual" invisible
characters is exactly the kind of thing those filters do (Gmail is a
documented example of a platform that strips at least one such
character). A **file attachment**, on the other hand, is normally stored
and transmitted byte-for-byte, without being run through that same
text-input sanitization pipeline — so the invisible characters are far
more likely to survive intact.

In practice:

- **Sending**: attach/upload the `.txt` file (email attachment, Slack/
  Discord file upload, shared drive link, etc.) instead of pasting the
  stego text into the message body itself.
- **Receiving**: download the file and run `decode -i <file>` (or upload
  it in the [web UI](#using-the-local-web-ui)'s Decode tab) rather than
  copy-pasting the text out of a chat window into a terminal or form
  field.
- This is also *why* the CLI and web UI are built the way they are —
  `encode` always writes to a file (or the clipboard, for same-device
  use) and `decode` always reads from a file, specifically to keep the
  stego text out of contexts (terminals, retyped text) that are most
  likely to mangle it. Uploading the resulting file when you share it
  with someone else keeps that same protection intact end-to-end.
- No steganography-in-plain-text approach can guarantee survival through
  every possible platform. If it matters, test your specific target
  platform first with a throwaway secret.

---

## Running the tests

```bash
pip install stegtexthider[dev]
pytest
```

---

## Security notes & limitations

- **This hides a message from casual observation and protects its
  contents with real encryption — it is not deniable-encryption-grade
  protection.** Sophisticated statistical or forensic analysis of
  invisible-character frequency could reveal that *something* is hidden,
  even though the content stays protected by the password.
- **Zero-width characters are sometimes stripped.** Some platforms
  (certain messaging apps, form fields, aggressive text sanitizers) may
  normalize or strip zero-width Unicode characters. Test on your target
  platform before relying on this for anything important.
- **Use a strong, unique password.** The hidden payload is only as safe
  as the password protecting it. There is no password recovery — if you
  forget the password, the hidden message cannot be recovered.
- **Very short or already-compressed secrets may not shrink**, and can
  occasionally grow by a few bytes of zlib framing overhead — compression
  helps most on typical prose/text, not on short random-looking strings.
- **Cover text length isn't a limiting factor.** If your secret message
  (after compression/encryption) needs more bits than your cover text has
  characters, the invisible characters simply keep appending past the end
  of the visible cover text.

---

## Project structure

```
stegtexthider/
├── stegtexthider.py                  # Run-without-installing entry point (source-only usage)
├── pyproject.toml                    # Packaging metadata (PEP 621)
├── LICENSE                           # MIT
├── README.md                         # This file
├── CHANGELOG.md                      # Version history
├── requirements.txt                  # Runtime dependency (for local/dev use)
├── src/
│   └── stegtexthider/
│       ├── __init__.py               # Public API exports
│       ├── core.py                   # Compression + encryption + steganography
│       ├── cli.py                    # `stegtexthider` command-line entry point
│       └── webui.py                  # Local web UI (stdlib-only HTTP server)
├── tests/
│   └── test_core.py                  # pytest test suite
└── examples/
    └── integration_python.py         # Example: importing into another tool
```
