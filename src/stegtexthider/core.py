"""
stegtexthider.core
==================

Core library functions for hiding a password-encrypted secret message
inside cover text using invisible Unicode characters.

Pipeline (encode):   message -> compress (zlib) -> encrypt (PBKDF2 + AES-256-GCM)
                              -> hide as invisible chars in cover text

Pipeline (decode):   stego text -> extract invisible chars -> decrypt
                              -> decompress -> message

Import the public functions directly:

    from stegtexthider import encode_message, decode_message, has_hidden_data
"""

import os
import zlib

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

__all__ = [
    "encode_message",
    "decode_message",
    "has_hidden_data",
    "StegoError",
    "NoHiddenDataError",
    "WrongPasswordError",
]

# --------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------

# Invisible Unicode characters used to encode bits into text. None of these
# render as visible glyphs in standard fonts/terminals/browsers.
#
# NOTE: U+200B (ZERO WIDTH SPACE) is deliberately NOT used here. It is
# known to be stripped by some major platforms (e.g. Gmail), which would
# silently corrupt the hidden payload. The characters below were chosen
# to avoid known-problematic ones.
_BIT0_CHAR = '\u200c'        # ZERO WIDTH NON-JOINER — represents bit 0
_BIT1_CHAR = '\u2060'        # WORD JOINER — represents bit 1
_END_MARKER = '\u200d\u2062'  # ZERO WIDTH JOINER + INVISIBLE TIMES => marks end of payload
_ALL_ZW_CHARS = {_BIT0_CHAR, _BIT1_CHAR, '\u200d', '\u2062'}

_SALT_SIZE = 16
_NONCE_SIZE = 12  # 96-bit nonce, the size recommended for AES-GCM
_AES_KEY_SIZE = 32  # 32 bytes = 256-bit key -> AES-256
_PBKDF2_ITERATIONS = 390_000
_ZLIB_LEVEL = 9  # maximum compression


# --------------------------------------------------------------------------
# Public exceptions (importers should catch these)
# --------------------------------------------------------------------------

class StegoError(Exception):
    """Base class for all errors raised by this module."""


class NoHiddenDataError(StegoError):
    """Raised when decode_message() finds no valid hidden payload in the text."""


class WrongPasswordError(StegoError):
    """Raised when decode_message() finds a payload but the password is wrong
    (or the payload/text was corrupted/tampered with)."""


# --------------------------------------------------------------------------
# Compression layer (internal)
# --------------------------------------------------------------------------
#
# Compressing the message before encryption shrinks the payload
# significantly for anything with repeated structure (English prose,
# JSON, code, etc.), which directly reduces how many invisible
# characters need to be embedded in the cover text. Random-looking short
# strings (e.g. already-compressed data, or very short secrets) may not
# shrink and can occasionally grow by a few bytes of zlib framing
# overhead; the trade-off is worth it for the common case.

def _compress(data: bytes) -> bytes:
    return zlib.compress(data, _ZLIB_LEVEL)


def _decompress(data: bytes) -> bytes:
    return zlib.decompress(data)


# --------------------------------------------------------------------------
# Crypto layer (internal)
# --------------------------------------------------------------------------
#
# AES-256-GCM: a 256-bit key (stronger than a 128-bit key) used in an
# authenticated encryption mode, so every message is both encrypted AND
# tamper-checked unconditionally — there's no optional/off-by-default
# integrity flag to forget to enable.

def _derive_key(password: str, salt: bytes) -> bytes:
    """Derive a raw 32-byte (256-bit) AES key from a password + salt."""
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=_AES_KEY_SIZE,
        salt=salt,
        iterations=_PBKDF2_ITERATIONS,
    )
    return kdf.derive(password.encode('utf-8'))


def _encrypt(compressed_message: bytes, password: str) -> bytes:
    """Encrypt compressed message bytes with password.
    Returns salt || nonce || ciphertext (ciphertext includes the GCM tag)."""
    salt = os.urandom(_SALT_SIZE)
    nonce = os.urandom(_NONCE_SIZE)
    key = _derive_key(password, salt)
    ciphertext = AESGCM(key).encrypt(nonce, compressed_message, None)
    return salt + nonce + ciphertext


def _decrypt(data: bytes, password: str) -> bytes:
    """Reverse of _encrypt. Raises WrongPasswordError on bad password/data.
    Returns the still-compressed message bytes."""
    if len(data) < _SALT_SIZE + _NONCE_SIZE:
        raise WrongPasswordError("Hidden payload is too short/corrupted to decrypt.")
    salt = data[:_SALT_SIZE]
    nonce = data[_SALT_SIZE:_SALT_SIZE + _NONCE_SIZE]
    ciphertext = data[_SALT_SIZE + _NONCE_SIZE:]
    key = _derive_key(password, salt)
    try:
        return AESGCM(key).decrypt(nonce, ciphertext, None)
    except InvalidTag as exc:
        raise WrongPasswordError(
            "Decryption failed: wrong password, or the stego text was corrupted/altered."
        ) from exc


# --------------------------------------------------------------------------
# Steganography layer (internal)
# --------------------------------------------------------------------------

def _bytes_to_bits(data: bytes) -> str:
    return ''.join(f'{byte:08b}' for byte in data)


def _bits_to_bytes(bits: str) -> bytes:
    n = len(bits) // 8
    return bytes(int(bits[i * 8:(i + 1) * 8], 2) for i in range(n))


def _hide_bytes_in_text(cover: str, data: bytes) -> str:
    """Interleave invisible bit-characters representing `data` into `cover`."""
    bits = _bytes_to_bits(data)
    zw_sequence = ''.join(
        _BIT1_CHAR if b == '1' else _BIT0_CHAR for b in bits
    )
    payload = zw_sequence + _END_MARKER

    cover_chars = list(cover)
    if not cover_chars:
        # No cover text given — the invisible payload is returned alone.
        return payload

    out = []
    ci = 0
    for p_ch in payload:
        if ci < len(cover_chars):
            out.append(cover_chars[ci])
            ci += 1
        out.append(p_ch)
    out.extend(cover_chars[ci:])  # leftover cover chars if payload was shorter
    return ''.join(out)


def _extract_bytes_from_text(stego: str):
    """Pull the invisible bit-sequence out of stego text and decode to bytes.
    Returns None if no valid payload/end-marker is found."""
    seq = ''.join(ch for ch in stego if ch in _ALL_ZW_CHARS)

    end_idx = seq.find(_END_MARKER)
    if end_idx == -1:
        return None

    bit_chars = seq[:end_idx]
    bits = ''.join('1' if c == _BIT1_CHAR else '0' for c in bit_chars)
    bits = bits[: len(bits) - (len(bits) % 8)]  # drop any stray incomplete byte
    if not bits:
        return None
    return _bits_to_bytes(bits)


# --------------------------------------------------------------------------
# PUBLIC LIBRARY API
# --------------------------------------------------------------------------

def encode_message(cover: str, message: str, password: str) -> str:
    """
    Compress and encrypt `message` with `password`, then hide it inside
    `cover` using invisible Unicode characters.

    Args:
        cover:    The visible "carrier" text. Can be "" (empty string) if
                  you don't need a carrier — in that case the function
                  returns an invisible-only string.
        message:  The secret plaintext to hide.
        password: The password used to encrypt the message. The same
                  password must be supplied to decode_message() later.

    Returns:
        A string that looks identical to `cover` when displayed, but
        contains the compressed + encrypted `message` embedded as
        invisible characters. NOTE: this string contains invisible
        Unicode characters — pass it around programmatically (write it
        to a file, a clipboard, an API payload, etc.) rather than
        printing it to a terminal, since terminals/shells can mangle or
        strip invisible characters.

    Raises:
        TypeError / ValueError for invalid arguments (non-string types,
        or empty message/password).
    """
    if not isinstance(cover, str) or not isinstance(message, str) or not isinstance(password, str):
        raise TypeError("cover, message, and password must all be strings.")
    if message == "":
        raise ValueError("message must not be empty.")
    if password == "":
        raise ValueError("password must not be empty.")

    compressed = _compress(message.encode('utf-8'))
    encrypted = _encrypt(compressed, password)
    return _hide_bytes_in_text(cover, encrypted)


def decode_message(stego_text: str, password: str) -> str:
    """
    Extract, decrypt, and decompress a message previously hidden with
    encode_message().

    Args:
        stego_text: Text previously produced by encode_message() (or any
                    text containing such a hidden payload). Read this
                    from wherever it was stored (a file, clipboard, a
                    database field, a received message, etc.) — don't
                    retype/paste it by hand, since invisible characters
                    are easy to lose that way.
        password:   The same password used at encode time.

    Returns:
        The original secret message (str).

    Raises:
        NoHiddenDataError:  no valid hidden payload was found in stego_text.
        WrongPasswordError: a payload was found but decryption or
                             decompression failed (wrong password, or
                             corrupted/tampered data).
    """
    if not isinstance(stego_text, str) or not isinstance(password, str):
        raise TypeError("stego_text and password must both be strings.")

    data = _extract_bytes_from_text(stego_text)
    if data is None:
        raise NoHiddenDataError("No hidden data found in the provided text.")

    compressed = _decrypt(data, password)
    try:
        plaintext = _decompress(compressed)
    except zlib.error as exc:
        raise WrongPasswordError(
            "Decryption succeeded but decompression failed — the stego "
            "text may be corrupted/altered."
        ) from exc

    return plaintext.decode('utf-8')


def has_hidden_data(stego_text: str) -> bool:
    """
    Convenience check: does `stego_text` appear to contain a hidden payload
    at all (without needing/checking the password)? Useful for other tools
    that want to branch on "is this text steg'd?" before attempting decode.
    """
    if not isinstance(stego_text, str):
        raise TypeError("stego_text must be a string.")
    return _extract_bytes_from_text(stego_text) is not None
