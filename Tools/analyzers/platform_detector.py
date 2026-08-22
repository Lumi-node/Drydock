#!/usr/bin/env python3
"""Compatibility shim: detect platforms and runtimes.

Moved to the installable package in 0.2. This forwards to `drydock platforms`
so documented commands keep working; see Tools/_compat.py for the details.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from _compat import forward  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(forward("platforms", "platform_detector.py"))
