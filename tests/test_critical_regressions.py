"""Regressions for the critical and high findings of the 2026-08-22 review.

Every test here failed against the code as it stood before its fix. They are
grouped by the finding they defend rather than by module, because the point of
each one is "this specific bug must not come back".
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

from drydock.analyzers.git_history import GitHistoryAnalyzer
from drydock.analyzers.boundaries import rank_bridges
from drydock.arch.graph import build_graph
from drydock.core.registry import AnalysisContext
from drydock.diagram import mermaid as mermaid_mod


# ---------------------------------------------------------------------------
# Critical: the diagram subsystem was unreachable
# ---------------------------------------------------------------------------


def test_diagram_repo_exists_and_is_importable() -> None:
    """`catalog diagram` imported a function that had never been written.

    The call site sat behind `except ImportError`, which reported "diagram
    module not available" -- blaming a module that was present the whole time.
    """
    assert hasattr(mermaid_mod, "diagram_repo")
    assert callable(mermaid_mod.diagram_repo)


def test_every_declared_diagram_kind_dispatches() -> None:
    """The kind list and the dispatch must not drift apart."""
    from drydock.diagram.cli import KINDS

    assert set(mermaid_mod.DIAGRAM_KINDS) <= set(KINDS)
    for kind in mermaid_mod.DIAGRAM_KINDS:
        assert kind in ("layers", "packages", "seam")


@pytest.mark.parametrize("kind", ["layers", "packages", "components"])
def test_diagram_command_emits_a_mermaid_graph(kind, simple_python_project, capsys) -> None:
    """The whole point: a user can get a diagram out of the tool."""
    from drydock.diagram.cli import main as diagram_main

    assert diagram_main([str(simple_python_project), "--kind", kind, "-q"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["kind"] == kind
    assert payload["mermaid"].startswith("graph "), payload["mermaid"][:80]


def test_diagram_writes_to_output_file_in_markdown_mode(simple_python_project, tmp_path) -> None:
    """`-o` used to be accepted and ignored whenever `--markdown` was passed."""
    from drydock.diagram.cli import main as diagram_main

    dest = tmp_path / "diagram.md"
    assert diagram_main([str(simple_python_project), "-m", "-o", str(dest), "-q"]) == 0
    assert dest.exists(), "-o was accepted and then dropped"
    assert "```mermaid" in dest.read_text()


def test_unknown_diagram_kind_is_rejected(simple_python_project) -> None:
    from drydock.diagram.cli import build_parser

    with pytest.raises(SystemExit):
        build_parser().parse_args([str(simple_python_project), "--kind", "nonsense"])


# ---------------------------------------------------------------------------
# High: identical input must produce identical output
# ---------------------------------------------------------------------------


def _run_in_subprocess(snippet: str, root, seed: str) -> str:
    """Run `snippet` in a fresh interpreter under a specific hash seed.

    Set iteration order is stable *within* one process for the same contents,
    so an in-process loop cannot observe hash-order nondeterminism at all --
    it passes just as happily against the unfixed code. Only separate
    interpreters with different PYTHONHASHSEED values actually exercise it.
    """
    env = {**os.environ, "PYTHONHASHSEED": seed, "DRYDOCK_ROOT": str(root)}
    proc = subprocess.run(
        [sys.executable, "-c", snippet],
        capture_output=True, text=True, env=env, timeout=180,
    )
    assert proc.returncode == 0, proc.stderr[-800:]
    return proc.stdout.strip()


_DEPTHS_SNIPPET = """
import os, json
from drydock.arch.graph import build_graph
from drydock.core.registry import AnalysisContext
g = build_graph(AnalysisContext(os.environ["DRYDOCK_ROOT"]))
print(json.dumps(sorted((m, g.metrics[m].depth) for m in g.modules)))
"""


def test_depths_are_stable_across_hash_seeds(tmp_path) -> None:
    """Set iteration in `_depths` made layer counts flip between runs.

    The memoized cycle break means neighbour order decides which node gets
    depth 0, so a project with a cycle reported a different layer count each
    run. Drydock itself is acyclic, which is why dogfooding never showed it.
    """
    # Dense enough to be sensitive: every module has several neighbours that
    # are themselves in cycles, so which one `resolve` descends into first
    # actually decides the memoized depths. A ring where each node has one
    # neighbour has no order to vary, and such a fixture passes against the
    # unfixed code -- a vacuous test dressed as a regression guard.
    names = [f"mod{i:02d}" for i in range(12)]
    for i, name in enumerate(names):
        targets = [names[(i + step) % len(names)] for step in (1, 3, 5)]
        imports = "".join(f"from {t} import SYM as _{t}\n" for t in targets)
        (tmp_path / f"{name}.py").write_text(f"{imports}\nSYM = {i}\n")

    results = {_run_in_subprocess(_DEPTHS_SNIPPET, tmp_path, seed)
               for seed in ("0", "1", "17", "1000")}

    assert len(results) == 1, f"module depths varied with the hash seed: {results}"


def test_bridge_ranking_is_a_total_order() -> None:
    """Ties used to inherit set-iteration order, so `[:30]` kept a different
    thirty files each run.

    Tested at the ordering itself rather than end-to-end: the whole-analyzer
    version of this passed against the unfixed code on every synthetic project
    I could build, because the nondeterminism only surfaced on a repository
    large enough for the walk order to vary. A test that cannot fail is worse
    than no test, so this pins the property that actually matters -- the sort
    key is total, so the output is a function of the input alone.
    """
    import random

    rows = [{"file": f"pkg/f{i:02d}.py", "total_connections": i % 4} for i in range(40)]
    expected = [r["file"] for r in rank_bridges(rows)]

    for _ in range(8):
        random.shuffle(rows)
        assert [r["file"] for r in rank_bridges(rows)] == expected, (
            "bridge ranking depends on input order, so ties are unstable"
        )


def test_bridge_ranking_puts_the_most_connected_first() -> None:
    """The tie-break must not disturb the primary ordering."""
    rows = [
        {"file": "b.py", "total_connections": 1},
        {"file": "a.py", "total_connections": 9},
    ]
    assert [r["file"] for r in rank_bridges(rows)] == ["a.py", "b.py"]


# ---------------------------------------------------------------------------
# High: the git analyzer inverted its own purpose
# ---------------------------------------------------------------------------


def test_a_quiet_file_is_stable_not_volatile() -> None:
    """The shipped bug, at the unit that caused it.

    `changes / max_changes` meant that when the busiest file in the window had
    3 changes, a file touched *once* scored 0.33, cleared the `> 0.3` bar and
    was reported as "high changes, concentrated risk".
    """
    analyzer = GitHistoryAnalyzer()
    file_changes = {"quiet.py": 1, "also_quiet.py": 1, "busiest.py": 3}
    file_authors = {k: {"solo"} for k in file_changes}

    cats = analyzer._categorize_files(file_changes, file_authors)
    stable = {f for f, _, _ in cats["stable"]}

    assert "quiet.py" in stable, "a file changed once is not volatile"
    assert not cats["volatile"], f"nothing here is volatile: {cats['volatile']}"


def test_churn_categories_are_exhaustive() -> None:
    """The old bands left a dead zone between ratios 0.1 and 0.3."""
    analyzer = GitHistoryAnalyzer()
    file_changes = {f"f{i}.py": i for i in range(1, 30)}
    file_authors = {k: {"a", "b", "c"} for k in file_changes}

    cats = analyzer._categorize_files(file_changes, file_authors)
    counted = sum(len(cats[k]) for k in ("hot", "stable", "volatile", "moderate"))

    assert counted == len(file_changes), (
        f"{len(file_changes) - counted} files fell into no category"
    )


def test_busy_line_never_drops_below_the_floor() -> None:
    """A quiet repo must not manufacture hot files out of one commit each."""
    assert GitHistoryAnalyzer._busy_threshold([1, 1, 1, 1]) >= 5
    assert GitHistoryAnalyzer._busy_threshold([40, 50, 60, 80]) > 5


# ---------------------------------------------------------------------------
# Critical: the suite's cross-cutting invariant must be able to fail
# ---------------------------------------------------------------------------


def test_import_ref_invariant_is_not_swallowed() -> None:
    """`except Exception: pass` around an assert disables the assert.

    Guards the shape rather than the instance: an AssertionError raised inside
    the invariant test's body must reach pytest.
    """
    source = (__import__("pathlib").Path(__file__).parent / "test_langs.py").read_text()
    body = source[source.index("def test_all_import_refs_no_spaces"):]
    body = body[: body.index("class TestLanguageRegistry")]

    assert "except Exception:\n                # Some parsers may fail" not in body
    assert "assert checked" in body, "the invariant lost its vacuity guard"
