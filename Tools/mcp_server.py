#!/usr/bin/env python3
"""Compatibility shim: Drydock MCP server.

Moved into the installable package in 0.2. Existing MCP configurations that
point at this file keep working unchanged -- the repo is public and pinned, so
breaking a documented path would be worse than the bugs the refactor fixed.

The supported invocation is now::

    drydock mcp

Tools are generated from the analyzer registry rather than hand-written, so
every registered analyzer -- including third-party ones installed via the
``drydock.analyzers`` entry point -- is exposed automatically. See
``drydock/mcp.py``.

Setup in Claude Code (``~/.claude/settings.json``)::

    {
      "mcpServers": {
        "drydock": {
          "command": "python",
          "args": ["/path/to/Drydock/Tools/mcp_server.py"]
        }
      }
    }

Or, once installed with ``pip install "drydock[mcp]"``::

    {
      "mcpServers": {
        "drydock": { "command": "drydock", "args": ["mcp"] }
      }
    }
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from drydock.mcp import serve  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(serve(sys.argv[1:]))
