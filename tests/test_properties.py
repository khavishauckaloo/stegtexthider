"""Property-based tests: Hypothesis invents thousands of awkward inputs."""

import pytest
from conftest import visible
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from stegtexthider import (
    NoHiddenDataError,
    WrongPasswordError,
    clean_text,
    core,
    decode_message,
    encode_message,
    has_hidden_data,
    scan_text,
)

# Any Unicode text that can be written as UTF-8.
text = st.text(st.characters(blacklist_categories=("Cs",)), max_size=200)
nonempty = text.filter(bool)
cover = text.map(visible)
# Text rich in the characters most likely to cause trouble.
tricky = st.text(
    st.sampled_from("a \n\r\u200b\u200c\u200d\u2060\ufeff\u202e\u0301"
                    "\U0001F468\U0001F3F4\U000E0067\U000E007F\u0645"),
    max_size=80,
)

fast = settings(
    max_examples=200,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)


@fast
@given(cover=cover, message=nonempty, password=nonempty)
def test_roundtrip(fast_kdf, cover, message, password):
    stego = encode_message(cover, message, password)
    assert visible(stego) == cover
    assert has_hidden_data(stego)
    assert decode_message(stego, password) == message


@fast
@given(cover=tricky, message=nonempty)
def test_roundtrip_with_tricky_cover(fast_kdf, cover, message):
    stego = encode_message(cover, message, "pw")
    assert visible(stego) == cover
    assert decode_message(stego, "pw") == message


@fast
@given(message=nonempty, password=nonempty, other=nonempty)
def test_other_password_never_opens(fast_kdf, message, password, other):
    # HMAC pads short keys with zero bytes, so trailing NULs do not count.
    if password.rstrip("\0") == other.rstrip("\0"):
        return
    with pytest.raises(WrongPasswordError):
        decode_message(encode_message("a b", message, password), other)


@fast
@given(data=text)
def test_random_text_never_crashes(fast_kdf, data):
    has_hidden_data(data)
    with pytest.raises((NoHiddenDataError, WrongPasswordError)):
        decode_message(data, "pw")


@fast
@given(symbols=st.text(st.sampled_from(core._ALPHABET), max_size=400))
def test_random_hidden_characters_never_crash(fast_kdf, symbols):
    for data in (symbols, core._bytes_to_symbols(core._MAGIC) + symbols):
        with pytest.raises((NoHiddenDataError, WrongPasswordError)):
            decode_message(data, "pw")


@given(data=st.binary(max_size=200))
def test_byte_conversion_roundtrip(data):
    assert core._symbols_to_bytes(core._bytes_to_symbols(data)) == data


@given(data=st.one_of(text, tricky))
def test_cleaned_text_is_clean_and_keeps_visible_content(data):
    cleaned = clean_text(data)
    assert scan_text(cleaned) == []
    assert clean_text(cleaned) == cleaned
    remaining = iter(data)
    assert all(ch in remaining for ch in cleaned)  # only removes, never adds
