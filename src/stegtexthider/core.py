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
import unicodedata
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

# Format 2 (written by this version): four invisible characters, each carrying
# two bits. Cover text that already contains one of them is rejected, so the
# hidden bytes can never be confused with characters that belong to the cover.
# U+200C/U+200D (used by emoji and Persian, among others) are left alone.
_ALPHABET = '\u2061\u2062\u2063\u2064'
_MAGIC = b'SH\x02'  # marks a format 2 payload; also authenticated by AES-GCM

# Format 1 (versions 0.2.x): read only, so that old messages still open.
_V1_BIT0 = '\u200c'
_V1_BIT1 = '\u2060'
_V1_END = '\u200d\u2062'
_V1_CHARS = {_V1_BIT0, _V1_BIT1, '\u200d', '\u2062'}
_V1_ITERATIONS = 390_000

_SALT_SIZE = 16
_NONCE_SIZE = 12  # 96-bit nonce, the size recommended for AES-GCM
_AES_KEY_SIZE = 32  # 32 bytes = 256-bit key -> AES-256
_PBKDF2_ITERATIONS = 600_000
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

def _derive_key(password: str, salt: bytes, iterations: int) -> bytes:
    """Derive a 256-bit AES key from a password and salt."""
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=_AES_KEY_SIZE,
        salt=salt,
        iterations=iterations,
    )
    return kdf.derive(password.encode('utf-8'))


def _encrypt(data: bytes, password: str) -> bytes:
    """Return salt || nonce || ciphertext (the ciphertext includes the GCM tag)."""
    salt = os.urandom(_SALT_SIZE)
    nonce = os.urandom(_NONCE_SIZE)
    key = _derive_key(password, salt, _PBKDF2_ITERATIONS)
    return salt + nonce + AESGCM(key).encrypt(nonce, data, _MAGIC)


def _decrypt(data: bytes, password: str, iterations: int, aad) -> bytes:
    """Reverse of _encrypt. Raises WrongPasswordError on bad password or data."""
    if len(data) < _SALT_SIZE + _NONCE_SIZE + 16:
        raise WrongPasswordError("Hidden payload is too short or damaged to decrypt.")
    salt = data[:_SALT_SIZE]
    nonce = data[_SALT_SIZE:_SALT_SIZE + _NONCE_SIZE]
    key = _derive_key(password, salt, iterations)
    try:
        return AESGCM(key).decrypt(nonce, data[_SALT_SIZE + _NONCE_SIZE:], aad)
    except InvalidTag as exc:
        raise WrongPasswordError(
            "Decryption failed: wrong password, or the text was changed or damaged."
        ) from exc


# --------------------------------------------------------------------------
# Steganography layer (internal)
# --------------------------------------------------------------------------

def _bytes_to_symbols(data: bytes) -> str:
    return ''.join(
        _ALPHABET[(byte >> shift) & 3] for byte in data for shift in (6, 4, 2, 0)
    )


def _symbols_to_bytes(symbols: str) -> bytes:
    out = bytearray()
    for i in range(0, len(symbols) - len(symbols) % 4, 4):
        byte = 0
        for ch in symbols[i:i + 4]:
            byte = (byte << 2) | _ALPHABET.index(ch)
        out.append(byte)
    return bytes(out)


def _insert_positions(cover: str) -> list:
    """Places where hidden characters can go without changing how text looks:
    just after a space or line break. Inserting anywhere else can split an
    emoji, detach an accent or break letter joining in scripts like Arabic."""
    return [
        i + 1
        for i, ch in enumerate(cover[:-1])
        if ch in ' \n' and not unicodedata.category(cover[i + 1]).startswith('M')
    ]


def _hide(cover: str, symbols: str) -> str:
    positions = _insert_positions(cover)
    if not positions:
        return cover + symbols
    # Spread the hidden characters evenly over the available places.
    size = -(-len(symbols) // len(positions))
    out, last = [], 0
    for n, pos in enumerate(positions):
        out.append(cover[last:pos])
        out.append(symbols[n * size:(n + 1) * size])
        last = pos
    out.append(cover[last:])
    return ''.join(out)


def _extract_v2(stego: str):
    """Return the format 2 payload (without its marker), or None."""
    data = _symbols_to_bytes(''.join(ch for ch in stego if ch in _ALPHABET))
    return data[len(_MAGIC):] if data.startswith(_MAGIC) else None


def _extract_v1(stego: str):
    """Return a format 1 payload, or None."""
    seq = ''.join(ch for ch in stego if ch in _V1_CHARS)
    end = seq.find(_V1_END)
    if end < 8:
        return None
    bits = ''.join('1' if ch == _V1_BIT1 else '0' for ch in seq[:end])
    return bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits) - 7, 8))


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
        TypeError:  an argument is not a string.
        ValueError: message or password is empty, or cover already contains
                    one of the characters used for hiding (U+2061 to U+2064),
                    for example because it already carries a hidden message.
    """
    if not isinstance(cover, str) or not isinstance(message, str) or not isinstance(password, str):
        raise TypeError("cover, message, and password must all be strings.")
    if message == "":
        raise ValueError("message must not be empty.")
    if password == "":
        raise ValueError("password must not be empty.")

    if any(ch in _ALPHABET for ch in cover):
        raise ValueError(
            "The normal text already contains hidden characters (U+2061 to U+2064). "
            "Remove them first, for example with: stegtexthider scan FILE --clean -o NEWFILE"
        )

    encrypted = _encrypt(_compress(message.encode('utf-8')), password)
    return _hide(cover, _bytes_to_symbols(_MAGIC + encrypted))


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

    data = _extract_v2(stego_text)
    if data is not None:
        compressed = _decrypt(data, password, _PBKDF2_ITERATIONS, _MAGIC)
    else:
        data = _extract_v1(stego_text)
        if data is None:
            raise NoHiddenDataError("No hidden data found in the provided text.")
        compressed = _decrypt(data, password, _V1_ITERATIONS, None)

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
    return _extract_v2(stego_text) is not None or _extract_v1(stego_text) is not None
