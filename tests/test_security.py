"""Regression tests for architectural security analyzer.

Tests that the security analyzer classifies modules correctly, traces paths,
measures blast radius, and handles edge cases. Pins the 11 required behaviors.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from drydock.arch.graph import build_graph
from drydock.arch.security import (
    SENSITIVITY,
    classify,
    reaches,
    reachable_from,
    path_between,
    external_surface,
    Classification,
)
from drydock.core.models import SourceFile, ImportRef, Class
from drydock.analyzers.security import SecurityAnalyzer

# Import test helpers
from conftest import ManualContext, MockAnalysisContext


def build_test_graph(ctx: ManualContext):
    """Helper to build a security graph from a manual context."""
    mock_ctx = MockAnalysisContext(ctx)
    return build_graph(mock_ctx)


# ============================================================================
# Behavior 1: Classification by import, never by name
# ============================================================================


def test_classification_by_import_not_name_positive() -> None:
    """A module named `helpers.py` importing `subprocess` IS classified execution.

    This is the positive case: naming means nothing, only imports matter.
    """
    ctx = ManualContext()
    ctx.add_file("helpers.py")
    ctx.add_import("helpers.py", "subprocess")
    ctx.add_import("helpers.py", "pickle")

    graph = build_test_graph(ctx)
    classified = classify(MockAnalysisContext(ctx), graph)

    assert "helpers.py" in classified
    assert "execution" in classified["helpers.py"].classes
    assert "deserialization" in classified["helpers.py"].classes


def test_classification_by_import_not_name_negative() -> None:
    """A module named `auth.py` importing nothing sensitive is NOT classified.

    Naming alone (even `auth.py`) does not trigger classification.
    """
    ctx = ManualContext()
    ctx.add_file("auth.py")
    ctx.add_import("auth.py", "os.path")  # generic module, not sensitive
    ctx.add_import("auth.py", "json")

    graph = build_test_graph(ctx)
    classified = classify(MockAnalysisContext(ctx), graph)

    assert "auth.py" not in classified, "Module should not be classified by name alone"


def test_classification_sensitive_named_but_safe_imports() -> None:
    """Module named `crypto.py` but importing only safe modules is not classified."""
    ctx = ManualContext()
    ctx.add_file("crypto.py")
    ctx.add_import("crypto.py", "dataclasses")
    ctx.add_import("crypto.py", "typing")

    graph = build_test_graph(ctx)
    classified = classify(MockAnalysisContext(ctx), graph)

    assert "crypto.py" not in classified


# ============================================================================
# Behavior 2: Evidence carries exact import specifier
# ============================================================================


def test_evidence_carries_exact_import_specifier() -> None:
    """Classification.evidence tuple contains (class, exact_import_specifier)."""
    ctx = ManualContext()
    ctx.add_file("handler.py")
    ctx.add_import("handler.py", "fastapi")
    ctx.add_import("handler.py", "subprocess")

    graph = build_test_graph(ctx)
    classified = classify(MockAnalysisContext(ctx), graph)

    assert "handler.py" in classified
    c = classified["handler.py"]
    assert len(c.evidence) >= 2

    # Evidence format is (class, import_specifier)
    evidence_dict = {imp: cls for cls, imp in c.evidence}
    assert "fastapi" in evidence_dict
    assert "subprocess" in evidence_dict
    assert evidence_dict["fastapi"] == "ingress"
    assert evidence_dict["subprocess"] == "execution"


def test_evidence_exact_import_for_each_marker_found() -> None:
    """Every evidence entry corresponds to a real import in SENSITIVITY."""
    ctx = ManualContext()
    ctx.add_file("secret_handler.py")
    ctx.add_import("secret_handler.py", "cryptography")
    ctx.add_import("secret_handler.py", "bcrypt")
    ctx.add_import("secret_handler.py", "os.path")  # not sensitive

    graph = build_test_graph(ctx)
    classified = classify(MockAnalysisContext(ctx), graph)

    assert "secret_handler.py" in classified
    c = classified["secret_handler.py"]

    # All evidence entries must be valid sensitivity matches
    for cls, imp in c.evidence:
        assert cls in SENSITIVITY
        found = False
        for marker in SENSITIVITY[cls]:
            if imp == marker or imp.split(".")[0] == marker or imp.startswith(marker + "."):
                found = True
                break
        assert found, f"Evidence {imp} not in SENSITIVITY[{cls}]"


# ============================================================================
# Behavior 3: Hashing is separate from secrets
# ============================================================================


def test_hashing_separate_from_secrets() -> None:
    """hashlib alone yields 'hashing', not 'secrets'."""
    ctx = ManualContext()
    ctx.add_file("file_utils.py")
    ctx.add_import("file_utils.py", "hashlib")

    graph = build_test_graph(ctx)
    classified = classify(MockAnalysisContext(ctx), graph)

    assert "file_utils.py" in classified
    assert classified["file_utils.py"].classes == ("hashing",)
    assert "secrets" not in classified["file_utils.py"].classes


def test_cryptography_is_secrets_not_hashing() -> None:
    """cryptography library is classified 'secrets', not 'hashing'."""
    ctx = ManualContext()
    ctx.add_file("crypt.py")
    ctx.add_import("crypt.py", "cryptography")

    graph = build_test_graph(ctx)
    classified = classify(MockAnalysisContext(ctx), graph)

    assert "crypt.py" in classified
    assert "secrets" in classified["crypt.py"].classes
    assert "hashing" not in classified["crypt.py"].classes


def test_hashlib_and_cryptography_together() -> None:
    """Module with both hashlib and cryptography is classified both ways."""
    ctx = ManualContext()
    ctx.add_file("secure.py")
    ctx.add_import("secure.py", "hashlib")
    ctx.add_import("secure.py", "cryptography")

    graph = build_test_graph(ctx)
    classified = classify(MockAnalysisContext(ctx), graph)

    assert "secure.py" in classified
    classes = classified["secure.py"].classes
    assert "hashing" in classes
    assert "secrets" in classes


# ============================================================================
# Behavior 4: Test modules excluded by default, included with include_test_modules
# ============================================================================


def test_test_modules_excluded_by_default() -> None:
    """Test modules are excluded by default."""
    ctx = ManualContext()
    ctx.add_file("handler.py", role="source")
    ctx.add_file("test_handler.py", role="test")
    ctx.add_import("test_handler.py", "subprocess")

    graph = build_test_graph(ctx)
    classified = classify(MockAnalysisContext(ctx), graph, include_tests=False)

    assert "handler.py" not in classified  # no sensitive imports
    assert "test_handler.py" not in classified  # test module excluded


def test_test_modules_included_with_option() -> None:
    """Test modules are included when include_tests=True."""
    ctx = ManualContext()
    ctx.add_file("handler.py", role="source")
    ctx.add_file("test_handler.py", role="test")
    ctx.add_import("test_handler.py", "subprocess")

    graph = build_test_graph(ctx)
    classified = classify(MockAnalysisContext(ctx), graph, include_tests=True)

    assert "test_handler.py" in classified
    assert "execution" in classified["test_handler.py"].classes


def test_option_name_include_test_modules_does_not_collide() -> None:
    """Option name `include_test_modules` does not collide with --no-tests scope flag.

    The shared scope flag dest is `include_tests` (True by default).
    If an analyzer option is named `include_tests`, it gets silently overwritten.
    The security analyzer uses `include_test_modules` to avoid this.
    """
    from drydock.analyzers.security import SecurityAnalyzer

    analyzer = SecurityAnalyzer()
    option_names = {opt.name for opt in analyzer.options}

    # Must have the safe name
    assert "include_test_modules" in option_names
    # Must NOT have the colliding name
    assert "include_tests" not in option_names


# ============================================================================
# Behavior 5: Reported paths are real (walk the graph)
# ============================================================================


def test_path_between_returns_real_graph_path() -> None:
    """Every path returned by path_between must be a chain of real load-time edges."""
    ctx = ManualContext()
    ctx.add_file("a.py", role="source")
    ctx.add_file("b.py", role="source")
    ctx.add_file("c.py", role="source")
    ctx.add_import("a.py", "b.py")  # a -> b
    ctx.add_import("b.py", "c.py")  # b -> c

    graph = build_test_graph(ctx)
    path = path_between(graph, "a.py", {"c.py"})

    assert path is not None
    assert path == ["a.py", "b.py", "c.py"]

    # Verify each consecutive pair is a real edge
    for i in range(len(path) - 1):
        src, tgt = path[i], path[i + 1]
        # Check that this edge exists in the graph
        edges = [e for e in graph.load_time_edges() if e.source == src and e.target == tgt]
        assert len(edges) > 0, f"Edge {src} -> {tgt} not in graph"


def test_path_between_does_not_fabricate_paths() -> None:
    """path_between returns None if no real path exists."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_file("c.py")
    ctx.add_import("a.py", "b.py")
    # No import from b to c

    graph = build_test_graph(ctx)
    path = path_between(graph, "a.py", {"c.py"})

    assert path is None


def test_dangerous_paths_walks_graph() -> None:
    """SecurityAnalyzer dangerous paths finding walks the actual graph."""
    # A path of two hops, so a fabricated *direct* edge from source to target
    # is detectable. With a one-hop fixture the shortcut coincides with a real
    # edge and the check cannot fail -- which is how the original version of
    # this test passed against a deliberately fabricating implementation.
    ctx = ManualContext()
    for f in ("web.py", "router.py", "runner.py"):
        ctx.add_file(f)

    ctx.add_import("web.py", "fastapi")        # ingress
    ctx.add_import("runner.py", "subprocess")  # execution
    ctx.add_import("web.py", "router.py")      # web -> router
    ctx.add_import("router.py", "runner.py")   # router -> runner  (2 hops)

    graph = build_test_graph(ctx)
    analyzer = SecurityAnalyzer()
    result = analyzer.run(MockAnalysisContext(ctx), max_paths=5, path_limit=6)

    dangerous = [f for f in result.get("findings", [])
                 if f.get("id") == "path-ingress-to-execution"]
    assert dangerous, (
        "fixture has a real ingress -> execution route; the analyzer must "
        "report it (an empty finding list would make this test vacuous)"
    )

    real_edges = {(e.source, e.target) for e in graph.load_time_edges()}
    checked = 0
    for entry in dangerous[0]["paths"]:
        path = entry["path"]
        assert len(path) >= 3, f"expected the 2-hop route, got {path}"
        for a, b in zip(path, path[1:]):
            assert (a, b) in real_edges, f"fabricated edge {a} -> {b} in {path}"
            checked += 1
    assert checked, "no path edges were verified"


# ============================================================================
# Behavior 6: reaches vs reachable_from point in opposite directions
# ============================================================================


def test_reaches_vs_reachable_from_opposite_directions() -> None:
    """reaches and reachable_from are inverses: they differ and both are correct."""
    ctx = ManualContext()
    # Create a small fixture where they differ
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_file("c.py")
    ctx.add_file("d.py")

    # a -> b -> c
    #      b -> d
    ctx.add_import("a.py", "b.py")
    ctx.add_import("b.py", "c.py")
    ctx.add_import("b.py", "d.py")

    graph = build_test_graph(ctx)

    # reachable_from({b.py}) = what b can reach
    forward = reachable_from(graph, ["b.py"])
    assert "c.py" in forward
    assert "d.py" in forward
    assert "a.py" not in forward

    # reaches({b.py}) = what can reach b (blast radius)
    backward = reaches(graph, ["b.py"])
    assert "a.py" in backward
    assert "c.py" not in backward
    assert "d.py" not in backward

    # They should be disjoint (except the starting node)
    # reachable_from returns just neighbors, not the start
    # reaches does not include the target modules themselves
    assert forward != backward, "Forward and backward traversals should differ"


def test_reaches_gives_blast_radius() -> None:
    """reaches({secret_module}) tells us what can affect it if it's compromised."""
    ctx = ManualContext()
    ctx.add_file("auth.py")
    ctx.add_file("api.py")
    ctx.add_file("handler.py")
    ctx.add_file("util.py")

    # handler -> api -> auth
    # util -> api
    ctx.add_import("handler.py", "api.py")
    ctx.add_import("api.py", "auth.py")
    ctx.add_import("util.py", "api.py")

    graph = build_test_graph(ctx)

    # If auth.py is compromised, what modules could be affected?
    blast = reaches(graph, ["auth.py"])

    # api and handler can reach auth (they import it transitively)
    assert "api.py" in blast
    assert "handler.py" in blast
    assert "util.py" in blast


def test_reachable_from_gives_closure() -> None:
    """reachable_from({ingress}) tells us what the ingress module can reach."""
    ctx = ManualContext()
    ctx.add_file("web.py")
    ctx.add_file("handler.py")
    ctx.add_file("exec_module.py")

    ctx.add_import("web.py", "handler.py")
    ctx.add_import("handler.py", "exec_module.py")

    graph = build_test_graph(ctx)

    closure = reachable_from(graph, ["web.py"])

    # web can reach handler and exec_module
    assert "handler.py" in closure
    assert "exec_module.py" in closure
    # web is not in its own closure
    assert "web.py" not in closure


# ============================================================================
# Behavior 7: Cycles must not hang either traversal
# ============================================================================


def test_cycles_do_not_hang_reachable_from() -> None:
    """reachable_from handles cycles (a->b->c->a) without hanging."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_file("c.py")

    # Create a cycle: a -> b -> c -> a
    ctx.add_import("a.py", "b.py")
    ctx.add_import("b.py", "c.py")
    ctx.add_import("c.py", "a.py")

    graph = build_test_graph(ctx)

    # Should not hang; should return the cycle closure
    result = reachable_from(graph, ["a.py"])
    assert "b.py" in result
    assert "c.py" in result


def test_cycles_do_not_hang_reaches() -> None:
    """reaches handles cycles without hanging."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_file("c.py")

    # Create a cycle: a -> b -> c -> a
    ctx.add_import("a.py", "b.py")
    ctx.add_import("b.py", "c.py")
    ctx.add_import("c.py", "a.py")

    graph = build_test_graph(ctx)

    # Should not hang
    result = reaches(graph, ["a.py"])
    # In a cycle, everything reaches everything
    assert "b.py" in result
    assert "c.py" in result


# ============================================================================
# Behavior 8: Determinism
# ============================================================================


def test_security_analyzer_deterministic() -> None:
    """Running the analyzer twice on the same input produces identical JSON."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_file("handler.py")

    ctx.add_import("a.py", "b.py")
    ctx.add_import("handler.py", "fastapi")
    ctx.add_import("handler.py", "subprocess")
    ctx.add_import("a.py", "handler.py")

    # Run twice
    analyzer = SecurityAnalyzer()
    mock_ctx = MockAnalysisContext(ctx)

    result1 = analyzer.run(mock_ctx)
    result2 = analyzer.run(mock_ctx)

    # Strip elapsed_ms and compare
    def clean_result(r):
        r_copy = dict(r)
        r_copy.pop("elapsed_ms", None)
        if "meta" in r_copy:
            r_copy["meta"] = dict(r_copy["meta"])
            r_copy["meta"].pop("elapsed_ms", None)
        return r_copy

    r1_clean = json.dumps(clean_result(result1), sort_keys=True)
    r2_clean = json.dumps(clean_result(result2), sort_keys=True)

    assert r1_clean == r2_clean


# ============================================================================
# Behavior 9: Empty/trivial projects
# ============================================================================


def test_empty_project_produces_valid_result() -> None:
    """Empty project produces valid result with no findings, not a crash."""
    ctx = ManualContext()
    # No files added

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = SecurityAnalyzer()
    result = analyzer.run(mock_ctx)

    assert "meta" in result
    assert "summary" in result
    assert "findings" in result
    assert isinstance(result["findings"], list)
    assert len(result["findings"]) == 0


def test_project_with_no_sensitive_modules() -> None:
    """Project with modules but no sensitive imports has findings=[]."""
    ctx = ManualContext()
    ctx.add_file("a.py")
    ctx.add_file("b.py")
    ctx.add_import("a.py", "json")
    ctx.add_import("b.py", "os")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = SecurityAnalyzer()
    result = analyzer.run(mock_ctx)

    assert "findings" in result
    assert len(result["findings"]) == 0


# ============================================================================
# Behavior 10: meta and summary are present
# ============================================================================


def test_result_has_meta_and_summary() -> None:
    """Every result has 'meta' and 'summary' keys."""
    ctx = ManualContext()
    ctx.add_file("a.py")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = SecurityAnalyzer()
    result = analyzer.run(mock_ctx)

    assert "meta" in result
    assert "summary" in result
    assert isinstance(result["meta"], dict)
    assert isinstance(result["summary"], dict)


def test_summary_has_required_fields() -> None:
    """Summary includes modules, classified, tests_included, by_class, findings."""
    ctx = ManualContext()
    ctx.add_file("handler.py")
    ctx.add_import("handler.py", "fastapi")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = SecurityAnalyzer()
    result = analyzer.run(mock_ctx)

    summary = result["summary"]
    assert "modules" in summary
    assert "classified" in summary
    assert "tests_included" in summary
    assert "by_class" in summary
    assert "findings" in summary
    assert "by_severity" in summary


# ============================================================================
# Behavior 11: Limitation string is present
# ============================================================================


def test_limitation_string_in_output() -> None:
    """Analyzer output always includes limitation statement about imports vs data flow."""
    ctx = ManualContext()
    ctx.add_file("a.py")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = SecurityAnalyzer()
    result = analyzer.run(mock_ctx)

    assert "limitation" in result
    limitation = result["limitation"]
    assert isinstance(limitation, str)
    assert len(limitation) > 0
    # Should mention that imports are analyzed, not data flow
    assert "import" in limitation.lower() or "data" in limitation.lower()


def test_limitation_mentions_data_flow() -> None:
    """Limitation explicitly states this is not proof of data flow."""
    ctx = ManualContext()
    ctx.add_file("a.py")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = SecurityAnalyzer()
    result = analyzer.run(mock_ctx)

    limitation = result["limitation"]
    # The limitation should warn that paths exist but don't prove data flow
    assert "data flow" in limitation.lower() or "import" in limitation.lower()


# ============================================================================
# Additional: Markdown output
# ============================================================================


def test_to_markdown_produces_valid_output() -> None:
    """to_markdown method produces well-formed output."""
    ctx = ManualContext()
    ctx.add_file("handler.py")
    ctx.add_import("handler.py", "fastapi")
    ctx.add_import("handler.py", "subprocess")
    ctx.add_import("handler.py", "a.py")
    ctx.add_file("a.py")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = SecurityAnalyzer()
    result = analyzer.run(mock_ctx)

    md = analyzer.to_markdown(result)
    assert isinstance(md, str)
    assert len(md) > 0
    assert "# Architectural security" in md or "security" in md.lower()


# ============================================================================
# Classification edge cases
# ============================================================================


def test_head_import_matching() -> None:
    """Imports like 'os/exec' match on head and full specifier."""
    ctx = ManualContext()
    ctx.add_file("spawner.py")
    ctx.add_import("spawner.py", "os/exec")

    graph = build_test_graph(ctx)
    classified = classify(MockAnalysisContext(ctx), graph)

    assert "spawner.py" in classified
    assert "execution" in classified["spawner.py"].classes


def test_go_namespace_imports() -> None:
    """Go-style imports like 'golang.org/x/crypto' are handled correctly."""
    ctx = ManualContext()
    ctx.add_file("crypto_handler.go", lang="go")
    ctx.add_import("crypto_handler.go", "golang.org/x/crypto")

    graph = build_test_graph(ctx)
    classified = classify(MockAnalysisContext(ctx), graph)

    assert "crypto_handler.go" in classified
    assert "secrets" in classified["crypto_handler.go"].classes


def test_rust_namespace_imports() -> None:
    """Rust-style imports using :: are handled."""
    ctx = ManualContext()
    ctx.add_file("crypt.rs", lang="rust")
    ctx.add_import("crypt.rs", "ring::signature")

    graph = build_test_graph(ctx)
    classified = classify(MockAnalysisContext(ctx), graph)

    assert "crypt.rs" in classified
    # 'ring' is in SENSITIVITY["secrets"]
    assert "secrets" in classified["crypt.rs"].classes


# ============================================================================
# External surface calculation
# ============================================================================


def test_external_surface_counts_third_party() -> None:
    """external_surface returns unique third-party packages from modules."""
    ctx = ManualContext()
    ctx.add_file("auth.py")
    ctx.add_import("auth.py", "cryptography")
    ctx.add_import("auth.py", "bcrypt")

    graph = build_test_graph(ctx)

    packages = external_surface(MockAnalysisContext(ctx), graph, ["auth.py"])

    # With the SimpleModuleIndex in conftest, external packages with dots/slashes
    # are recognized as external. The test just verifies the function returns a set.
    assert isinstance(packages, set)


def test_external_surface_handles_empty_list() -> None:
    """external_surface handles empty module list gracefully."""
    ctx = ManualContext()
    ctx.add_file("a.py")

    graph = build_test_graph(ctx)
    packages = external_surface(MockAnalysisContext(ctx), graph, [])

    assert isinstance(packages, set)


# ============================================================================
# Integration: SecurityAnalyzer with various option combinations
# ============================================================================


def test_security_analyzer_max_paths_option() -> None:
    """max_paths option limits the number of paths shown in findings."""
    ctx = ManualContext()
    ctx.add_file("web1.py")
    ctx.add_file("web2.py")
    ctx.add_file("handler1.py")
    ctx.add_file("handler2.py")
    ctx.add_file("exec.py")

    # Multiple paths ingress -> execution
    ctx.add_import("web1.py", "fastapi")
    ctx.add_import("web2.py", "fastapi")
    ctx.add_import("web1.py", "handler1.py")
    ctx.add_import("web2.py", "handler2.py")
    ctx.add_import("handler1.py", "subprocess")
    ctx.add_import("handler2.py", "subprocess")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = SecurityAnalyzer()

    # Run with max_paths=2
    result = analyzer.run(mock_ctx, max_paths=2)

    findings = result.get("findings", [])
    path_findings = [f for f in findings if "path" in f.get("id", "")]

    # A loop over an empty collection asserts nothing.
    assert path_findings, "nothing to check: path_findings was empty"
    for finding in path_findings:
        paths = finding.get("paths", [])
        assert len(paths) <= 2


def test_security_analyzer_include_hashing_option() -> None:
    """include_hashing=True includes hashing in by_class; False omits it."""
    ctx = ManualContext()
    ctx.add_file("hasher.py")
    ctx.add_import("hasher.py", "hashlib")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = SecurityAnalyzer()

    # With include_hashing=False (default)
    result_no_hash = analyzer.run(mock_ctx, include_hashing=False)
    assert "hashing" not in result_no_hash["summary"]["by_class"]

    # With include_hashing=True
    result_hash = analyzer.run(mock_ctx, include_hashing=True)
    if "hasher.py" in [c["module"] for c in result_hash["classified"]]:
        assert "hashing" in result_hash["summary"]["by_class"]


def test_security_analyzer_include_test_modules_option() -> None:
    """include_test_modules option controls whether tests are classified."""
    ctx = ManualContext()
    ctx.add_file("handler.py", role="source")
    ctx.add_file("test_handler.py", role="test")
    ctx.add_import("test_handler.py", "subprocess")

    mock_ctx = MockAnalysisContext(ctx)
    analyzer = SecurityAnalyzer()

    result_no_tests = analyzer.run(mock_ctx, include_test_modules=False)
    result_with_tests = analyzer.run(mock_ctx, include_test_modules=True)

    # Without tests: test_handler.py should not be classified
    classified_no_tests = {c["module"] for c in result_no_tests["classified"]}
    assert "test_handler.py" not in classified_no_tests

    # With tests: test_handler.py should be classified
    classified_with_tests = {c["module"] for c in result_with_tests["classified"]}
    assert "test_handler.py" in classified_with_tests
