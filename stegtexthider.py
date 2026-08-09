#!/usr/bin/env python3
"""
Convenience entry point for running stegtexthider straight from a git
clone, without installing the package.

Usage:
    git clone <repo-url>
    cd stegtexthider
    pip install -r requirements.txt
    python stegtexthider.py encode -c "cover text" -m "secret" -p "pw" -o out.txt
    python stegtexthider.py decode -i out.txt -p "pw"
    python stegtexthider.py --web-ui

This is equivalent to running the `stegtexthider` command after
`pip install -e .` — it just doesn't require installing the package
itself, only its one dependency (cryptography). If you'd rather have
the proper `stegtexthider` command available everywhere (and don't mind
one extra step), use `pip install -e .` instead and drop this file.
"""

import os
import sys

# Make the package importable without installing it: add src/ to the
# Python path before importing anything from it.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from stegtexthider.cli import main  # noqa: E402

if __name__ == "__main__":
    main()
