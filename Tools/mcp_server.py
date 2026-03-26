#!/usr/bin/env python3
"""
Drydock MCP Server - Expose analyzers as tools for AI coding assistants.

Lets Claude Code, Cursor, Windsurf, etc. call Drydock analyzers directly
as tool calls instead of copy-pasting terminal output.

Requires: pip install mcp

Setup in Claude Code (~/.claude/settings.json):
    {
      "mcpServers": {
        "drydock": {
          "command": "python",
          "args": ["/path/to/Drydock/Tools/mcp_server.py"]
        }
      }
    }

Or in VS Code (.vscode/mcp.json):
    {
      "servers": {
        "drydock": {
          "command": "python",
          "args": ["/path/to/Drydock/Tools/mcp_server.py"]
        }
      }
    }
"""

import json
import sys
from contextlib import redirect_stdout
from dataclasses import asdict
from io import StringIO
from pathlib import Path

# Add analyzers to import path
sys.path.insert(0, str(Path(__file__).parent / "analyzers"))

from mcp.server.fastmcp import FastMCP

# Import analyzer functions
from boundary_detector import detect_boundaries
from codemap import generate_codemap
from context_compiler import compile_context
from dependency_analyzer import analyze_dependencies
from interface_extractor import extract_interfaces
from platform_detector import detect_all_platforms
from structure_analyzer import analyze_structure


mcp = FastMCP(
    "drydock",
    description="Software architecture analysis tools for deconstructing codebases",
)


def _run_quiet(func, *args, **kwargs):
    """Run an analyzer with stdout redirected to stderr (keeps MCP stdio clean)."""
    buf = StringIO()
    with redirect_stdout(buf):
        result = func(*args, **kwargs)
    progress = buf.getvalue()
    if progress:
        print(progress, file=sys.stderr, end="")
    return result


def _to_json(obj, **kwargs):
    """Serialize to JSON, handling sets and dataclasses."""
    return json.dumps(obj, indent=2, default=lambda o: sorted(o) if isinstance(o, set) else str(o), **kwargs)


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@mcp.tool()
def drydock_context(project_path: str, skip_boundaries: bool = False) -> str:
    """Compile complete project context by running ALL analyzers at once.

    This is the one-shot "understand everything" tool. Returns structure,
    platforms, frameworks, code map, interfaces, and component boundaries.
    Use this first when dropped into an unfamiliar codebase.

    Args:
        project_path: Absolute or relative path to the project root.
        skip_boundaries: Skip boundary detection for faster results.
    """
    result = _run_quiet(compile_context, project_path, skip_graph=skip_boundaries)
    return _to_json(result)


@mcp.tool()
def drydock_codemap(project_path: str, max_files: int = 2000) -> str:
    """Map a codebase: files, classes, functions, entry points.

    Answers: "What's in this codebase?" Returns file roles (source, test,
    config, docs), language stats, class/function definitions with signatures,
    and detected entry points.

    Args:
        project_path: Absolute or relative path to the project root.
        max_files: Maximum files to scan (default 2000).
    """
    result = _run_quiet(generate_codemap, project_path, max_files)
    return _to_json(result)


@mcp.tool()
def drydock_boundaries(project_path: str, min_cluster: int = 2) -> str:
    """Detect component boundaries and extraction risks.

    Answers: "Where should I cut?" Builds the full import graph, then finds
    clusters of tightly connected files, bridge files that connect areas,
    orphan files with no dependencies, and rates extraction risk per cluster.

    Args:
        project_path: Absolute or relative path to the project root.
        min_cluster: Minimum files per cluster (default 2).
    """
    result = _run_quiet(detect_boundaries, project_path, min_cluster)
    return _to_json(result)


@mcp.tool()
def drydock_dependencies(project_path: str) -> str:
    """Analyze external and internal dependencies (multi-language).

    Answers: "What does this depend on?" Maps third-party packages, stdlib
    usage, internal imports, and finds most-imported/most-importing modules.
    Supports Python, JavaScript/TypeScript, Rust, and Go.

    Args:
        project_path: Absolute or relative path to the project root.
    """
    result = _run_quiet(analyze_dependencies, project_path)
    return _to_json(result)


@mcp.tool()
def drydock_interfaces(project_path: str) -> str:
    """Extract public API surfaces from all modules.

    Answers: "What does each module expose?" Returns public function
    signatures with types, class interfaces (public methods only),
    exported types/interfaces/enums, and __all__ declarations.
    Supports Python, JavaScript/TypeScript, Rust, and Go.

    Args:
        project_path: Absolute or relative path to the project root.
    """
    result = _run_quiet(extract_interfaces, project_path)
    return _to_json(result)


@mcp.tool()
def drydock_structure(project_path: str) -> str:
    """Analyze file structure: counts, types, sizes, depth.

    Answers: "How big is this?" Returns total files/dirs, file type
    distribution, largest files, directory depth, and top-level layout.

    Args:
        project_path: Absolute or relative path to the project root.
    """
    result = _run_quiet(analyze_structure, project_path)
    return _to_json(result)


@mcp.tool()
def drydock_platforms(project_path: str) -> str:
    """Detect platforms and runtimes (Oryx-style detection).

    Answers: "What tech stack is this?" Detects Node.js, Python, Rust,
    Go, .NET, Java, Ruby, PHP with version info and confidence levels.
    Based on Microsoft Oryx's marker-file detection patterns.

    Args:
        project_path: Absolute or relative path to the project root.
    """
    result = _run_quiet(detect_all_platforms, Path(project_path).resolve())
    return _to_json(asdict(result))


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    mcp.run()
