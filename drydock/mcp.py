"""MCP server, generated from the analyzer registry.

Every registered analyzer becomes an MCP tool automatically, with its options
turned into typed parameters from the same `Option` declarations the CLI uses.
Registering a new analyzer -- built-in or third-party -- exposes it over MCP
with no edit here, which is the whole point of routing both surfaces through
one declaration.

The pre-0.2 server hand-wrote seven wrappers and needed a `redirect_stdout`
shim, because the analyzers printed progress to stdout and would otherwise
corrupt the JSON-RPC stream. Progress now goes to stderr by construction, so
the shim is gone rather than merely relocated.

Requires the ``mcp`` extra::

    pip install "drydock[mcp]"
"""

from __future__ import annotations

import inspect
import sys
from pathlib import Path
from typing import Any, Sequence

from .core.output import dumps
from .core.registry import AnalysisContext, Analyzer, Option, available
from .core.walker import WalkPolicy

__all__ = ["build_server", "serve"]


def _run_analyzer(analyzer: Analyzer, project_path: str, opts: dict[str, Any]) -> str:
    """Execute one analyzer and return its JSON payload as text."""
    root = Path(project_path).expanduser()
    if not root.exists():
        return dumps({"error": f"project path not found: {project_path}"})
    if not root.is_dir():
        return dumps({"error": f"not a directory: {project_path}"})

    include_tests = bool(opts.pop("include_tests", True))
    max_files = opts.pop("max_files", None)

    ctx = AnalysisContext(
        root,
        policy=WalkPolicy(
            include_tests=include_tests,
            max_files=int(max_files) if max_files else None,
        ),
    )
    known = {o.name for o in analyzer.options}
    call_opts = {o.name: o.default for o in analyzer.options}
    call_opts.update({k: v for k, v in opts.items() if k in known})

    try:
        return dumps(analyzer.run(ctx, **call_opts))
    except Exception as exc:
        return dumps({"error": f"{type(exc).__name__}: {exc}", "analyzer": analyzer.name})


def _make_tool(analyzer: Analyzer):
    """Build a typed callable for `analyzer` that FastMCP can introspect.

    FastMCP derives its JSON schema from the function signature, so the
    signature is constructed from the analyzer's `Option` list and attached
    via ``__signature__``.
    """

    def tool(**kwargs: Any) -> str:
        project_path = kwargs.pop("project_path")
        return _run_analyzer(analyzer, project_path, kwargs)

    params = [
        inspect.Parameter(
            "project_path", inspect.Parameter.KEYWORD_ONLY, annotation=str
        )
    ]
    annotations: dict[str, Any] = {"project_path": str, "return": str}

    for opt in analyzer.options:
        params.append(
            inspect.Parameter(
                opt.name,
                inspect.Parameter.KEYWORD_ONLY,
                default=opt.default,
                annotation=opt.type,
            )
        )
        annotations[opt.name] = opt.type

    # Scope controls every analyzer understands, mirroring the CLI. Skip any an
    # analyzer already declares, so a plugin naming one of these cannot produce
    # a duplicate-parameter signature and take the whole server down at import.
    declared = {p.name for p in params}
    for extra_name, extra_default, extra_type in (
        ("include_tests", True, bool),
        ("max_files", 0, int),
    ):
        if extra_name in declared:
            continue
        params.append(
            inspect.Parameter(
                extra_name,
                inspect.Parameter.KEYWORD_ONLY,
                default=extra_default,
                annotation=extra_type,
            )
        )
        annotations[extra_name] = extra_type

    tool.__signature__ = inspect.Signature(params, return_annotation=str)  # type: ignore[attr-defined]
    tool.__annotations__ = annotations
    tool.__name__ = f"drydock_{analyzer.name}"
    tool.__doc__ = _tool_doc(analyzer)
    return tool


def _tool_doc(analyzer: Analyzer) -> str:
    lines = [analyzer.description.strip(), "", "Args:",
             "    project_path: Absolute or relative path to the project root."]
    for opt in analyzer.options:
        lines.append(f"    {opt.name}: {opt.help} (default: {opt.default!r})")
    lines.append("    include_tests: Include files classified as tests (default: True).")
    lines.append("    max_files: Stop after N files, 0 for no limit (default: 0).")
    return "\n".join(lines)


def build_server(name: str = "drydock"):
    """Construct a FastMCP server exposing every registered analyzer."""
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:  # pragma: no cover
        raise SystemExit(
            "the MCP server needs the 'mcp' package: pip install 'drydock[mcp]'"
        ) from exc

    blurb = "Software architecture analysis: map, decompose and extract codebases"

    # The FastMCP constructor renamed this argument across releases
    # (`description` -> `instructions`), and the pre-0.2 server hard-coded the
    # older spelling, so it raised TypeError against a current `mcp` install.
    # Probe the signature rather than pinning to one version.
    try:
        accepted = set(inspect.signature(FastMCP.__init__).parameters)
    except (TypeError, ValueError):  # pragma: no cover
        accepted = set()

    for keyword in ("instructions", "description"):
        if keyword in accepted:
            server = FastMCP(name, **{keyword: blurb})
            break
    else:  # pragma: no cover - very old or very new signature
        server = FastMCP(name)

    for analyzer in available().values():
        server.add_tool(
            _make_tool(analyzer),
            name=f"drydock_{analyzer.name}",
            description=analyzer.summary,
        )

    return server


def serve(argv: Sequence[str] | None = None) -> int:
    """Run the MCP server over stdio."""
    server = build_server()
    tools = ", ".join(f"drydock_{n}" for n in available())
    print(f"drydock mcp: serving {tools}", file=sys.stderr, flush=True)
    server.run()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(serve())
