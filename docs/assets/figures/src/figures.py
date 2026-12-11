#!/usr/bin/env python3
"""README figures for Drydock. Run: python3 docs/assets/figures/src/figures.py

Writes <stem>-light.svg and <stem>-dark.svg into docs/assets/figures/.

The boundary figure is drawn from one real run on this repository:

    python3 -m drydock.cli boundaries . -o boundaries.json

Clusters 11 and 12, the bridge drydock/extract/__init__.py, drydock/mcp.py and
the orphan Tools/builders/oryx_builder.py are as that run reported them. Files
are grouped and only the imports that explain the verdicts are drawn.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from figkit import Fig  # noqa: E402

OUT = Path(__file__).resolve().parent.parent


def boundaries() -> Fig:
    """One boundary analysis: two clusters, the imports across their edges, a bridge, an orphan."""
    f = Fig(
        760, 512,
        "One boundary analysis of this repository, simplified. Cluster 11, drydock/extract with "
        "10 files, imports 8 files in drydock/core and drydock/arch and is rated high extraction "
        "risk. Cluster 12, drydock/extract/rewriters with 7 files, imports nothing outside itself "
        "and is imported only by the bridge file drydock/extract/__init__.py and by "
        "drydock/mcp.py, so it is rated low risk. Tools/builders/oryx_builder.py is an orphan: "
        "it imports no project file and none imports it.",
    )
    f.tag(24, 22, "One run on this repository: 2 of its 14 clusters")
    f.text(736, 22, "python3 -m drydock.cli boundaries .", "ref", "end")

    # Files outside the two clusters.
    f.box(24, 54, 250, 54, "drydock/core/, drydock/arch/", "8 files in other clusters",
          id="core", mono=True)
    f.box(412, 54, 200, 54, "drydock/mcp.py", "in cluster 2", id="mcp", mono=True)

    # Cluster 11.
    f.group(24, 148, 340, 230, id="c11")
    f.tag(36, 167, "cluster 11 · 10 files")
    f.box(40, 184, 190, 122, "drydock/extract/",
          "engine.py, planner.py, cli.py,\n"
          "models.py, packaging.py,\n"
          "report.py and 3 files in tests/",
          id="rest", mono=True)
    f.box(254, 190, 96, 50, "__init__.py", "bridge", id="bridge", mono=True)
    f.text(40, 344, "high extraction risk", "say")
    f.text(40, 362, "9 external deps, 4 external dependents", "ref")

    # Cluster 12.
    f.group(396, 148, 340, 230, id="c12")
    f.tag(724, 167, "cluster 12 · 7 files", anchor="end")
    f.box(412, 190, 110, 50, "__init__.py", id="rinit", mono=True)
    f.box(612, 190, 108, 50, "base.py", id="base", mono=True)
    f.box(412, 256, 308, 62, "drydock/extract/rewriters/",
          "python.py, rust.py, go.py, javascript.py\nand tests/test_extract_rewriters.py",
          id="langs", mono=True)
    f.text(412, 344, "low extraction risk", "say")
    f.text(412, 362, "0 external deps, 2 external dependents", "ref")

    # Imports inside a cluster.
    f.link("bridge", "rest", a_side="l", b_side="r", b_at=(215 - 184) / 122)
    f.link("rinit", "base")
    f.link("langs", "base", a_side="t", b_side="b", a_at=(666 - 412) / 308)

    # Imports across a cluster's edge.
    f.link("rest", "core", a_side="t", b_side="b", a_at=170 / 190, b_at=186 / 250,
           accent=True, label="imports 8 files", label_at=(200, 134, "end"))
    f.link("bridge", "rinit", accent=True)
    f.link("mcp", "rinit", a_side="b", b_side="t", a_at=55 / 200, accent=True)

    # An orphan.
    f.box(24, 404, 250, 54, "Tools/builders/oryx_builder.py", "orphan", kind="ghost",
          id="orphan", mono=True)
    f.text(292, 426, "Imports no project file, and no project file imports it.", "note")
    f.text(292, 444, "The run found 8 orphans.", "note")

    f.text(24, 498, "Orange arrows cross a cluster's edge. The files at their other ends set "
           "the risk.", "say")
    return f


def parts() -> Fig:
    """How the analyzers, the extractor and the catalog fit together."""
    f = Fig(
        760, 362,
        "How Drydock's parts fit. Each run walks the project once and parses each file once. "
        "The ten analyzers read that shared pass and report in JSON or Markdown without changing "
        "the project; context runs seven of them at once. Two commands act on the results: extract "
        "plans a component from a cluster, a seam, a folder or a list of files and writes it as "
        "a package only when given an output directory, and catalog ingest records a project's "
        "architecture facts and components in ~/.drydock so they can be searched later.",
    )
    f.tag(24, 22, "How the parts fit")

    f.box(24, 140, 96, 56, "Project", id="proj")
    f.box(140, 118, 142, 100, "One shared pass", "walk the files, parse each once, resolve imports",
          id="pass")

    f.group(302, 36, 434, 150, "analyzers: read only", id="ga")
    f.box(318, 62, 402, 50,
          "codemap, structure, platforms, interfaces, dependencies, git, security, architecture",
          id="list", mono=True)
    f.box(318, 122, 196, 50, "boundaries", "clusters, bridges, orphans", id="bnd", kind="accent")
    f.box(524, 122, 196, 50, "context", "seven of them in one result", id="ctx")

    f.group(302, 210, 434, 136, "acting on the results", id="gb")
    f.box(318, 240, 196, 92, "extract",
          "plans a cluster, seam, folder or file list; -o writes it as a package", id="ext")
    f.box(524, 240, 196, 92, "catalog",
          "ingest records a project's facts and components in ~/.drydock; search finds them",
          id="cat")

    f.link("proj", "pass")
    f.link("pass", "ga", a_at=0.3, b_at=(150 - 36) / 150)
    f.link("pass", "gb", a_at=0.7, b_at=0.5)
    f.link("bnd", "ext", a_side="b", b_side="t", a_at=0.85, b_at=0.85, label="--cluster N")
    return f


if __name__ == "__main__":
    for name, fn in [("boundaries", boundaries), ("parts", parts)]:
        print(fn().save(OUT / name))
