#!/bin/sh
# Checks the Java copy of the format against the Python package (pip install -e . or python3-cryptography).
set -eu
cd "$(dirname "$0")"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
python3 -c 'import cryptography' 2>/dev/null || sudo apt-get install -y python3-cryptography
javac -encoding utf-8 -d "$out" src/io/github/khavishauckaloo/stegtexthider/Stego.java tests/Cli.java
python3 tests/check.py "$out"
