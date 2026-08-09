#!/usr/bin/env python3
"""
Example: calling stegtexthider directly as a Python library from another
tool. This is the recommended way to use this package.

Run this file directly to see it in action:
    python examples/integration_python.py
"""

from typing import Optional

from stegtexthider import (
    encode_message,
    decode_message,
    has_hidden_data,
    WrongPasswordError,
)


def my_tool_hide_secret(cover_text: str, secret: str, password: str) -> str:
    """
    Pretend this function lives inside some other application — e.g. a
    chat app, a note-taking tool, a CI pipeline step, etc. — and it wants
    to hand off the "hide a secret in text" work to stegtexthider.
    """
    return encode_message(cover_text, secret, password)


def my_tool_reveal_secret(stego_text: str, password: str) -> Optional[str]:
    """
    Pretend this is a function inside another application that receives
    arbitrary text (e.g. a message posted by a user) and wants to check
    whether it contains a hidden payload for this app, decoding it if so.
    """
    if not has_hidden_data(stego_text):
        return None  # nothing hidden here; treat as an ordinary message

    try:
        return decode_message(stego_text, password)
    except WrongPasswordError:
        # Hidden data exists but this password can't open it — e.g. it
        # might belong to a different user/context.
        return None


if __name__ == "__main__":
    cover = "Just checking in about tomorrow's schedule."
    secret = "The launch code is 4471."
    password = "integration-demo-password"

    print("Encoding a secret using the library API...")
    stego_text = my_tool_hide_secret(cover, secret, password)
    print("Stego text produced (looks identical to the cover text when displayed).")

    print("\nAnother part of the app receives this text later and checks it...")
    revealed = my_tool_reveal_secret(stego_text, password)
    print(f"Revealed message: {revealed!r}")

    print("\nSame text, but with the wrong password...")
    revealed_wrong = my_tool_reveal_secret(stego_text, "not-the-right-password")
    print(f"Result with wrong password: {revealed_wrong!r}")

    print("\nOrdinary text with no hidden payload at all...")
    revealed_none = my_tool_reveal_secret("Nothing hidden in this sentence.", password)
    print(f"Result on plain text: {revealed_none!r}")
