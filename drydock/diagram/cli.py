"""``drydock diagram`` -- render a project as Mermaid, straight from a path.

The generators in `drydock.diagram.mermaid` were written, unit-tested and
correct, but nothing reached them: the only route was `drydock catalog
diagram`, which imported a function that had never been written. So the whole
subsystem was unreachable, while `docs/concepts/diagrams.md` documented this
command in detail across 290 lines.

This is that documented command. Drawing a picture of a directory should not
require ingesting it into a catalog first, so this takes a path; `catalog
diagram` stays for repositories already ingested.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from ..arch.graph import build_graph
from ..core.cli import (
    EXIT_ERROR,
    EXIT_OK,
    EXIT_USAGE,
    add_common_arguments,
    policy_from_args,
)
from ..core.output import Reporter, dumps, write_output
from ..core.registry import AnalysisContext
from .mermaid import (
    DIAGRAM_KINDS,
    component_diagram,
    layer_diagram,
    package_diagram,
    seam_diagram,
)

__all__ = ["main", "build_parser"]

# `seam` needs a contract to focus on and `components` needs a file set, so the
# path-based command offers one more kind than the catalog one.
KINDS = (*DIAGRAM_KINDS, "components")


def build_parser(prog: str = "drydock diagram") -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=prog,
        description="Render a project's architecture as a Mermaid diagram.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("project_path", help="Path to the project root")
    parser.add_argument(
        "--kind",
        default="layers",
        choices=KINDS,
        help=f"Diagram to draw ({', '.join(KINDS)}); default: layers",
    )
    parser.add_argument(
        "--seam",
        metavar="CONTRACT",
        default="",
        help="For --kind seam, the contract file to centre on. "
             "Omit to use the highest-cohesion seam; use `drydock extract "
             "--list-seams` to see the candidates",
    )
    parser.add_argument(
        "--max-nodes",
        type=int,
        default=0,
        metavar="N",
        help="Cap the nodes drawn (0 = each diagram's own default). "
             "Large graphs are truncated with a labelled marker rather than "
             "silently trimmed",
    )
    add_common_arguments(parser)
    return parser


def _render(args, ctx: AnalysisContext) -> str:
    graph = build_graph(ctx)
    cap = {"max_nodes": args.max_nodes} if args.max_nodes > 0 else {}

    if args.kind == "layers":
        return layer_diagram(graph, **cap)
    if args.kind == "packages":
        return package_diagram(graph, **cap)
    if args.kind == "components":
        return component_diagram(
            graph, {f.id for f in ctx.walk.files}, title=Path(ctx.root).name
        )

    from ..arch.seams import find_seams

    seams = find_seams(ctx, graph)
    if not seams:
        raise ValueError(
            "no contract-shaped seams found; a seam needs one module declaring "
            "a contract and at least two implementing it"
        )
    if args.seam:
        matches = [s for s in seams if s.contract == args.seam]
        if not matches:
            raise ValueError(
                f"no seam with contract {args.seam!r}; candidates: "
                + ", ".join(s.contract for s in seams[:5])
            )
        chosen = matches[0]
    else:
        chosen = seams[0]
    return seam_diagram(ctx, graph, chosen)


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    root = Path(args.project_path)
    if not root.is_dir():
        print(f"error: not a directory: {root}", file=sys.stderr)
        return EXIT_USAGE

    reporter = Reporter(quiet=args.quiet)
    try:
        ctx = AnalysisContext(root, policy=policy_from_args(args), reporter=reporter)
        mermaid = _render(args, ctx)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except Exception as exc:  # noqa: BLE001 - one message, never a traceback
        print(f"error: diagram failed: {exc}", file=sys.stderr)
        return EXIT_ERROR

    # Markdown gets the fenced block a Mermaid renderer expects; JSON carries
    # the same text as data. Both go through `write_output`, so `-o` works in
    # either mode.
    if args.markdown:
        payload = f"```mermaid\n{mermaid}\n```"
    else:
        payload = dumps(
            {
                "project": Path(ctx.root).name,
                "kind": args.kind,
                "mermaid": mermaid,
            },
            compact=args.compact,
        )
    write_output(payload, args.output, reporter)
    return EXIT_OK
