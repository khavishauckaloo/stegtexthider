"""
stegtexthider.cli
==================

Thin command-line wrapper around stegtexthider's library functions, for
quick manual/terminal use. The library API (encode_message / decode_message
/ has_hidden_data) is the primary way to use this package — see the
README for import-based usage.

The stego text (which contains invisible Unicode characters) is never
printed to the terminal and never accepted as a pasted command-line
argument, because terminals/shells can silently mangle or strip invisible
characters. Instead, it always goes through one of:
  - a file (-o / -i), or
  - the system clipboard (--clip), if the optional `pyperclip` dependency
    is installed.

Password can be supplied with -p/--password, or via the
STEGTEXTHIDER_PASSWORD environment variable (useful for scripting /
avoiding passwords in shell history).
"""

import argparse
import os
import sys

from .core import (
    encode_message,
    decode_message,
    StegoError,
    NoHiddenDataError,
    WrongPasswordError,
)

ENV_PASSWORD_VAR = "STEGTEXTHIDER_PASSWORD"


def _get_password(args) -> str:
    if args.password:
        return args.password
    env_password = os.environ.get(ENV_PASSWORD_VAR)
    if env_password:
        return env_password
    print(
        f"Error: no password given. Use -p/--password, or set the "
        f"{ENV_PASSWORD_VAR} environment variable.",
        file=sys.stderr,
    )
    sys.exit(2)


def _get_clipboard_module():
    try:
        import pyperclip
        return pyperclip
    except ImportError:
        print(
            "Error: clipboard support requires the optional 'pyperclip' "
            "dependency. Install it with:\n"
            "    pip install stegtexthider[clipboard]\n"
            "or:\n"
            "    pip install pyperclip",
            file=sys.stderr,
        )
        sys.exit(1)


def _cmd_encode(args):
    password = _get_password(args)

    try:
        stego_text = encode_message(args.cover or "", args.message, password)
    except (StegoError, ValueError, TypeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    if args.clip:
        pyperclip = _get_clipboard_module()
        try:
            pyperclip.copy(stego_text)
        except Exception as exc:
            print(f"Error: could not access the system clipboard ({exc}). "
                  f"Try again with -o/--output to write to a file instead.",
                  file=sys.stderr)
            sys.exit(1)
        print("Done. The secret text has been hidden and copied to your clipboard.")
        print("Recommended: if you're sending this to someone else or posting it "
              "anywhere, save it to a file (-o) and share/upload that file instead "
              "of pasting the clipboard contents — pasting into a chat/post box "
              "risks the platform silently stripping the invisible characters.")
    else:
        with open(args.output, 'w', encoding='utf-8') as fh:
            fh.write(stego_text)
        print(f"Done. The secret text has been hidden and saved to: {args.output}")
        print("Recommended: share/upload this file directly (e.g. as an email or "
              "chat attachment) rather than pasting its contents into a message "
              "box or post — pasting risks the platform silently stripping the "
              "invisible characters that carry the hidden message.")


def _cmd_decode(args):
    password = _get_password(args)

    if args.clip:
        pyperclip = _get_clipboard_module()
        try:
            stego_text = pyperclip.paste()
        except Exception as exc:
            print(f"Error: could not access the system clipboard ({exc}). "
                  f"Try again with -i/--input to read from a file instead.",
                  file=sys.stderr)
            sys.exit(1)
    else:
        with open(args.input, 'r', encoding='utf-8') as fh:
            stego_text = fh.read()

    try:
        message = decode_message(stego_text, password)
    except NoHiddenDataError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    except WrongPasswordError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(message)


def _cmd_webui(args):
    from .webui import run_server, DEFAULT_HOST, DEFAULT_PORT
    run_server(
        host=args.host or DEFAULT_HOST,
        port=args.port or DEFAULT_PORT,
        open_browser=not args.no_browser,
    )


def build_parser():
    parser = argparse.ArgumentParser(
        prog="stegtexthider",
        description=(
            "Hide an encrypted message inside cover text using invisible "
            "Unicode characters (text steganography + password-based "
            "encryption + compression). For use in other Python code, "
            "import encode_message() / decode_message() directly instead "
            "of using this CLI."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
EXAMPLES
--------
Encode, saving the stego text to a file:
    stegtexthider encode -c "The weather is lovely today." \\
        -m "meet at the old bridge, midnight" -p "correcthorse" -o stego.txt

Encode, copying the stego text straight to the clipboard instead of a file
(requires: pip install stegtexthider[clipboard]):
    stegtexthider encode -c "The weather is lovely today." \\
        -m "meet at the old bridge, midnight" -p "correcthorse" --clip

Decode from a file:
    stegtexthider decode -i stego.txt -p "correcthorse"

Decode from the clipboard:
    stegtexthider decode --clip -p "correcthorse"

Skip -p by setting a password via environment variable (handy for scripts):
    export {ENV_PASSWORD_VAR}="correcthorse"
    stegtexthider decode -i stego.txt

Launch the local web UI (opens your browser automatically):
    stegtexthider --web-ui
    stegtexthider --web-ui --port 9000
""",
    )
    parser.add_argument(
        '--web-ui', action='store_true',
        help="Launch a local web UI in your browser with all the same "
             "encode/decode/check functionality as this CLI. Binds to "
             "127.0.0.1 by default (not reachable from other devices). "
             "No subcommand is needed when using this flag."
    )
    parser.add_argument(
        '--port', type=int, metavar='PORT',
        help="Port for --web-ui to listen on (default: 8765)."
    )
    parser.add_argument(
        '--host', metavar='HOST',
        help="Host/interface for --web-ui to bind to (default: 127.0.0.1, "
             "i.e. localhost only). Only change this if you understand "
             "the exposure — this page handles secrets and passwords."
    )
    parser.add_argument(
        '--no-browser', action='store_true',
        help="With --web-ui, don't automatically open a browser tab; just "
             "start the server and print the URL."
    )

    sub = parser.add_subparsers(dest='mode', required=False)

    # ---------------------- encode subcommand ----------------------
    enc = sub.add_parser(
        'encode',
        help='Hide a secret message inside cover text.',
        description='Compress, encrypt, and hide a secret message inside '
                    'cover text using invisible Unicode characters. The '
                    'result goes to a file or the clipboard — never '
                    'printed to the terminal.',
    )
    enc.add_argument(
        '-c', '--cover', metavar='TEXT',
        help="The visible cover/carrier text that the secret will be hidden "
             "inside. This is the text a third party will actually see. "
             "May be omitted (or passed as an empty string) if you don't "
             "need a visible carrier — the tool will still work, producing "
             "output that is invisible when displayed."
    )
    enc.add_argument(
        '-m', '--message', required=True, metavar='TEXT',
        help="The secret plaintext message to hide."
    )
    enc.add_argument(
        '-p', '--password', metavar='PASSWORD',
        help=f"The password used to encrypt the message before hiding it. "
             f"Case-sensitive. The exact same password must be supplied "
             f"again at decode time, or decoding will fail. If omitted, "
             f"the {ENV_PASSWORD_VAR} environment variable is used instead."
    )
    out_group = enc.add_mutually_exclusive_group(required=True)
    out_group.add_argument(
        '-o', '--output', metavar='PATH',
        help="File path to write the resulting stego text to. The stego "
             "text is written to this file — it is never printed to the "
             "screen. Open the file afterwards to copy its full contents "
             "wherever you need it. Mutually exclusive with --clip."
    )
    out_group.add_argument(
        '--clip', action='store_true',
        help="Copy the resulting stego text directly to the system "
             "clipboard instead of writing it to a file. Requires the "
             "optional 'pyperclip' dependency (pip install "
             "stegtexthider[clipboard]). Mutually exclusive with -o."
    )
    enc.set_defaults(func=_cmd_encode)

    # ---------------------- decode subcommand ----------------------
    dec = sub.add_parser(
        'decode',
        help='Extract and decrypt a hidden message from stego text.',
        description='Extract an invisible hidden payload from stego text '
                    '(read from a file or the clipboard) and decrypt/'
                    'decompress it using the supplied password. The '
                    'decrypted message is printed to the terminal — that '
                    'is plain text with no invisible characters, so it is '
                    'safe to display.',
    )
    in_group = dec.add_mutually_exclusive_group(required=True)
    in_group.add_argument(
        '-i', '--input', metavar='PATH',
        help="Path to a file containing the stego text to decode — e.g. "
             "the file produced by 'encode -o'. Mutually exclusive with "
             "--clip."
    )
    in_group.add_argument(
        '--clip', action='store_true',
        help="Read the stego text directly from the system clipboard "
             "instead of a file — e.g. the clipboard contents produced by "
             "'encode --clip'. Requires the optional 'pyperclip' "
             "dependency (pip install stegtexthider[clipboard]). Mutually "
             "exclusive with -i."
    )
    dec.add_argument(
        '-p', '--password', metavar='PASSWORD',
        help=f"The password to decrypt the hidden message. Must exactly "
             f"match the password used at encode time. If omitted, the "
             f"{ENV_PASSWORD_VAR} environment variable is used instead. "
             f"If it doesn't match, decoding fails cleanly with an error "
             f"— no partial or garbled message is ever shown."
    )
    dec.set_defaults(func=_cmd_decode)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.web_ui:
        _cmd_webui(args)
        return

    if not args.mode:
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == '__main__':
    main()
