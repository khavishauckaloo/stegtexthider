"""The hidden format: unusual cover text, damage, tampering and old messages."""

import json
import unicodedata
from pathlib import Path

import pytest
from conftest import visible

from stegtexthider import (
    NoHiddenDataError,
    WrongPasswordError,
    core,
    decode_message,
    encode_message,
    has_hidden_data,
)

COVERS = {
    "family emoji": "cover \U0001F468\u200D\U0001F469\u200D\U0001F467 end",
    "persian": "\u0645\u06CC\u200C\u0631\u0648\u0645 test",
    "skin tone": "wave \U0001F44B\U0001F3FD now",
    "flags": "\U0001F1F2\U0001F1FA \U0001F1EB\U0001F1F7",
    "combining accent": "cafe\u0301 au lait",
    "windows lines": "one\r\ntwo\r\nthree",
    "word joiner": "no\u2060break here",
    "no spaces": "\u65E5\u672C\u8A9E\u306E\u6587\u7AE0",
    "spaces only": "     ",
    "one character": "a",
}


@pytest.mark.parametrize("cover", COVERS.values(), ids=COVERS.keys())
def test_difficult_cover_text(cover):
    stego = encode_message(cover, "secret", "pw")
    assert visible(stego) == cover
    assert decode_message(stego, "pw") == "secret"


@pytest.mark.parametrize("cover", COVERS.values(), ids=COVERS.keys())
def test_hidden_characters_only_follow_spaces_or_end_the_text(cover):
    stego = encode_message(cover, "secret", "pw")
    for i, ch in enumerate(stego):
        if ch in core._ALPHABET and stego[i - 1] not in core._ALPHABET:
            after_space = i > 0 and stego[i - 1] in " \n"
            at_end = all(c in core._ALPHABET for c in stego[i:])
            assert after_space or at_end


@pytest.mark.parametrize("char", list(core._ALPHABET))
def test_cover_with_hiding_character_is_rejected(char):
    with pytest.raises(ValueError, match="hidden characters"):
        encode_message(f"a{char}b", "secret", "pw")


def test_cannot_hide_twice():
    with pytest.raises(ValueError):
        encode_message(encode_message("a b", "one", "pw"), "two", "pw")


@pytest.mark.parametrize("form", ["NFC", "NFD", "NFKC", "NFKD"])
def test_survives_unicode_normalisation(form):
    stego = encode_message("Ordinary cover text.", "secret", "pw")
    assert decode_message(unicodedata.normalize(form, stego), "pw") == "secret"


def test_surrounding_text_added_later():
    stego = encode_message("middle part", "secret", "pw")
    assert decode_message(f"before\n{stego}\nafter", "pw") == "secret"


def test_stripped_characters_means_nothing_found():
    stego = encode_message("cover text", "secret", "pw")
    assert has_hidden_data(visible(stego)) is False
    with pytest.raises(NoHiddenDataError):
        decode_message(visible(stego), "pw")


def test_truncated_payload_fails_cleanly():
    stego = encode_message("", "secret", "pw")
    with pytest.raises(WrongPasswordError):
        decode_message(stego[:-10], "pw")


def test_every_part_of_the_payload_is_protected(fast_kdf):
    stego = encode_message("", "secret", "pw")
    marker = len(core._MAGIC) * 4
    for i in range(marker, len(stego), 4):
        other = core._ALPHABET[(core._ALPHABET.index(stego[i]) + 1) % 4]
        with pytest.raises(WrongPasswordError):
            decode_message(stego[:i] + other + stego[i + 1:], "pw")


def test_damaged_marker_is_not_recognised(fast_kdf):
    stego = encode_message("", "secret", "pw")
    with pytest.raises(NoHiddenDataError):
        decode_message(stego[4:], "pw")


def test_password_is_case_sensitive():
    with pytest.raises(WrongPasswordError):
        decode_message(encode_message("a", "secret", "Password"), "password")


def test_key_strength():
    assert core._PBKDF2_ITERATIONS >= 600_000
    assert core._AES_KEY_SIZE == 32


def test_secret_is_not_stored_in_readable_form():
    stego = encode_message("cover", "TOPSECRET", "pw")
    assert b"TOPSECRET" not in core._extract_v2(stego)


def test_surrogate_is_rejected_cleanly():
    with pytest.raises(ValueError):
        encode_message("a", "\ud800", "pw")


@pytest.mark.parametrize("func,args", [
    (decode_message, (None, "pw")),
    (decode_message, ("text", None)),
    (has_hidden_data, (b"bytes",)),
    (encode_message, ("a", b"m", "p")),
    (encode_message, ("a", "m", 5)),
])
def test_wrong_types(func, args):
    with pytest.raises(TypeError):
        func(*args)


LEGACY = json.loads(
    (Path(__file__).parent / "fixtures" / "legacy_v1.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("case", LEGACY, ids=range(len(LEGACY)))
def test_messages_made_by_version_0_2_still_open(case):
    assert has_hidden_data(case["stego"])
    assert decode_message(case["stego"], case["password"]) == case["message"]
    with pytest.raises(WrongPasswordError):
        decode_message(case["stego"], "not-" + case["password"])
