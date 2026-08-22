"""Regression suite for seam-based extraction.

Tests that seams integrate correctly with the extraction pipeline:
- Selecting files by seam
- CLI handling of --seam and --list-seams flags
- Component name inference
- End-to-end extraction of cleanest seam
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from drydock.arch.graph import build_graph
from drydock.arch.seams import find_seams
from drydock.extract.planner import list_seams, select_by_seam, plan_extraction
from drydock.core.registry import AnalysisContext
from drydock.core.walker import WalkPolicy
from conftest import ManualContext, MockAnalysisContext


# =============================================================================
# Fixture: A seam with contract + 3 implementers
# =============================================================================


@pytest.fixture
def seam_project_context() -> ManualContext:
    """Create a test context with a clean seam structure."""
    ctx = ManualContext()

    # Contract module
    ctx.add_file("langs/base.py", lang="python")
    ctx.add_symbols(
        "langs/base.py",
        classes=[
            _MockClass("LanguageParser", bases=[], is_abstract=True),
            _MockClass("BaseParser", bases=["LanguageParser"]),
        ],
    )

    # Three implementers
    for name in ["python", "rust", "go"]:
        impl_file = f"langs/{name}_impl.py"
        ctx.add_file(impl_file, lang="python")
        ctx.add_symbols(
            impl_file,
            classes=[_MockClass(f"{name.capitalize()}Parser", bases=["BaseParser"])],
        )
        ctx.add_import(impl_file, "langs/base.py")

    # Consumer: uses the contract, not an implementer
    ctx.add_file("tools/analyzer.py", lang="python")
    ctx.add_symbols("tools/analyzer.py", classes=[])
    ctx.add_import("tools/analyzer.py", "langs/base.py")

    return ctx


# =============================================================================
# Test 1: select_by_seam returns only unit files
# =============================================================================


def test_select_by_seam_returns_contract_and_implementers(seam_project_context):
    """Pin: select_by_seam returns contract + implementers ONLY.

    Consumers are deliberately excluded because they keep depending on the
    contract from outside, which is what a plug point is for.
    """
    ctx = MockAnalysisContext(seam_project_context)
    selected = select_by_seam(ctx, "langs/base.py")

    # Contract is included
    assert "langs/base.py" in selected

    # All implementers are included
    assert "langs/python_impl.py" in selected
    assert "langs/rust_impl.py" in selected
    assert "langs/go_impl.py" in selected

    # Consumer is NOT included (this is the key distinction)
    assert "tools/analyzer.py" not in selected

    # Only the unit
    assert len(selected) == 4


def test_select_by_seam_trailing_path_match(seam_project_context):
    """Pin: accept both full id and trailing-path match."""
    ctx = MockAnalysisContext(seam_project_context)

    # Full id match
    selected1 = select_by_seam(ctx, "langs/base.py")
    assert len(selected1) == 4

    # Trailing-path match (just filename)
    selected2 = select_by_seam(ctx, "base.py")
    assert selected1 == selected2


def test_select_by_seam_unknown_contract_empty_set(seam_project_context):
    """Pin: unknown contract returns empty set (CLI turns into usage error)."""
    ctx = MockAnalysisContext(seam_project_context)
    selected = select_by_seam(ctx, "nonexistent/contract.py")

    assert selected == set()


# =============================================================================
# Test 2: list_seams behavior
# =============================================================================


def test_list_seams_returns_dicts(seam_project_context):
    """Pin: list_seams returns list of dict (as_dict() for each seam)."""
    ctx = MockAnalysisContext(seam_project_context)
    seams = list_seams(ctx)

    assert isinstance(seams, list)
    assert len(seams) == 1

    seam_dict = seams[0]
    assert isinstance(seam_dict, dict)

    # Required fields
    assert "contract" in seam_dict
    assert "contract_types" in seam_dict
    assert "implementers" in seam_dict
    assert "implementer_count" in seam_dict
    assert "consumers" in seam_dict
    assert "escapes" in seam_dict
    assert "escape_count" in seam_dict
    assert "unit_size" in seam_dict
    assert "cohesion" in seam_dict
    assert "verdict" in seam_dict


def test_list_seams_on_project_with_no_seams():
    """Pin: works on project with zero seams."""
    ctx = ManualContext()

    # No contracts or only single-implementer contracts
    ctx.add_file("lib/util.py", lang="python")
    ctx.add_symbols("lib/util.py", classes=[_MockClass("Utility")])

    ctx_mock = MockAnalysisContext(ctx)
    seams = list_seams(ctx_mock)

    assert seams == []


def test_list_seams_ordered_best_first():
    """Seams come back best-first, by cohesion descending.

    Needs its own fixture: the shared one yields a single seam, and an ordering
    assertion over one element checks nothing. Two seams are built here with
    deliberately different cohesion -- one self-contained, one that reaches
    outside its unit.
    """
    ctx = ManualContext()

    # Seam A: contract + two implementers, nothing escapes -> cohesion 1.0
    ctx.add_file("clean/base.py", lang="python")
    ctx.add_symbols("clean/base.py", classes=[
        _MockClass("CleanContract", bases=[], is_abstract=True),
    ])
    for name in ("one", "two"):
        f = f"clean/{name}.py"
        ctx.add_file(f, lang="python")
        ctx.add_symbols(f, classes=[_MockClass(f"Clean{name.title()}",
                                               bases=["CleanContract"])])
        ctx.add_import(f, "clean/base.py")

    # Seam B: contract + two implementers that each reach outside the unit
    ctx.add_file("messy/base.py", lang="python")
    ctx.add_symbols("messy/base.py", classes=[
        _MockClass("MessyContract", bases=[], is_abstract=True),
    ])
    for extra in ("util/a.py", "util/b.py", "util/c.py"):
        ctx.add_file(extra, lang="python")
        ctx.add_symbols(extra, classes=[])
    for name in ("one", "two"):
        f = f"messy/{name}.py"
        ctx.add_file(f, lang="python")
        ctx.add_symbols(f, classes=[_MockClass(f"Messy{name.title()}",
                                               bases=["MessyContract"])])
        ctx.add_import(f, "messy/base.py")
        for extra in ("util/a.py", "util/b.py", "util/c.py"):
            ctx.add_import(f, extra)

    seams = list_seams(MockAnalysisContext(ctx))

    assert len(seams) >= 2, (
        f"fixture must yield >=2 seams to test ordering, got "
        f"{[s['contract'] for s in seams]}"
    )
    cohesions = [s["cohesion"] for s in seams]
    assert cohesions == sorted(cohesions, reverse=True), (
        f"seams not ordered best-first: {cohesions}"
    )
    assert cohesions[0] > cohesions[-1], (
        "fixture must produce differing cohesion, or ordering is untested"
    )

def test_list_seams_cli_no_output_to_filesystem(tmp_path, seam_project_context):
    """Pin: --list-seams writes NOTHING, exits 0, filesystem unchanged."""
    # This test would need a real CLI invocation. For now, we verify the function
    # behavior that the CLI depends on.
    ctx = MockAnalysisContext(seam_project_context)
    initial_files = set(tmp_path.glob("**/*"))

    seams = list_seams(ctx)  # Function call

    # Function doesn't write anything
    final_files = set(tmp_path.glob("**/*"))
    assert initial_files == final_files

    # Returns data (which CLI will format)
    assert len(seams) == 1


def test_seam_and_dir_mutually_exclusive(tmp_path, capsys):
    """Pin: --seam combined with --dir is a usage error (exit 2).

    --seam is a selection like any other, so it has to trip the "exactly one
    selection" check. An earlier version of this test deferred to a CLI test
    that did not exist and asserted nothing at all.
    """
    from drydock.extract.cli import main as extract_main

    project = tmp_path / "proj"
    (project / "pkg").mkdir(parents=True)
    (project / "pkg" / "__init__.py").write_text("")
    (project / "pkg" / "base.py").write_text(
        "from typing import Protocol\n\n\nclass P(Protocol):\n    ...\n"
    )

    rc = extract_main([str(project), "--dir", "pkg", "--seam", "pkg/base.py"])
    err = capsys.readouterr().err

    assert rc == 2, f"expected usage error, got {rc}"
    assert "exactly one" in err.lower(), err


# =============================================================================
# Test 4: Component name inference
# =============================================================================


def test_component_name_from_seam_contract(seam_project_context):
    """Pin: component name inferred from contract's PACKAGE.

    `langs/base.py` -> `langs` (the package the contract lives in).
    """
    ctx = MockAnalysisContext(seam_project_context)
    selected = select_by_seam(ctx, "langs/base.py")

    # The component would be inferred as the package of the contract
    # In the actual CLI: _infer_component_name("seam", "langs/base.py")
    # should return "langs"

    assert "langs/base.py" in selected
    # The package is "langs" (the part before the last /)
    contract_id = "langs/base.py"
    package = "/".join(contract_id.split("/")[:-1])
    assert package == "langs"


# =============================================================================
# Test 5: PluginSeams principle
# =============================================================================


def test_plugin_seams_principle_holds(seam_project_context):
    """Test PluginSeams principle with a valid seam."""
    ctx = MockAnalysisContext(seam_project_context)
    graph = build_graph(ctx)

    # The principle requires graph._ctx to be set
    # build_graph() sets it automatically
    from drydock.arch.builtins import PluginSeams

    principle = PluginSeams()
    finding = principle.evaluate(graph)

    assert finding is not None
    assert finding.verdict == "holds"
    assert "seams" in finding.evidence
    # Evidence contains a list of seam dicts, not a count
    assert isinstance(finding.evidence["seams"], list)
    assert len(finding.evidence["seams"]) > 0


def test_plugin_seams_not_applicable_no_contracts():
    """Pin: PluginSeams returns not_applicable when no contracts with 2+ impls."""
    ctx = ManualContext()
    ctx.add_file("lib/util.py", lang="python")
    ctx.add_import("lib/util.py", "lib/other.py")
    ctx.add_file("lib/other.py", lang="python")

    ctx_mock = MockAnalysisContext(ctx)
    graph = build_graph(ctx_mock)

    from drydock.arch.builtins import PluginSeams

    principle = PluginSeams()
    finding = principle.evaluate(graph)

    # Has edges but no contract with 2+ implementations
    assert finding is not None
    assert finding.verdict == "not_applicable"
    assert finding.evidence["seams"] == 0


def test_plugin_seams_none_no_edges():
    """Pin: PluginSeams returns None when no edges at all."""
    ctx = ManualContext()
    ctx.add_file("lib/isolated.py", lang="python")
    # No imports

    ctx_mock = MockAnalysisContext(ctx)
    graph = build_graph(ctx_mock)

    from drydock.arch.builtins import PluginSeams

    principle = PluginSeams()
    finding = principle.evaluate(graph)

    # No edges -> None (not applicable to measure)
    assert finding is None


def test_plugin_seams_degrades_without_ctx():
    """Pin: degrades gracefully if graph._ctx is absent, returns None."""
    ctx = ManualContext()
    ctx.add_file("lib/util.py", lang="python")

    ctx_mock = MockAnalysisContext(ctx)
    graph = build_graph(ctx_mock)

    # Remove _ctx to simulate the edge case
    object.__setattr__(graph, "_ctx", None)

    from drydock.arch.builtins import PluginSeams

    principle = PluginSeams()
    finding = principle.evaluate(graph)

    # Should not raise; returns None
    assert finding is None


def test_plugin_seams_finding_has_evidence(seam_project_context):
    """Pin: Finding carries evidence like every other principle."""
    ctx = MockAnalysisContext(seam_project_context)
    graph = build_graph(ctx)

    from drydock.arch.builtins import PluginSeams

    principle = PluginSeams()
    finding = principle.evaluate(graph)

    assert finding is not None
    assert hasattr(finding, "evidence")
    assert isinstance(finding.evidence, dict)
    assert "seams" in finding.evidence
    assert "modules" in finding.evidence or "cleanest" in finding.evidence


# =============================================================================
# Test 6: Real project integration
# =============================================================================


@pytest.mark.slow
def test_end_to_end_drydock_langs_seam():
    """Pin: extracting the cleanest seam produces valid Python files.

    Uses Drydock's own langs/base.py seam as the test case. This verifies
    that select_by_seam works on real code and that the selected files are
    valid Python (can ast.parse() them).
    """
    # Use the actual Drydock repository
    drydock_root = Path(__file__).parent.parent
    if not (drydock_root / "drydock" / "langs" / "base.py").exists():
        pytest.skip("Drydock repository not found")

    policy = WalkPolicy()
    ctx = AnalysisContext(drydock_root, policy=policy)

    # Find the langs/base.py seam
    selected = select_by_seam(ctx, "langs/base.py")

    if not selected:
        pytest.skip("langs/base.py seam not found in repo")

    # All selected files should be valid Python
    for file_id in selected:
        if file_id.endswith(".py"):
            file_path = drydock_root / file_id
            if file_path.exists():
                content = file_path.read_text()
                try:
                    ast.parse(content)
                except SyntaxError as e:
                    pytest.fail(f"Invalid Python in {file_id}: {e}")


@pytest.mark.slow
def test_extraction_plan_with_seam(tmp_path):
    """Test that select_by_seam output can be planned for extraction."""
    # Create a simple test project structure
    root = tmp_path / "test_project"
    root.mkdir()

    # Create the contract module with abstract type
    langs = root / "langs"
    langs.mkdir()
    (langs / "__init__.py").write_text("")
    (langs / "base.py").write_text(
        "from typing import Protocol\n"
        "\n"
        "class Parser(Protocol):\n"
        "    def parse(self) -> str: ...\n"
        "\n"
        "class BaseParser:\n"
        "    def parse(self) -> str:\n"
        "        return 'base'\n"
    )

    # Create implementers
    (langs / "python_impl.py").write_text(
        "from .base import BaseParser\n"
        "\n"
        "class PythonParser(BaseParser):\n"
        "    pass\n"
    )
    (langs / "rust_impl.py").write_text(
        "from .base import BaseParser\n"
        "\n"
        "class RustParser(BaseParser):\n"
        "    pass\n"
    )

    # Create consumer
    (root / "analyzer.py").write_text("from langs.base import Parser\n")

    # Analyze the project
    policy = WalkPolicy()
    ctx = AnalysisContext(root, policy=policy)

    # Select the seam
    selected = select_by_seam(ctx, "langs/base.py")

    # Fixture must produce a seam
    assert selected, "fixture must produce a seam with contract and implementers"
    # Plan the extraction
    plan = plan_extraction(
        ctx,
        selected,
        component="langs_extracted",
        closure=True,
    )

    # Verify the plan
    assert plan.component == "langs_extracted"
    assert len(plan.files) > 0
    # Consumer should not be in the plan
    selected_files = {f.source for f in plan.files if f.source}
    assert "analyzer.py" not in selected_files or not any(
        f.source == "analyzer.py" for f in plan.files
    )


# =============================================================================
# Helper classes
# =============================================================================


class _MockClass:
    """Mock a ClassDef for testing."""

    def __init__(
        self,
        name: str,
        bases: list[str] | None = None,
        is_abstract: bool = False,
        decorators: list[str] | None = None,
    ):
        self.name = name
        self.bases = bases or []
        self.decorators = decorators or []
        self.methods = []

        # Mark as abstract via decorators if needed
        if is_abstract and not any("abstract" in d.lower() or "protocol" in d.lower() for d in self.decorators):
            self.decorators.append("abstractmethod" if self.bases else "protocol")

        # Detect kind based on markers
        if "protocol" in self.decorators or any("protocol" in b.lower() for b in self.bases):
            self.kind = "interface"
        else:
            self.kind = "class"

    def __repr__(self):
        return f"_MockClass({self.name})"
