"""Regression suite for plugin-seam detection.

Tests the seam detector's ability to find contract-shaped cut points where
modules can be cleanly separated from the codebase. Covers:
- Contract surface detection (all types, not just abstract)
- Implementer vs consumer distinction
- Cohesion calculation
- Verdict classification
- Seam ordering and determinism
"""

from __future__ import annotations

import pytest

from drydock.arch.graph import DependencyGraph, Edge, ModuleMetrics, build_graph
from drydock.arch.seams import Seam, find_seams, _contract_types, _implements
from drydock.core.models import SourceFile
from conftest import ManualContext, MockAnalysisContext


# =============================================================================
# Fixture: Contract surface (Protocol + base + implementations)
# =============================================================================


@pytest.fixture
def contract_with_base_and_impls(tmp_path) -> ManualContext:
    """Fixture: Protocol + base class + 3 subclasses of base.

    This pins that the contract surface includes EVERY type the module declares,
    not just the abstract ones. Real contract modules ship both a Protocol and a
    convenience base that implements it, and implementers derive from the base.
    """
    ctx = ManualContext()

    # Contract module: declares both Protocol and BaseImplementation
    ctx.add_file("langs/base.py", lang="python")
    ctx.add_symbols(
        "langs/base.py",
        classes=[
            _MockClass("LanguageParser", bases=[], is_abstract=True),  # Protocol
            _MockClass("BaseParser", bases=["LanguageParser"]),  # Base implementation
        ],
    )

    # Implementer 1: derives from BaseParser
    ctx.add_file("langs/python_impl.py", lang="python")
    ctx.add_symbols(
        "langs/python_impl.py",
        classes=[_MockClass("PythonParser", bases=["BaseParser"])],
    )
    ctx.add_import("langs/python_impl.py", "langs/base.py")

    # Implementer 2: derives from BaseParser
    ctx.add_file("langs/rust_impl.py", lang="python")
    ctx.add_symbols(
        "langs/rust_impl.py",
        classes=[_MockClass("RustParser", bases=["BaseParser"])],
    )
    ctx.add_import("langs/rust_impl.py", "langs/base.py")

    # Implementer 3: derives from BaseParser
    ctx.add_file("langs/go_impl.py", lang="python")
    ctx.add_symbols(
        "langs/go_impl.py",
        classes=[_MockClass("GoParser", bases=["BaseParser"])],
    )
    ctx.add_import("langs/go_impl.py", "langs/base.py")

    # Consumer: just imports the contract, doesn't implement it
    ctx.add_file("tools/analyzer.py", lang="python")
    ctx.add_symbols("tools/analyzer.py", classes=[])
    ctx.add_import("tools/analyzer.py", "langs/base.py")

    return ctx


# =============================================================================
# Test 1: Contract surface includes ALL types
# =============================================================================


def test_contract_types_includes_protocol_and_base(contract_with_base_and_impls):
    """Pin: contract surface is EVERY type declared, not just abstract.

    When a contract module declares both a Protocol and a base implementation,
    BOTH are part of the contract surface. This allows matching implementers
    that derive from the base, not just the protocol.
    """
    ctx = MockAnalysisContext(contract_with_base_and_impls)
    graph = build_graph(ctx)

    contracts = _contract_types(ctx, graph)

    # The contract module was found
    assert "langs/base.py" in contracts

    # Contract surface includes BOTH the protocol and the base class
    type_names = contracts["langs/base.py"]
    assert "LanguageParser" in type_names
    assert "BaseParser" in type_names
    assert len(type_names) == 2


def test_module_with_no_abstract_types_not_a_contract(tmp_path):
    """Pin: a module with no abstract types is not a contract module.

    A module must declare at least one abstract type to be considered a contract.
    Concrete-only modules do not count.
    """
    ctx = ManualContext()
    ctx.add_file("libs/concrete.py", lang="python")
    ctx.add_symbols("libs/concrete.py", classes=[_MockClass("ConcreteClass", is_abstract=False)])

    ctx.add_file("libs/user.py", lang="python")
    ctx.add_import("libs/user.py", "libs/concrete.py")

    ctx_mock = MockAnalysisContext(ctx)
    graph = build_graph(ctx_mock)
    contracts = _contract_types(ctx_mock, graph)

    # Not recognized as a contract
    assert "libs/concrete.py" not in contracts


# =============================================================================
# Test 2: Implementer vs consumer distinction
# =============================================================================


def test_implements_detects_base_class_derivation(contract_with_base_and_impls):
    """Pin: a module declaring a type derived from contract is an IMPLEMENTER."""
    ctx = MockAnalysisContext(contract_with_base_and_impls)
    graph = build_graph(ctx)

    contracts = _contract_types(ctx, graph)
    base_types = contracts["langs/base.py"]

    # All implementers are correctly detected
    assert _implements(ctx, graph, "langs/python_impl.py", base_types)
    assert _implements(ctx, graph, "langs/rust_impl.py", base_types)
    assert _implements(ctx, graph, "langs/go_impl.py", base_types)

    # Consumer that only imports is NOT an implementer
    assert not _implements(ctx, graph, "tools/analyzer.py", base_types)


def test_implements_uses_final_segment_matching(tmp_path):
    """Pin: base matching uses final dotted segment.

    Both `module.LanguageParser` and bare `LanguageParser` should match as bases.
    """
    ctx = ManualContext()
    ctx.add_file("proto/base.py", lang="python")
    ctx.add_symbols(
        "proto/base.py",
        classes=[_MockClass("Parser", bases=[], is_abstract=True)],
    )

    # Implementer using fully qualified base
    ctx.add_file("impl/impl1.py", lang="python")
    ctx.add_symbols(
        "impl/impl1.py",
        classes=[_MockClass("CustomParser", bases=["proto.Parser"])],
    )
    ctx.add_import("impl/impl1.py", "proto/base.py")

    # Implementer using bare base name
    ctx.add_file("impl/impl2.py", lang="python")
    ctx.add_symbols(
        "impl/impl2.py",
        classes=[_MockClass("OtherParser", bases=["Parser"])],
    )
    ctx.add_import("impl/impl2.py", "proto/base.py")

    ctx_mock = MockAnalysisContext(ctx)
    graph = build_graph(ctx_mock)
    contracts = _contract_types(ctx_mock, graph)
    base_types = contracts["proto/base.py"]

    # Both should be recognized as implementers
    assert _implements(ctx_mock, graph, "impl/impl1.py", base_types)
    assert _implements(ctx_mock, graph, "impl/impl2.py", base_types)


def test_implements_handles_subscripted_base(tmp_path):
    """Pin: handle subscripted base like `Protocol[T]`."""
    ctx = ManualContext()
    ctx.add_file("proto/generic.py", lang="python")
    ctx.add_symbols(
        "proto/generic.py",
        classes=[_MockClass("Handler", bases=[], is_abstract=True)],
    )

    ctx.add_file("impl/concrete.py", lang="python")
    ctx.add_symbols(
        "impl/concrete.py",
        classes=[_MockClass("MyHandler", bases=["Handler[str]"])],
    )
    ctx.add_import("impl/concrete.py", "proto/generic.py")

    ctx_mock = MockAnalysisContext(ctx)
    graph = build_graph(ctx_mock)
    contracts = _contract_types(ctx_mock, graph)
    base_types = contracts["proto/generic.py"]

    # Subscripted base should still match
    assert _implements(ctx_mock, graph, "impl/concrete.py", base_types)


def test_consumer_excluded_from_unit(contract_with_base_and_impls):
    """Pin: consumers NOT in Seam.unit, only contract + implementers."""
    ctx = MockAnalysisContext(contract_with_base_and_impls)
    graph = build_graph(ctx)
    seams = find_seams(ctx, graph)

    assert len(seams) == 1
    seam = seams[0]

    # Unit contains contract and implementers
    assert seam.contract in seam.unit
    assert "langs/python_impl.py" in seam.unit
    assert "langs/rust_impl.py" in seam.unit
    assert "langs/go_impl.py" in seam.unit

    # Consumer is NOT in the unit
    assert "tools/analyzer.py" not in seam.unit

    # Consumer IS in consumers list
    assert "tools/analyzer.py" in seam.consumers


def test_go_structural_implementation():
    """Pin: Go has no `implements` keyword; type in package = implementer.

    In Go, a dependent declaring any type of its own counts as an implementer
    because Go satisfies interfaces structurally.
    """
    ctx = ManualContext()
    ctx.add_file("proto/handler.go", lang="go")
    ctx.add_symbols(
        "proto/handler.go",
        classes=[_MockClass("Handler", bases=[], is_abstract=True)],
    )

    # In Go, a type in a package that imports the interface is an implementer
    ctx.add_file("impl/impl.go", lang="go")
    ctx.add_symbols(
        "impl/impl.go",
        classes=[_MockClass("MyHandler", bases=[])],  # No explicit base
    )
    ctx.add_import("impl/impl.go", "proto/handler.go")

    ctx_mock = MockAnalysisContext(ctx)
    graph = build_graph(ctx_mock)
    contracts = _contract_types(ctx_mock, graph)
    base_types = contracts["proto/handler.go"]

    # Go-style: any type in an importing module = implementer
    assert _implements(ctx_mock, graph, "impl/impl.go", base_types)


# =============================================================================
# Test 3: Cohesion calculation
# =============================================================================


def test_cohesion_arithmetic():
    """Pin: cohesion == len(unit) / (len(unit) + len(escapes))."""
    # Manually construct a seam with known numbers
    seam = Seam(
        contract="proto/base.py",
        contract_types=("Handler",),
        implementers=(
            "impl/a.py",
            "impl/b.py",
            "impl/c.py",
        ),
        consumers=("tools/analyzer.py",),
        escapes=("utils/helper.py", "config/settings.py"),
    )

    # unit = {contract, a, b, c} = 4 files
    # escapes = 2 files
    # cohesion = 4 / (4 + 2) = 4/6 ≈ 0.667
    expected = 4 / 6
    assert abs(seam.cohesion - expected) < 0.001


def test_cohesion_zero_size_unit():
    """Handle edge case: unit with only contract and one escape."""
    seam = Seam(
        contract="proto/base.py",
        contract_types=("Handler",),
        implementers=(),  # Empty (would not be a real seam due to min_implementers)
        consumers=(),
        escapes=("utils/helper.py",),
    )
    # unit = {contract} only, 1 escape
    # cohesion = 1 / (1 + 1) = 0.5
    assert seam.cohesion == 0.5


def test_cohesion_perfect_encapsulation():
    """Cohesion 1.0 when no escapes."""
    seam = Seam(
        contract="proto/base.py",
        contract_types=("Handler",),
        implementers=("impl/a.py", "impl/b.py"),
        consumers=(),
        escapes=(),  # No escapes
    )
    # cohesion = 3 / (3 + 0) = 1.0
    assert seam.cohesion == 1.0


# =============================================================================
# Test 4: Verdict classification
# =============================================================================


def test_verdict_clean():
    """Pin: verdict 'clean' when cohesion >= 0.9."""
    seam = Seam(
        contract="proto/base.py",
        contract_types=("Handler",),
        implementers=("impl/a.py", "impl/b.py"),
        consumers=(),
        escapes=("utils/helper.py",),  # 3/(3+1) = 0.75
    )
    # Actually this is 0.75, not clean. Let me adjust.
    seam = Seam(
        contract="proto/base.py",
        contract_types=("Handler",),
        implementers=("impl/a.py", "impl/b.py"),
        consumers=(),
        escapes=(),  # 3/(3+0) = 1.0
    )
    assert seam.verdict == "clean"


def test_verdict_extractable():
    """Pin: verdict 'extractable' when 0.6 <= cohesion < 0.9."""
    seam = Seam(
        contract="proto/base.py",
        contract_types=("Handler",),
        implementers=("impl/a.py", "impl/b.py"),
        consumers=(),
        escapes=("escape1.py", "escape2.py", "escape3.py"),
    )
    # 3 / (3 + 3) = 0.5, not extractable
    seam = Seam(
        contract="proto/base.py",
        contract_types=("Handler",),
        implementers=("impl/a.py", "impl/b.py", "impl/c.py"),
        consumers=(),
        escapes=("escape1.py", "escape2.py"),
    )
    # 4 / (4 + 2) = 0.667
    assert seam.verdict == "extractable"


def test_verdict_entangled():
    """Pin: verdict 'entangled' when cohesion < 0.6."""
    seam = Seam(
        contract="proto/base.py",
        contract_types=("Handler",),
        implementers=("impl/a.py", "impl/b.py"),
        consumers=(),
        escapes=(
            "escape1.py",
            "escape2.py",
            "escape3.py",
            "escape4.py",
            "escape5.py",
        ),
    )
    # 3 / (3 + 5) = 0.375 < 0.6
    assert seam.verdict == "entangled"


def test_verdict_declared_unused():
    """Pin: verdict 'declared-unused' when no implementers."""
    seam = Seam(
        contract="proto/base.py",
        contract_types=("Handler",),
        implementers=(),  # No implementers
        consumers=("tools/analyzer.py",),
        escapes=(),
    )
    assert seam.verdict == "declared-unused"


# =============================================================================
# Test 5: Seam ordering
# =============================================================================


def test_seam_ordering_deterministic():
    """Pin: ordering is deterministic, best-first by cohesion then count then id."""
    ctx = ManualContext()

    # Contract A: 2 impls, cohesion 0.8
    ctx.add_file("a/base.py", lang="python")
    ctx.add_symbols(
        "a/base.py",
        classes=[_MockClass("AHandler", bases=[], is_abstract=True)],
    )
    ctx.add_file("a/impl1.py", lang="python")
    ctx.add_symbols("a/impl1.py", classes=[_MockClass("AI1", bases=["AHandler"])])
    ctx.add_import("a/impl1.py", "a/base.py")
    ctx.add_file("a/impl2.py", lang="python")
    ctx.add_symbols("a/impl2.py", classes=[_MockClass("AI2", bases=["AHandler"])])
    ctx.add_import("a/impl2.py", "a/base.py")
    ctx.add_file("a/escape.py", lang="python")
    ctx.add_import("a/impl1.py", "a/escape.py")

    # Contract B: 3 impls, cohesion 1.0
    ctx.add_file("b/base.py", lang="python")
    ctx.add_symbols(
        "b/base.py",
        classes=[_MockClass("BHandler", bases=[], is_abstract=True)],
    )
    for i in range(3):
        ctx.add_file(f"b/impl{i}.py", lang="python")
        ctx.add_symbols(f"b/impl{i}.py", classes=[_MockClass(f"BI{i}", bases=["BHandler"])])
        ctx.add_import(f"b/impl{i}.py", "b/base.py")

    # Contract C: 2 impls, cohesion 1.0 (higher impl count than A at same cohesion)
    ctx.add_file("c/base.py", lang="python")
    ctx.add_symbols(
        "c/base.py",
        classes=[_MockClass("CHandler", bases=[], is_abstract=True)],
    )
    ctx.add_file("c/impl1.py", lang="python")
    ctx.add_symbols("c/impl1.py", classes=[_MockClass("CI1", bases=["CHandler"])])
    ctx.add_import("c/impl1.py", "c/base.py")
    ctx.add_file("c/impl2.py", lang="python")
    ctx.add_symbols("c/impl2.py", classes=[_MockClass("CI2", bases=["CHandler"])])
    ctx.add_import("c/impl2.py", "c/base.py")

    ctx_mock = MockAnalysisContext(ctx)
    graph = build_graph(ctx_mock)
    seams = find_seams(ctx_mock, graph)

    # B (1.0 cohesion, 3 impls) > C (1.0 cohesion, 2 impls) > A (0.8 cohesion, 2 impls)
    assert len(seams) == 3
    assert seams[0].contract == "b/base.py"
    assert seams[1].contract == "c/base.py"
    assert seams[2].contract == "a/base.py"


def test_seam_ordering_uses_id_tiebreaker():
    """When cohesion and impl count tied, order by contract id."""
    ctx = ManualContext()

    # Two contracts with identical cohesion and impl count
    for letter in ["z", "a"]:
        ctx.add_file(f"{letter}/base.py", lang="python")
        ctx.add_symbols(
            f"{letter}/base.py",
            classes=[_MockClass(f"{letter.upper()}Handler", bases=[], is_abstract=True)],
        )
        for i in range(2):
            ctx.add_file(f"{letter}/impl{i}.py", lang="python")
            ctx.add_symbols(
                f"{letter}/impl{i}.py",
                classes=[_MockClass(f"{letter.upper()}I{i}", bases=[f"{letter.upper()}Handler"])],
            )
            ctx.add_import(f"{letter}/impl{i}.py", f"{letter}/base.py")

    ctx_mock = MockAnalysisContext(ctx)
    graph = build_graph(ctx_mock)
    seams = find_seams(ctx_mock, graph)

    # "a/base.py" < "z/base.py" alphabetically
    assert len(seams) == 2
    assert seams[0].contract == "a/base.py"
    assert seams[1].contract == "z/base.py"


# =============================================================================
# Test 6: min_implementers default
# =============================================================================


def test_single_implementer_not_a_seam():
    """Pin: min_implementers defaults to 2; single impl is not a seam."""
    ctx = ManualContext()
    ctx.add_file("proto/base.py", lang="python")
    ctx.add_symbols(
        "proto/base.py",
        classes=[_MockClass("Handler", bases=[], is_abstract=True)],
    )

    ctx.add_file("impl/only.py", lang="python")
    ctx.add_symbols("impl/only.py", classes=[_MockClass("OnlyHandler", bases=["Handler"])])
    ctx.add_import("impl/only.py", "proto/base.py")

    ctx_mock = MockAnalysisContext(ctx)
    graph = build_graph(ctx_mock)

    # With default min_implementers=2
    seams = find_seams(ctx_mock, graph)
    assert len(seams) == 0

    # With min_implementers=1, it becomes a seam
    seams = find_seams(ctx_mock, graph, min_implementers=1)
    assert len(seams) == 1


# =============================================================================
# Test 7: Contract-shaped completeness
# =============================================================================


def test_full_seam_structure(contract_with_base_and_impls):
    """Integration: verify all components of a complete seam."""
    ctx = MockAnalysisContext(contract_with_base_and_impls)
    graph = build_graph(ctx)
    seams = find_seams(ctx, graph)

    assert len(seams) == 1
    seam = seams[0]

    # All fields populated
    assert seam.contract == "langs/base.py"
    assert set(seam.contract_types) == {"LanguageParser", "BaseParser"}
    assert set(seam.implementers) == {"langs/python_impl.py", "langs/rust_impl.py", "langs/go_impl.py"}
    assert seam.consumers == ("tools/analyzer.py",)
    assert len(seam.unit) == 4  # contract + 3 impls
    assert 0 <= seam.cohesion <= 1
    assert seam.verdict in ("clean", "extractable", "entangled", "declared-unused")

    # Convertible to dict for serialization
    d = seam.as_dict()
    assert d["contract"] == "langs/base.py"
    assert d["implementer_count"] == 3
    assert d["unit_size"] == 4


# =============================================================================
# Helper classes for mocking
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
            self.decorators.append("abstractmethod" if not bases else "protocol")

        # Detect kind based on markers
        if "protocol" in self.decorators or any("protocol" in b.lower() for b in self.bases):
            self.kind = "interface"
        else:
            self.kind = "class"

    def __repr__(self):
        return f"_MockClass({self.name}, bases={self.bases})"
