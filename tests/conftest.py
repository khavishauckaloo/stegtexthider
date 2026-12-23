import pytest

from stegtexthider import core


@pytest.fixture
def fast_kdf(monkeypatch):
    """Use few PBKDF2 rounds so that tests with many examples stay quick."""
    monkeypatch.setattr(core, "_PBKDF2_ITERATIONS", 1)


def visible(text):
    """`text` without the characters used for hiding."""
    return "".join(c for c in text if c not in core._ALPHABET)
