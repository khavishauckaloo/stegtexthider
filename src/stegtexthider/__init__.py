"""
stegtexthider — hide password-encrypted secrets inside plain text.

Quick start:

    from stegtexthider import encode_message, decode_message

    stego_text = encode_message("Ordinary looking text.", "the real secret", "password")
    secret     = decode_message(stego_text, "password")
"""

from .core import (
    encode_message,
    decode_message,
    has_hidden_data,
    StegoError,
    NoHiddenDataError,
    WrongPasswordError,
)

__version__ = "0.2.0"

__all__ = [
    "encode_message",
    "decode_message",
    "has_hidden_data",
    "StegoError",
    "NoHiddenDataError",
    "WrongPasswordError",
    "__version__",
]
