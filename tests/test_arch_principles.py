"""Regression tests for architectural principles.

Tests that every principle returns findings with evidence, handles edge cases,
and produces deterministic results. Pins behaviors #9-14.
"""

from __future__ import annotations

from pathlib import Path
import json

import pytest

from drydock.arch.graph import DependencyGraph
from drydock.arch.principle import Finding, principles
from drydock.arch.builtins import (
    AcyclicDependencies, Layering, StableDependencies, StableAbstractions,
    DependencyInversion, NoGodModules, TestsUsePublicSurface
)
from drydock.core.models import SourceFile, Class

# Import test helpers from conftest
from conftest import ManualContext, MockAnalysisContext


# -- Fixture: Build a graph from context --


def build_test_graph(ctx: ManualContext) -> DependencyGraph:
    """Helper to build a graph from a manual context."""
    mock_ctx = MockAnalysisContext(ctx)
    from drydock.arch.graph import build_graph
    return build_graph(mock_ctx)


# -- Finding evidence tests (behavior #9, #10) --


def test_acyclic_dependencies_always_has_evidence() -> None:
    """Every Finding from AcyclicDependencies carries non-empty evidence."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_import("a.py", "b.py", scope="module")

    graph = build_test_graph(ctx)
    principle = AcyclicDependencies()
    finding = principle.evaluate(graph)

    assert finding is not None
    assert isinstance(finding.evidence, dict)
    assert len(finding.evidence) > 0
    assert "load_time_cycles" in finding.evidence
    assert "load_time_edges" in finding.evidence


def test_layering_always_has_evidence() -> None:
    """Every Finding from Layering has evidence."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_file("c.py")
    ctx.add_import("b.py", "a.py", scope="module")
    ctx.add_import("c.py", "b.py", scope="module")

    graph = build_test_graph(ctx)
    principle = Layering()
    finding = principle.evaluate(graph)

    assert finding is not None, "fixture with layered dependencies must produce a finding"
    assert isinstance(finding.evidence, dict)
    assert len(finding.evidence) > 0
    assert "levels" in finding.evidence


def test_stable_dependencies_has_evidence() -> None:
    """Every Finding from StableDependencies has evidence."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_import("b.py", "a.py", scope="module")

    graph = build_test_graph(ctx)
    principle = StableDependencies()
    finding = principle.evaluate(graph)

    assert finding is not None, "fixture with dependencies must produce a finding"
    assert isinstance(finding.evidence, dict)
    assert len(finding.evidence) > 0
    assert "edges" in finding.evidence


def test_stable_abstractions_has_evidence() -> None:
    """Every Finding from StableAbstractions has evidence."""
    ctx = ManualContext()
    ctx.add_file("lib.py")

    abstract = Class(
        name="BaseService",
        kind="class",
        bases=("Protocol",),
        decorators=(),
        line=1,
        methods=(),
        class_methods=(),
        properties=(),
    )
    ctx.add_symbols("lib.py", [abstract])

    graph = build_test_graph(ctx)
    principle = StableAbstractions()
    finding = principle.evaluate(graph)

    assert finding is not None, "fixture with abstract class must produce a finding"
    assert isinstance(finding.evidence, dict)
    assert len(finding.evidence) > 0


def test_dependency_inversion_has_evidence() -> None:
    """Every Finding from DependencyInversion has evidence."""
    ctx = ManualContext()
    # Create package structure: hub package with multiple modules
    ctx.add_file("hub/__init__.py")
    ctx.add_file("hub/base.py")

    # Create multiple client packages to ensure Afferent Coupling >= 3
    for i in range(4):
        ctx.add_file(f"client{i}/__init__.py")
        ctx.add_file(f"client{i}/impl.py")
        # Make them depend on hub package
        ctx.add_import(f"client{i}/impl.py", "hub/base.py")

    # Add abstract types to the hub to satisfy the contract check
    abstract = Class(
        name="Contract",
        kind="class",
        bases=("Protocol",),
        decorators=(),
        line=1,
    )
    ctx.add_symbols("hub/base.py", [abstract])

    graph = build_test_graph(ctx)
    principle = DependencyInversion()
    finding = principle.evaluate(graph)

    assert finding is not None, "fixture with hub package and client dependencies must produce a finding"
    assert isinstance(finding.evidence, dict)
    assert len(finding.evidence) > 0
    assert "hubs" in finding.evidence


def test_no_god_modules_has_evidence() -> None:
    """Every Finding from NoGodModules has evidence."""
    ctx = ManualContext()
    # Create enough modules for the principle to run
    for i in range(10):
        ctx.add_file(f"mod{i}.py")

    graph = build_test_graph(ctx)
    principle = NoGodModules()
    finding = principle.evaluate(graph)

    assert finding is not None, "fixture with 10 modules must produce a finding"
    assert isinstance(finding.evidence, dict)
    assert len(finding.evidence) > 0
    assert "modules" in finding.evidence


def test_tests_use_public_surface_has_evidence() -> None:
    """Every Finding from TestsUsePublicSurface has evidence."""
    ctx = ManualContext()
    ctx.add_file("module.py", role="source")
    ctx.add_file("test_module.py", role="test")
    ctx.add_import("test_module.py", "module.py", scope="module")

    graph = build_test_graph(ctx)
    principle = TestsUsePublicSurface()
    finding = principle.evaluate(graph)

    assert finding is not None, "fixture with test and source modules must produce a finding"
    assert isinstance(finding.evidence, dict)
    assert len(finding.evidence) > 0
    assert "test_modules" in finding.evidence


# -- Derived="deterministic" tests (behavior #10) --


def test_all_builtin_findings_are_deterministic() -> None:
    """Every built-in principle that returns a Finding has derived='deterministic'."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_file("c.py")
    ctx.add_import("b.py", "a.py", scope="module")
    ctx.add_import("c.py", "b.py", scope="module")

    # Add types to satisfy abstractness principle
    abstract = Class(
        name="Contract",
        kind="class",
        bases=("Protocol",),
        decorators=(),
        line=1,
    )
    ctx.add_symbols("a.py", [abstract])

    graph = build_test_graph(ctx)

    builtins = [
        AcyclicDependencies(), Layering(), StableDependencies(), StableAbstractions(),
        DependencyInversion(), NoGodModules(), TestsUsePublicSurface(),
    ]

    findings_collected = []
    for principle in builtins:
        finding = principle.evaluate(graph)
        if finding is not None:
            findings_collected.append((principle, finding))
            assert finding.derived == "deterministic", (
                f"{principle.id} returned derived={finding.derived}, expected 'deterministic'"
            )

    assert findings_collected, "fixture must produce at least one finding from the builtin principles"


# -- Determinism tests (behavior #11) --


def test_architecture_analysis_deterministic(tmp_path: Path) -> None:
    """Running the analysis twice on the same graph yields identical JSON output."""
    ctx = ManualContext()
    for i in range(5):
        ctx.add_file(f"mod{i}.py")

    for i in range(1, 5):
        ctx.add_import(f"mod{i}.py", f"mod{i-1}.py", scope="module")

    graph1 = build_test_graph(ctx)
    graph2 = build_test_graph(ctx)

    # Evaluate all principles on both graphs
    principles_inst = [
        AcyclicDependencies(), Layering(), StableDependencies(), StableAbstractions(),
        DependencyInversion(), NoGodModules(), TestsUsePublicSurface(),
    ]

    findings1 = []
    findings2 = []

    for p in principles_inst:
        f1 = p.evaluate(graph1)
        f2 = p.evaluate(graph2)
        if f1 is not None:
            findings1.append(f1)
        if f2 is not None:
            findings2.append(f2)

    # Convert to JSON and compare (ignoring elapsed_ms)
    def to_json(f: Finding) -> str:
        d = f.as_dict()
        # Remove any timing information
        d.pop("elapsed_ms", None)
        return json.dumps(d, sort_keys=True)

    json1 = [to_json(f) for f in findings1]
    json2 = [to_json(f) for f in findings2]

    assert json1 == json2, "Findings differ between runs"


# -- None/not_applicable tests (behavior #12) --


def test_principle_returns_none_for_small_graph() -> None:
    """Principles return None when there's no signal; None is not rendered."""
    ctx = ManualContext()
    # Single file: no dependencies, not enough signal
    ctx.add_file("lonely.py")

    graph = build_test_graph(ctx)

    # NoGodModules returns None for small graphs
    principle = NoGodModules()
    finding = principle.evaluate(graph)
    assert finding is None


def test_principle_returns_not_applicable_verdict() -> None:
    """When a principle returns not_applicable, it's still in findings but marked as such."""
    ctx = ManualContext()
    # Need at least 3 modules for Layering to return a finding
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_file("c.py")
    # But no dependencies to keep it simple and at depth level 0
    # (which should make it not_applicable)

    graph = build_test_graph(ctx)

    # Layering returns not_applicable for graphs with scattered modules or minimal structure
    principle = Layering()
    finding = principle.evaluate(graph)

    assert finding is not None, "fixture with 3 modules must produce a finding for layering principle"
    assert finding.verdict == "not_applicable"


# -- Violation lists are populated --


def test_acyclic_dependencies_violations_populated_on_cycle() -> None:
    """When cycles are detected, violations list is populated."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")

    ctx.add_import("a.py", "b.py", scope="module")
    ctx.add_import("b.py", "a.py", scope="module")

    graph = build_test_graph(ctx)
    principle = AcyclicDependencies()
    finding = principle.evaluate(graph)

    assert finding is not None
    assert finding.verdict == "violated"
    assert len(finding.violations) > 0
    assert "cycle" in finding.violations[0]


def test_stable_dependencies_violations_populated() -> None:
    """A breached Stable Dependencies principle must name its offenders.

    The original fixture pointed every edge from unstable to stable, which is
    the principle HOLDING -- so the test could only ever have asserted that
    nothing was wrong. A breach requires an edge from a MORE stable module to a
    LESS stable one.
    """
    ctx = ManualContext()

    # core is heavily depended upon and depends on little -> low instability
    ctx.add_file("core.py")
    for name in ("a.py", "b.py", "c.py", "d.py"):
        ctx.add_file(name)
        ctx.add_import(name, "core.py", scope="module")

    # volatile depends on much and is depended on by one -> high instability
    ctx.add_file("volatile.py")
    for name in ("x.py", "y.py", "z.py"):
        ctx.add_file(name)
        ctx.add_import("volatile.py", name, scope="module")

    # the offending edge: stable core depends on volatile
    ctx.add_import("core.py", "volatile.py", scope="module")

    graph = build_test_graph(ctx)
    principle = StableDependencies()
    finding = principle.evaluate(graph)

    assert finding is not None, "fixture must produce a finding"

    # The test is named for `violations` being populated, so that is what it
    # has to check. Asserting only "a finding exists with evidence" would pass
    # against an implementation that never populates violations at all.
    assert finding.verdict in ("violated", "partial"), (
        f"fixture is built to breach the principle; got {finding.verdict}"
    )
    assert finding.violations, "a breached principle must name its offenders"
    offender = finding.violations[0]
    assert {"from", "to"} <= set(offender), offender
    assert offender["from_instability"] < offender["to_instability"], (
        "a reported offender must actually depend toward less stability"
    )


# -- Verdict consistency tests --


def test_verdict_is_valid() -> None:
    """All verdict values are from the allowed set."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_import("b.py", "a.py", scope="module")

    graph = build_test_graph(ctx)

    principles_inst = [
        AcyclicDependencies(), Layering(), StableDependencies(), StableAbstractions(),
        DependencyInversion(), NoGodModules(), TestsUsePublicSurface(),
    ]

    valid_verdicts = {"holds", "violated", "partial", "not_applicable"}

    findings_collected = []
    for principle in principles_inst:
        finding = principle.evaluate(graph)
        if finding is not None:
            findings_collected.append(finding)
            assert finding.verdict in valid_verdicts

    assert findings_collected, "fixture must produce at least one finding from the principles"


def test_held_principle_has_holds_verdict() -> None:
    """When a principle holds, verdict is 'holds'."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    # Create simple dependency so we get a finding
    ctx.add_import("b.py", "a.py", scope="module")

    graph = build_test_graph(ctx)
    principle = AcyclicDependencies()
    finding = principle.evaluate(graph)

    # Fixture must produce a finding with edges
    assert finding is not None, "fixture with dependencies must produce a finding"
    assert "load_time_edges" in finding.evidence, "finding must have load_time_edges in evidence"
    assert finding.evidence.get("load_time_edges", 0) > 0, "fixture must have edges"
    assert finding.verdict == "holds"


# -- Summary fields are non-empty --


def test_finding_summary_is_non_empty() -> None:
    """Every Finding has a non-empty summary."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_import("b.py", "a.py", scope="module")

    graph = build_test_graph(ctx)

    principles_inst = [
        AcyclicDependencies(), Layering(), StableDependencies(), StableAbstractions(),
        DependencyInversion(), NoGodModules(), TestsUsePublicSurface(),
    ]

    findings_collected = []
    for principle in principles_inst:
        finding = principle.evaluate(graph)
        if finding is not None:
            findings_collected.append((principle, finding))
            assert len(finding.summary) > 0, f"{principle.id} has empty summary"

    assert findings_collected, "fixture must produce at least one finding from the principles"


@pytest.mark.slow
def test_principle_registry_loads_all_builtins() -> None:
    """The principle registry loads all 7 built-in principles."""
    all_principles = principles.all()
    builtin_ids = {
        "acyclic-dependencies", "layering", "stable-dependencies",
        "stable-abstractions", "dependency-inversion", "no-god-modules",
        "tests-use-public-surface"
    }

    # A loop over an empty collection asserts nothing.
    assert builtin_ids, "nothing to check: builtin_ids was empty"
    for principle_id in builtin_ids:
        assert principle_id in all_principles, f"Built-in principle {principle_id} not loaded"
