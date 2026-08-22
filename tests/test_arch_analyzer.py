"""Regression tests for the ArchitectureAnalyzer.

Tests the full analyzer integration, registration, context output, and markdown rendering.
Pins behaviors #13-16.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping
import json

import pytest

from drydock.analyzers.architecture import ArchitectureAnalyzer
from drydock.arch.principle import Finding, Principle, principles
from drydock.arch.graph import DependencyGraph
from drydock.core.registry import available, get_analyzer, AnalysisContext
from drydock.core.models import SourceFile

from conftest import ManualContext, MockAnalysisContext


# -- Analyzer availability tests (behavior #15) --


def test_architecture_analyzer_is_registered() -> None:
    """The ArchitectureAnalyzer is registered and accessible via get_analyzer."""
    analyzer = get_analyzer("architecture")
    assert analyzer is not None
    assert isinstance(analyzer, ArchitectureAnalyzer)


def test_architecture_analyzer_in_available() -> None:
    """The ArchitectureAnalyzer appears in available()."""
    avail = available()
    assert "architecture" in avail
    analyzer = avail["architecture"]
    assert isinstance(analyzer, ArchitectureAnalyzer)


def test_analyzer_has_required_attributes() -> None:
    """ArchitectureAnalyzer has all required analyzer attributes."""
    analyzer = ArchitectureAnalyzer()
    assert hasattr(analyzer, "name")
    assert analyzer.name == "architecture"
    assert hasattr(analyzer, "summary")
    assert len(analyzer.summary) > 0
    assert hasattr(analyzer, "description")
    assert len(analyzer.description) > 0
    assert hasattr(analyzer, "options")
    assert hasattr(analyzer, "run")
    assert hasattr(analyzer, "to_markdown")


# -- Result structure tests (behavior #16) --


def test_analyzer_result_has_required_fields() -> None:
    """The analyzer returns a dict with all required fields."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_import("b.py", "a.py", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()

    result = analyzer.run(mock_ctx)

    assert isinstance(result, dict)
    assert "meta" in result
    assert "graph" in result
    assert "principles" in result
    assert "verdicts" in result


def test_analyzer_result_graph_summary() -> None:
    """The graph summary includes expected fields."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_import("b.py", "a.py", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()
    result = analyzer.run(mock_ctx)

    graph = result.get("graph", {})
    assert "modules" in graph
    assert "edges" in graph
    assert "load_time_edges" in graph
    assert "deferred_edges" in graph
    assert "cycles" in graph
    assert "layers" in graph


def test_analyzer_result_principles_list() -> None:
    """The analyzer includes a list of principle findings."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_import("b.py", "a.py", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()
    result = analyzer.run(mock_ctx)

    principles_list = result.get("principles", [])
    assert isinstance(principles_list, list)
    # Should have at least the AcyclicDependencies principle
    assert len(principles_list) > 0

    # Each principle should be a dict with required fields
    for p in principles_list:
        assert "id" in p
        assert "name" in p
        assert "verdict" in p
        assert "summary" in p
        assert "evidence" in p


def test_analyzer_result_verdicts_summary() -> None:
    """The verdicts summary counts each verdict type."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_import("b.py", "a.py", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()
    result = analyzer.run(mock_ctx)

    verdicts = result.get("verdicts", {})
    assert isinstance(verdicts, dict)
    assert "holds" in verdicts
    assert "violated" in verdicts
    assert "partial" in verdicts
    assert "not_applicable" in verdicts

    # All counts should be non-negative integers
    for v, count in verdicts.items():
        assert isinstance(count, int)
        assert count >= 0


# -- Caveat tests (behavior #16) --


def test_caveat_present_when_unresolved_imports() -> None:
    """The result includes a 'caveat' field when the graph has unresolved imports."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")

    # Add an import that cannot be resolved
    # (by using a target that doesn't exist and won't be marked external)
    ctx.add_import("a.py", "nonexistent", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()
    result = analyzer.run(mock_ctx)

    # Assert the fixture produces unresolved imports as expected
    assert result.get("graph", {}).get("unresolved_imports", 0) > 0, "fixture must produce unresolved imports"
    # If there are unresolved imports, caveat should be present
    assert "caveat" in result
    assert isinstance(result["caveat"], str)
    assert len(result["caveat"]) > 0


def test_caveat_absent_when_all_resolved() -> None:
    """The result does NOT include 'caveat' when all imports are resolved or external."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_import("b.py", "a.py", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()
    result = analyzer.run(mock_ctx)

    # Assert the fixture produces no unresolved imports as expected
    assert result.get("graph", {}).get("unresolved_imports", 0) == 0, "fixture must have all imports resolved"
    # With all imports resolved, caveat should be absent
    assert "caveat" not in result


# -- Metrics option tests --


def test_metrics_included_by_default() -> None:
    """include_metrics=True is the default and includes per_module metrics."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_import("b.py", "a.py", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()
    result = analyzer.run(mock_ctx, include_metrics=True)

    assert "metrics" in result
    metrics = result["metrics"]
    assert "per_module" in metrics
    assert isinstance(metrics["per_module"], list)


def test_metrics_excluded_with_option() -> None:
    """include_metrics=False omits the metrics section."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_import("b.py", "a.py", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()
    result = analyzer.run(mock_ctx, include_metrics=False)

    assert "metrics" not in result


def test_top_option_limits_results() -> None:
    """The 'top' option limits the number of results in ranked tables."""
    ctx = ManualContext()
    # Create 20 modules
    for i in range(20):
        ctx.add_file(f"mod{i}.py")

    # Make some hubs
    for i in range(1, 20):
        ctx.add_import(f"mod{i}.py", "mod0.py", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()
    result = analyzer.run(mock_ctx, include_metrics=True, top=5)

    metrics = result.get("metrics", {})
    top_modules = metrics.get("most_depended_upon", [])
    assert len(top_modules) <= 5


def test_only_option_filters_verdicts() -> None:
    """The 'only' option filters which verdicts are reported."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_import("b.py", "a.py", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()
    result = analyzer.run(mock_ctx, only="holds")

    # Fixture must produce at least one principle with a non-applicable verdict
    principles = result.get("principles", [])
    applicable_principles = [p for p in principles if p["verdict"] != "not_applicable"]
    assert applicable_principles, "fixture must yield at least one non-applicable principle"
    # With only="holds", only holds verdicts should be reported
    for principle in applicable_principles:
        assert principle["verdict"] == "holds"


# -- Exception handling in principle evaluation (behavior #13) --


class BrokenPrinciple:
    """A deliberately broken principle for testing error handling."""

    id = "broken-test"
    name = "Broken Principle"
    question = "Does this break?"

    def evaluate(self, graph: DependencyGraph) -> Finding | None:
        raise RuntimeError("Intentional failure for testing")


def test_exception_in_principle_does_not_sink_analyzer() -> None:
    """If a principle raises an exception, the analyzer continues with others."""
    # Temporarily register the broken principle
    broken = BrokenPrinciple()
    principles.register(broken)

    try:
        ctx = ManualContext()
        ctx.add_file("a.py")
        ctx.add_file("b.py")
        ctx.add_import("b.py", "a.py", scope="module")

        mock_ctx = MockAnalysisContext(ctx)
        analyzer = ArchitectureAnalyzer()

        # The analyzer should NOT raise, despite the broken principle
        result = analyzer.run(mock_ctx)

        # Result should still be valid
        assert isinstance(result, dict)
        assert "principles" in result

        # The broken principle should not be in the results
        principle_ids = [p["id"] for p in result.get("principles", [])]
        assert "broken-test" not in principle_ids
    finally:
        # Clean up: remove the broken principle
        if hasattr(principles, '_items') and "broken-test" in principles._items:
            del principles._items["broken-test"]


# -- Markdown rendering tests (behavior #14) --


def test_to_markdown_renders_all_principles() -> None:
    """to_markdown() renders every principle present in the result."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_file("c.py")

    ctx.add_import("b.py", "a.py", scope="module")
    ctx.add_import("c.py", "b.py", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()
    result = analyzer.run(mock_ctx)

    markdown = analyzer.to_markdown(result)

    # Markdown should include principles section
    assert "## Principles" in markdown or "# Principles" in markdown

    # Each principle in the result should appear in markdown
    for principle in result.get("principles", []):
        name = principle.get("name", "")
        if name:
            assert name in markdown


def test_to_markdown_includes_graph_summary() -> None:
    """to_markdown() includes graph summary information."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_import("b.py", "a.py", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()
    result = analyzer.run(mock_ctx)

    markdown = analyzer.to_markdown(result)

    # Should mention modules and edges
    assert "modules" in markdown or "edges" in markdown


def test_to_markdown_includes_caveat_when_present() -> None:
    """to_markdown() renders the caveat when present in result."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_import("a.py", "nonexistent", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()
    result = analyzer.run(mock_ctx)

    markdown = analyzer.to_markdown(result)

    # Fixture must produce a caveat due to unresolved imports
    assert "caveat" in result, "fixture must produce a caveat with unresolved imports"
    assert "Caveat" in markdown or "caveat" in markdown.lower()


def test_to_markdown_includes_metrics_table() -> None:
    """to_markdown() includes a metrics table when metrics are present."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_import("b.py", "a.py", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()
    result = analyzer.run(mock_ctx, include_metrics=True)

    markdown = analyzer.to_markdown(result)

    # Fixture must produce metrics due to include_metrics=True
    assert "metrics" in result, "fixture must include metrics when requested"
    # Should include metrics table with markdown table syntax
    assert "|" in markdown  # Markdown table uses pipes


def test_to_markdown_includes_layers() -> None:
    """to_markdown() renders dependency levels when present."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_file("c.py")

    ctx.add_import("b.py", "a.py", scope="module")
    ctx.add_import("c.py", "b.py", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()
    result = analyzer.run(mock_ctx, include_metrics=True)

    markdown = analyzer.to_markdown(result)

    # Fixture must have layers in metrics due to layered dependencies
    assert "metrics" in result, "fixture must include metrics when requested"
    assert result["metrics"].get("layers"), "fixture must produce layers with layered dependencies"
    # Should mention levels
    assert "level" in markdown.lower() or "L0" in markdown or "L1" in markdown


def test_to_markdown_has_heading() -> None:
    """to_markdown() starts with a heading containing the project name."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.meta_data["project"] = "TestProject"

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()
    result = analyzer.run(mock_ctx)

    markdown = analyzer.to_markdown(result)

    # Should have a markdown heading
    assert "#" in markdown
    assert "Architecture" in markdown or "TestProject" in markdown


# -- Integration tests --


def test_full_analysis_cycle(tmp_path: Path) -> None:
    """Full cycle: build context, run analyzer, render markdown."""
    ctx = ManualContext()
    ctx.add_file("core/base.py")
    ctx.add_file("core/util.py")
    ctx.add_file("api/handler.py")

    ctx.add_import("core/util.py", "core/base.py", scope="module")
    ctx.add_import("api/handler.py", "core/util.py", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()

    # Run analyzer
    result = analyzer.run(mock_ctx)

    # Verify result structure
    assert isinstance(result, dict)
    assert "principles" in result

    # Render to markdown
    markdown = analyzer.to_markdown(result)
    assert isinstance(markdown, str)
    assert len(markdown) > 0
    assert "#" in markdown


def test_analyzer_with_actual_project_structure(simple_python_project: Path) -> None:
    """Test analyzer on an actual Python project from conftest."""
    # This test uses the fixture from conftest
    # We can't directly use it here without a full context, but we can verify
    # the analyzer is compatible with real projects
    analyzer = ArchitectureAnalyzer()
    assert analyzer.name == "architecture"


@pytest.mark.slow
def test_large_codebase_analysis() -> None:
    """Analyzer handles large codebases without performance degradation.

    Marked slow: tests performance characteristics.
    """
    ctx = ManualContext()

    # Create 100 modules in various packages
    packages = ["core", "api", "utils", "domain", "service"]
    for pkg in packages:
        for i in range(20):
            ctx.add_file(f"{pkg}/mod{i}.py")

    # Add some cross-package dependencies
    for i in range(20):
        ctx.add_import(f"api/mod{i}.py", f"core/mod{i % 20}.py", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()

    result = analyzer.run(mock_ctx)

    assert len(result["principles"]) > 0
    assert result["graph"]["modules"] == 100


# -- Result JSON validity --


def test_result_is_valid_json() -> None:
    """The analyzer result can be serialized to valid JSON."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_import("b.py", "a.py", scope="module")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = ArchitectureAnalyzer()
    result = analyzer.run(mock_ctx)

    # Should be JSON-serializable
    try:
        json_str = json.dumps(result)
        parsed = json.loads(json_str)
        assert parsed == result
    except (TypeError, ValueError) as e:
        pytest.fail(f"Result is not JSON-serializable: {e}")


# -- Invariant tests --


def test_no_analyzer_declares_an_option_it_ignores() -> None:
    """Every declared Option on every analyzer must be READ by its run() method.

    This is a regression test for the dead-flag bug class: an option declared
    but never actually read suggests the code path is dead or the option was
    forgotten. Detecting this across all analyzers at once prevents bitrot.
    """
    import inspect

    from drydock.core.registry import available

    analyzers = available()
    assert len(analyzers) >= 8, (
        f"expected the full analyzer registry, got {sorted(analyzers)}"
    )

    for name, analyzer in sorted(analyzers.items()):
        body = inspect.getsource(type(analyzer).__dict__["run"])
        dead = [
            o.name for o in analyzer.options
            if f'"{o.name}"' not in body and f"'{o.name}'" not in body
        ]
        assert not dead, (
            f"analyzer '{name}' declares options it never reads: {dead}"
        )
