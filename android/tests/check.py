"""The Java copy of the format must agree with the Python one, both ways."""
import base64
import json
import pathlib
import subprocess
import sys

root = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "src"))
from stegtexthider import decode_message, encode_message, has_hidden_data, scan_text  # noqa: E402


def java(*args):
    coded = [args[0]] + [base64.b64encode(a.encode()).decode() for a in args[1:]]
    out = subprocess.run(["java", "-cp", sys.argv[1], "Cli", *coded], check=True, capture_output=True).stdout
    return base64.b64decode(out).decode()


covers = ["", "nospaces", "See you at lunch tomorrow.", "two\nlines of text", "caf\u00e9 \u0301 mark",
          "family \U0001F468\u200d\U0001F469 here", "x " * 500]
messages = ["s", "meet at 6", "\u00e9\u00e8 \U0001F511 unicode", "long " * 2000]
for i, cover in enumerate(covers):
    message, password = messages[i % len(messages)], "Passw0rd-\u00e9" + str(i)
    assert decode_message(java("encode", cover, message, password), password) == message
    made = encode_message(cover, message, password)
    assert java("decode", made, password) == message
    assert java("decode", made, "wrong").startswith("PROBLEM Decryption failed")
for old in json.loads((root / "tests/fixtures/legacy_v1.json").read_text(encoding="utf-8")):
    assert java("decode", old["stego"], old["password"]) == old["message"]
for text in ["plain", "a\u200bb", "\ufeffstart", "x\ufeff", "\U0001F468\u200d\U0001F469",
             "\U0001F3F4\U000E0067\U000E0062\U000E007F", "bad\U000E0041", "\u202eabc", made]:
    assert java("check", text) == f"{str(has_hidden_data(text)).lower()} {len(scan_text(text))}", repr(text)
assert java("decode", "nothing here", "x").startswith("PROBLEM No hidden data")
assert java("encode", made, "again", "Passw0rd").startswith("PROBLEM The normal text")
print("Java and Python agree.")
