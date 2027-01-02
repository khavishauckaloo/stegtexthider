# Changelog

## 0.3.4

- The web page has the full amethyst style: a tinted background, gradient
  buttons and a glow.
- A new icon for the browser tab, the page header and the Android app.

## 0.3.3

- The web page uses amethyst colours.
- An Android app and a `.deb` package for Ubuntu and Debian on the release page.

## 0.3.2

- The web page asks for the password twice when hiding a message. It needs at
  least 8 characters, with a digit, an uppercase letter and a lowercase letter.
- Clearer messages on the web page, in green and red.
- On the Check tab, Backspace now removes hidden characters.
- Tested on Linux and Windows. macOS is no longer tested.

## 0.3.1

- The web page's browser tab now shows a terminal symbol. The app icon was
  removed, as this is mainly a command line tool.

## 0.3.0

- **Fixed:** messages could not be read back when the cover text contained
  joined emoji, Persian text or other invisible characters.
- **Fixed:** hidden characters could split emoji and other joined letters.
  They now go only after spaces or at the end.
- **New hidden format.** Version 0.3.0 opens messages made by 0.2.x, but 0.2.x
  cannot open new ones.
- PBKDF2 rounds raised from 390,000 to 600,000 for new messages.
- Cover text that already contains U+2061 to U+2064 is now refused.
- Added the `scan` command, `scan_text()` and `clean_text()`.
- Web page: new design, plain English, and protection against requests from
  other web sites.
- Clearer error messages; `--port 0` now works.
- Python 3.8 is no longer supported.
- Added tests, GitHub Actions, ARCHITECTURE.md and SECURITY.md.

## 0.2.0

**Breaking change:** stego text produced by 0.1.0 cannot be decoded by
0.2.0, and vice versa. The internal character set and cipher both
changed. Re-encode anything you need with the new version.

- **Fixed a real platform-compatibility bug**: 0.1.0 used U+200B (ZERO
  WIDTH SPACE) as one of its two bit-encoding characters. U+200B is
  known to be stripped by Gmail, which would have silently corrupted
  hidden payloads sent through it. Switched to a character set that
  avoids known-problematic characters (U+200C, U+2060, U+200D, U+2062).
- **Upgraded encryption from AES-128-CBC+HMAC (via Fernet) to
  AES-256-GCM**: a 256-bit key (matching/exceeding comparable tools)
  in an authenticated-encryption mode, so integrity checking is always
  part of the primitive itself rather than a separate step.
- **Added a local web UI**: `stegtexthider --web-ui` launches a
  dependency-free, browser-based interface (dark "hacker terminal"
  theme) exposing the same encode / decode / check-for-hidden-data
  functionality as the CLI and library, with clipboard and file-upload
  support handled client-side in the browser.
- Added `--host`, `--port`, and `--no-browser` options for the web UI.

## 0.1.0

Initial release: compression (zlib) + encryption (PBKDF2 + Fernet) +
invisible-Unicode-character text steganography, as a Python library and
CLI, with optional clipboard support and `STEGTEXTHIDER_PASSWORD`
environment variable support.
