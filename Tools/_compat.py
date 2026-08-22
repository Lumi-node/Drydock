"""Legacy CLI compatibility layer.

The analyzers moved into the installable `drydock` package in 0.2. The scripts
under ``Tools/`` stay as thin shims so that every command printed in the
README, on the docs site, and in anyone's existing MCP config keeps working --
this repo is public and pinned, and silently breaking documented invocations
would be worse than the bugs the refactor fixes.

Shims also translate the pre-0.2 flag spellings. Those were inconsistent by
accident: four analyzers defaulted to JSON and took ``--markdown``, four
defaulted to markdown and took ``--json``, and one registered a ``--markdown``
flag it never read. The package now has one vocabulary -- JSON by default,
``--markdown`` to switch -- so the old spellings are accepted here, mapped, and
called out on stderr once.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Sequence

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _note(message: str) -> None:
    print(f"note: {message}", file=sys.stderr)


def translate(analyzer: str, argv: Sequence[str]) -> list[str]:
    """Map legacy flags onto the current vocabulary."""
    out: list[str] = []
    argv = list(argv)
    i = 0
    while i < len(argv):
        arg = argv[i]

        # JSON is the default everywhere now; the flag is a harmless no-op.
        if arg == "--json":
            _note("--json is the default now and can be dropped")
            i += 1
            continue

        # context_compiler used a bespoke spelling for section skipping.
        if arg == "--skip-boundaries":
            _note("--skip-boundaries is now --skip boundaries")
            out += ["--skip", "boundaries"]
            i += 1
            continue

        # Analyzers that used to exclude tests silently now say so explicitly.
        if arg == "--no-tests":
            out.append(arg)
            i += 1
            continue

        out.append(arg)
        i += 1

    return out


def forward(analyzer_name: str, legacy_name: str, argv: Sequence[str] | None = None) -> int:
    """Run `analyzer_name` with legacy argv, after flag translation."""
    from drydock.core.cli import run_analyzer
    from drydock.core.registry import get_analyzer

    argv = list(sys.argv[1:] if argv is None else argv)
    analyzer = get_analyzer(analyzer_name)
    if analyzer is None:  # pragma: no cover
        print(f"error: analyzer '{analyzer_name}' is not registered", file=sys.stderr)
        return 2

    if "--help" not in argv and "-h" not in argv:
        _note(
            f"{legacy_name} is a compatibility shim; "
            f"the supported command is `drydock {analyzer_name}`"
        )

    return run_analyzer(analyzer, translate(analyzer_name, argv), prog=legacy_name)
