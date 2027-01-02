# Architecture

stegtexthider is one Python package with a small core and three ways to use it.

```mermaid
flowchart TD
    CLI["cli.py<br/>terminal commands"] --> CORE
    WEB["webui.py<br/>local web page"] --> CORE
    LIB["your Python code"] --> CORE
    CLI --> SCAN
    WEB --> SCAN
    CORE["core.py<br/>compress, encrypt, hide"]
    SCAN["scan.py<br/>find and remove invisible characters"]
    CORE --> CRYPTO["cryptography library"]
```

## Built with

| Part | Choice |
|---|---|
| Language | Python 3.9+ |
| Encryption | AES-256-GCM and PBKDF2-HMAC-SHA256, from `cryptography` |
| Compression | `zlib` (standard library) |
| Terminal | `argparse` (standard library) |
| Web page | `http.server` (standard library), plain HTML, CSS and JavaScript |
| Clipboard | `pyperclip` (optional) |
| Tests | pytest, Hypothesis, Playwright |
| Automation | GitHub Actions, PyPI Trusted Publishing |

## Hiding a message

```mermaid
flowchart LR
    M[message] --> Z[zlib] --> E[AES-256-GCM] --> B[2 bits per character] --> T[placed in cover text]
    P[password + random salt] --> K[PBKDF2, 600000 rounds] --> E
```

### Format 2

| Field | Bytes | Purpose |
|---|---|---|
| Marker `SH 0x02` | 3 | Identifies the format. Authenticated by AES-GCM |
| Salt | 16 | New for every message |
| Nonce | 12 | New for every message |
| Ciphertext and tag | compressed length + 16 | The secret, protected against changes |

Each byte becomes four characters, two bits each:

| Bits | Character |
|---|---|
| 00 | U+2061 function application |
| 01 | U+2062 invisible times |
| 10 | U+2063 invisible separator |
| 11 | U+2064 invisible plus |

## Decisions

**A separate set of characters.** Version 0.2 used characters that emoji and
Persian also use, so cover text could corrupt the message. The four characters
above are rare in normal text, and a cover that has one is refused.

**Placement after spaces.** Putting a character inside an emoji or between
joined letters changes how they look. With no space, everything goes at the end.

**Old messages.** If no format 2 marker is found, the version 0.2 reader is
tried. It only reads.

**Files keep their bytes.** Line endings are not converted, on any system.

## Web page

The server listens on `127.0.0.1` by default. It serves one page and three JSON
endpoints (`/api/encode`, `/api/decode`, `/api/check`). It refuses unfamiliar
`Host` names, other content types and requests over 5 MB, and it stores nothing.

## Release

Pushing a `v*` tag runs `.github/workflows/release.yml`: all tests, then the
build, then publishing to PyPI.

## Packages

`packaging/build-deb.sh` builds the `.deb` from `src/`.

The Android app in `android/` shows the same page as the web UI (`android/build.sh` takes it from `webui.py`). The page talks to `Stego.java`, a Java copy of the format in `core.py` and `scan.py`, instead of a local server. `android/test.sh` checks that each side opens the other's messages.
