"""
Tests for stegtexthider.core. Run with:  pytest
"""

import pytest

from stegtexthider import (
    encode_message,
    decode_message,
    has_hidden_data,
    NoHiddenDataError,
    WrongPasswordError,
)


def test_roundtrip_basic():
    stego = encode_message("Ordinary cover text.", "hello secret", "pw")
    assert decode_message(stego, "pw") == "hello secret"


def test_roundtrip_empty_cover():
    stego = encode_message("", "hidden with no cover", "pw")
    assert decode_message(stego, "pw") == "hidden with no cover"


def test_roundtrip_unicode():
    stego = encode_message("Nice day ☀️", "código secreto: 42 — привет", "pw")
    assert decode_message(stego, "pw") == "código secreto: 42 — привет"


def test_roundtrip_long_repetitive_message_compresses_well():
    long_message = "The quick brown fox jumps over the lazy dog. " * 50
    stego = encode_message("cover", long_message, "pw")
    assert decode_message(stego, "pw") == long_message


def test_has_hidden_data_true():
    stego = encode_message("cover", "secret", "pw")
    assert has_hidden_data(stego) is True


def test_has_hidden_data_false():
    assert has_hidden_data("just plain text, nothing hidden") is False


def test_wrong_password_raises():
    stego = encode_message("cover", "secret", "correct-pw")
    with pytest.raises(WrongPasswordError):
        decode_message(stego, "wrong-pw")


def test_no_hidden_data_raises():
    with pytest.raises(NoHiddenDataError):
        decode_message("plain text with nothing hidden in it", "pw")


def test_empty_message_raises_value_error():
    with pytest.raises(ValueError):
        encode_message("cover", "", "pw")


def test_empty_password_raises_value_error():
    with pytest.raises(ValueError):
        encode_message("cover", "secret", "")


def test_non_string_type_raises_type_error():
    with pytest.raises(TypeError):
        encode_message(123, "secret", "pw")


def test_visible_text_unchanged():
    """The visible characters of the cover text must be preserved exactly,
    in order, in the stego output (invisible chars aside)."""
    cover = "This exact sentence must remain readable."
    stego = encode_message(cover, "secret", "pw")
    zw_chars = set('\u200c\u2060\u200d\u2062')
    visible_only = ''.join(c for c in stego if c not in zw_chars)
    assert visible_only == cover


def test_does_not_use_gmail_blocked_zero_width_space():
    """U+200B (ZERO WIDTH SPACE) is known to be stripped by Gmail; the
    encoder must never emit it."""
    stego = encode_message("cover text", "some secret message", "pw")
    assert '\u200b' not in stego


def test_repeated_encode_produces_different_ciphertext():
    """Random salt means the same inputs should not produce identical output."""
    stego1 = encode_message("cover", "same secret", "pw")
    stego2 = encode_message("cover", "same secret", "pw")
    assert stego1 != stego2
    assert decode_message(stego1, "pw") == "same secret"
    assert decode_message(stego2, "pw") == "same secret"
