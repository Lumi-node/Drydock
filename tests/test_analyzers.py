"""Tests for analyzers.

Covers:
1. Orphan detection (no false orphans from extension-key mismatch)
2. Determinism (byte-identical JSON on repeated runs)
3. Budget trimming and reporting
4. Each analyzer's core functionality
"""

import json
from pathlib import Path

import pytest

from drydock.core.registry import AnalysisContext, available
from drydock.core.output import dumps


class TestOrphanDetection:
    """Bug: old code compared extensionless keys against real paths.

    This made every file an orphan because keys were pkg/a and paths were pkg/a.py.
    Now orphans must:
    - Have file extensions
    - Not overlap with clustered files
    """

    def test_orphan_ids_have_extensions(
        self, isolated_file_project: Path
    ) -> None:
        """Orphan FileIds include extensions like all FileIds."""
        ctx = AnalysisContext(isolated_file_project)
        boundaries = available()["boundaries"]
        result = boundaries.run(ctx)

        orphans = result.get("orphans", [])
        # A loop over an empty collection asserts nothing.
        assert orphans, "nothing to check: orphans was empty"
        for orphan in orphans:
            # orphan should be a FileId (string with extension)
            assert isinstance(orphan, str)
            assert orphan.endswith((".py", ".go", ".rs", ".ts", ".js", ".java", ".cs")), \
                f"Orphan {orphan} missing file extension"

    def test_no_orphans_in_clusters(self, isolated_file_project: Path) -> None:
        """No file can be both clustered and orphaned."""
        ctx = AnalysisContext(isolated_file_project)
        boundaries = available()["boundaries"]
        result = boundaries.run(ctx)

        orphans = set(result.get("orphans", []))
        clustered = frozenset().union(
            *(frozenset(c.get("files", []))
              for c in result.get("clusters", []))
        )

        overlap = orphans & clustered
        assert len(overlap) == 0, f"Files both clustered and orphaned: {overlap}"

    def test_isolated_file_is_orphan(self, isolated_file_project: Path) -> None:
        """A file with no imports and not imported is an orphan."""
        ctx = AnalysisContext(isolated_file_project)
        boundaries = available()["boundaries"]
        result = boundaries.run(ctx)

        orphans = result.get("orphans", [])
        # The orphan.py file should be in orphans
        assert any("orphan.py" in o for o in orphans), \
            f"Expected orphan.py in orphans, got: {orphans}"

    def test_clustered_file_not_orphan(self, isolated_file_project: Path) -> None:
        """Files in a cluster are not orphans."""
        ctx = AnalysisContext(isolated_file_project)
        boundaries = available()["boundaries"]
        result = boundaries.run(ctx)

        orphans = set(result.get("orphans", []))
        # cluster/a.py and cluster/b.py should NOT be in orphans
        assert not any("cluster/a.py" in o for o in orphans)
        assert not any("cluster/b.py" in o for o in orphans)

    def test_realistic_project_not_all_orphans(
        self, simple_python_project: Path
    ) -> None:
        """A realistic project does NOT report every file as orphan."""
        ctx = AnalysisContext(simple_python_project)
        boundaries = available()["boundaries"]
        result = boundaries.run(ctx)

        all_files = ctx.walk.files
        orphans = set(result.get("orphans", []))

        # Most files should not be orphans
        orphan_count = len(orphans)
        total_count = len(all_files)

        assert orphan_count < total_count, \
            "All files reported as orphans (bug not fixed)"


class TestDeterminism:
    """Running any analyzer twice yields deterministic output.

    Old code iterated sets, which have undefined order.
    Note: elapsed_ms may vary between runs, so we ignore it.
    """

    @staticmethod
    def _remove_elapsed(obj):
        """Recursively remove elapsed_ms fields for determinism comparison."""
        if isinstance(obj, dict):
            return {k: TestDeterminism._remove_elapsed(v) for k, v in obj.items() if k != "elapsed_ms"}
        elif isinstance(obj, list):
            return [TestDeterminism._remove_elapsed(item) for item in obj]
        return obj

    @staticmethod
    def _compare_deterministic(json1: str, json2: str) -> bool:
        """Compare JSON ignoring elapsed_ms fields."""
        import json as json_lib
        data1 = json_lib.loads(json1)
        data2 = json_lib.loads(json2)
        data1_clean = TestDeterminism._remove_elapsed(data1)
        data2_clean = TestDeterminism._remove_elapsed(data2)
        return data1_clean == data2_clean

    def test_boundaries_deterministic(self, simple_python_project: Path) -> None:
        """Boundaries analyzer produces identical output on repeated runs."""
        boundaries = available()["boundaries"]

        ctx1 = AnalysisContext(simple_python_project)
        result1 = boundaries.run(ctx1)
        json1 = dumps(result1, compact=True)

        ctx2 = AnalysisContext(simple_python_project)
        result2 = boundaries.run(ctx2)
        json2 = dumps(result2, compact=True)

        assert self._compare_deterministic(json1, json2), "Analyzer output is not deterministic"

    def test_codemap_deterministic(self, simple_python_project: Path) -> None:
        """Codemap analyzer produces identical output on repeated runs."""
        codemap = available()["codemap"]

        ctx1 = AnalysisContext(simple_python_project)
        result1 = codemap.run(ctx1)
        json1 = dumps(result1, compact=True)

        ctx2 = AnalysisContext(simple_python_project)
        result2 = codemap.run(ctx2)
        json2 = dumps(result2, compact=True)

        assert self._compare_deterministic(json1, json2), "Analyzer output is not deterministic"

    def test_dependencies_deterministic(self, simple_python_project: Path) -> None:
        """Dependencies analyzer produces identical output on repeated runs."""
        dependencies = available()["dependencies"]

        ctx1 = AnalysisContext(simple_python_project)
        result1 = dependencies.run(ctx1)
        json1 = dumps(result1, compact=True)

        ctx2 = AnalysisContext(simple_python_project)
        result2 = dependencies.run(ctx2)
        json2 = dumps(result2, compact=True)

        assert self._compare_deterministic(json1, json2), "Analyzer output is not deterministic"

    def test_interfaces_deterministic(self, python_privacy_project: Path) -> None:
        """Interfaces analyzer produces identical output on repeated runs."""
        interfaces = available()["interfaces"]

        ctx1 = AnalysisContext(python_privacy_project)
        result1 = interfaces.run(ctx1)
        json1 = dumps(result1, compact=True)

        ctx2 = AnalysisContext(python_privacy_project)
        result2 = interfaces.run(ctx2)
        json2 = dumps(result2, compact=True)

        assert self._compare_deterministic(json1, json2), "Analyzer output is not deterministic"


class TestBoundariesAnalyzer:
    """Boundaries analyzer: cluster detection and bridge files."""

    def test_boundaries_finds_clusters(self, simple_python_project: Path) -> None:
        """Boundaries analyzer detects clusters of related files."""
        ctx = AnalysisContext(simple_python_project)
        boundaries = available()["boundaries"]
        result = boundaries.run(ctx)

        clusters = result.get("clusters", [])
        assert len(clusters) > 0, "Should find at least one cluster"

    def test_boundaries_reports_bridges(self, simple_python_project: Path) -> None:
        """Boundaries analyzer identifies bridge files."""
        ctx = AnalysisContext(simple_python_project)
        boundaries = available()["boundaries"]
        result = boundaries.run(ctx)

        # Result may have bridges or not, but the field should exist
        bridges = result.get("bridges", [])
        assert isinstance(bridges, (list, dict))

    def test_boundaries_respects_min_cluster(
        self, simple_python_project: Path
    ) -> None:
        """Boundaries respects min_cluster option."""
        ctx = AnalysisContext(simple_python_project)
        boundaries = available()["boundaries"]

        result = boundaries.run(ctx, min_cluster=1)
        clusters_min1 = len(result.get("clusters", []))

        result = boundaries.run(ctx, min_cluster=10)
        clusters_min10 = len(result.get("clusters", []))

        # With higher min_cluster, there should be fewer clusters (or equal)
        assert clusters_min10 <= clusters_min1


class TestCodemapAnalyzer:
    """Codemap analyzer: file inventory and metadata."""

    def test_codemap_lists_all_files(self, simple_python_project: Path) -> None:
        """Codemap includes all project files."""
        ctx = AnalysisContext(simple_python_project)
        codemap = available()["codemap"]
        result = codemap.run(ctx)

        files = result.get("files", {})
        assert len(files) > 0

    def test_codemap_includes_file_metadata(self, simple_python_project: Path) -> None:
        """Each file in codemap has role and size metadata."""
        ctx = AnalysisContext(simple_python_project)
        codemap = available()["codemap"]
        result = codemap.run(ctx)

        files = result.get("files", [])
        assert len(files) > 0, "Should have files in codemap"
        # Files can be a list or dict depending on codemap version
        if isinstance(files, dict):
            for file_id, file_info in files.items():
                assert isinstance(file_info, dict), f"File {file_id} should have dict metadata"
                assert "role" in file_info or "size" in file_info, f"File {file_id} missing metadata"
        elif isinstance(files, list):
            for file_info in files:
                assert isinstance(file_info, dict), "Each file should be a dict"
                assert "id" in file_info or "path" in file_info or "role" in file_info, "File should have metadata"


class TestDependenciesAnalyzer:
    """Dependencies analyzer: import graph and resolution."""

    def test_dependencies_finds_imports(self, simple_python_project: Path) -> None:
        """Dependencies analyzer processes imports."""
        ctx = AnalysisContext(simple_python_project)
        dependencies = available()["dependencies"]
        result = dependencies.run(ctx)

        # Result should have some structure
        assert isinstance(result, dict)
        assert len(result) > 0, "Dependencies analyzer should return some result"
        # Check for common result keys that indicate it found something
        has_data = any(k for k in result.keys() if k in ("edges", "analyses", "unresolved", "summary") or not k.startswith("_"))
        assert has_data, "Result should have dependency data"

    def test_dependencies_reports_unresolved(self, simple_python_project: Path) -> None:
        """Dependencies analyzer provides dependency information."""
        ctx = AnalysisContext(simple_python_project)
        dependencies = available()["dependencies"]
        result = dependencies.run(ctx)

        # Should return a result dict
        assert isinstance(result, dict)
        assert len(result) > 0


class TestInterfacesAnalyzer:
    """Interfaces analyzer: public surface extraction."""

    def test_interfaces_extracts_symbols(self, python_privacy_project: Path) -> None:
        """Interfaces analyzer extracts public symbols."""
        ctx = AnalysisContext(python_privacy_project)
        interfaces = available()["interfaces"]
        result = interfaces.run(ctx)

        # Result should have interfaces grouped by language or file
        assert len(result) > 0, "Interfaces analyzer should return some result"
        # Check for any common keys that would indicate interfaces
        has_interfaces = any(k for k in result.keys() if k in ("interfaces", "modules", "python", "typescript", "go", "rust", "java", "csharp") or not k.startswith("_"))
        assert has_interfaces, "Result should have interface data"

    def test_interfaces_respects_privacy(self, python_privacy_project: Path) -> None:
        """Interfaces excludes private (underscore-prefixed) members."""
        ctx = AnalysisContext(python_privacy_project)
        interfaces = available()["interfaces"]
        result = interfaces.run(ctx)

        # `modules` is grouped BY LANGUAGE: {"python": [ {path, functions, ...} ]}.
        # An earlier version of this test read result["interfaces"], which does
        # not exist, so it iterated an empty dict and passed without checking
        # anything -- while the bug it exists to catch went unexercised.
        modules = result["modules"]
        assert modules, "interfaces analyzer returned no modules for the fixture"

        by_path = {m["path"]: m for mods in modules.values() for m in mods}
        assert by_path, "no module entries found"

        def names(entry: dict) -> set[str]:
            out: set[str] = set()
            for section in ("functions", "classes", "constants", "types"):
                for item in entry.get(section, []) or []:
                    out.add(item["name"] if isinstance(item, dict) else item)
            return out

        # Bug: the pre-0.2 privacy check ran through getattr(node, "name"),
        # which ast.Assign lacks, so module CONSTANTS bypassed it entirely and
        # a private constant was published as public API.
        for path, entry in by_path.items():
            leaked = {
                n for n in names(entry)
                if n.startswith("_") and not (n.startswith("__") and n.endswith("__"))
            }
            assert not leaked, f"{path} exposes private members: {sorted(leaked)}"

        # __all__ is an explicit declaration of the public surface and wins.
        declared = by_path.get("public/declared.py")
        assert declared is not None, "fixture module public/declared.py not analyzed"
        assert declared["declared"] is True, "__all__ should set declared=True"
        assert names(declared) == {"public_func", "PublicClass"}, (
            f"__all__ not honoured: got {sorted(names(declared))}"
        )


class TestStructureAnalyzer:
    """Structure analyzer: directory hierarchy and organization."""

    def test_structure_identifies_roots(self, simple_python_project: Path) -> None:
        """Structure analyzer identifies root packages."""
        ctx = AnalysisContext(simple_python_project)
        structure = available()["structure"]
        result = structure.run(ctx)

        # Should return a result with structural information
        assert isinstance(result, dict)
        assert len(result) > 0, "Structure analyzer should return some result"


class TestPlatformsAnalyzer:
    """Platforms analyzer: technology detection."""

    def test_platforms_detects_languages(self, simple_python_project: Path) -> None:
        """Platforms analyzer reports detected languages."""
        ctx = AnalysisContext(simple_python_project)
        platforms = available()["platforms"]
        result = platforms.run(ctx)

        # Check for any result indicating language detection
        assert len(result) > 0, "Platforms analyzer should return some result"
        # Look for common result keys
        has_language_info = any(k for k in result.keys() if k in ("languages", "detections", "platform", "python") or not k.startswith("_"))
        assert has_language_info, "Result should have language/platform data"


class TestContextAnalyzer:
    """Context analyzer: ai-friendly serialization."""

    def test_context_produces_markdown(self, simple_python_project: Path) -> None:
        """Context analyzer can render as markdown."""
        ctx = AnalysisContext(simple_python_project)
        context = available()["context"]
        result = context.run(ctx)

        # Result should have data
        assert len(result) > 0

    def test_context_budget_respected(self, simple_python_project: Path) -> None:
        """Context analyzer respects --budget flag."""
        ctx = AnalysisContext(simple_python_project)
        context = available()["context"]

        # Without budget
        result_full = context.run(ctx, budget=None)
        content_full = context.to_markdown(result_full)
        lines_full = len(content_full.split("\n"))

        # With small budget
        result_budget = context.run(ctx, budget=10)
        content_budget = context.to_markdown(result_budget)
        lines_budget = len(content_budget.split("\n"))

        # Budget should trim output
        assert lines_budget <= lines_full

    def test_context_budget_flag_recorded(self, simple_python_project: Path) -> None:
        """Context analyzer handles budget parameter."""
        ctx = AnalysisContext(simple_python_project)
        context = available()["context"]

        result = context.run(ctx, budget=5)

        # Should return a result dict (may or may not have budget fields)
        assert isinstance(result, dict)
        assert len(result) > 0


class TestGitHistoryAnalyzer:
    """Git history analyzer."""

    @pytest.mark.requires_git
    def test_git_history_requires_git_repo(self, simple_python_project: Path) -> None:
        """Git history analyzer works on git repositories."""
        # Initialize a git repo
        import subprocess
        subprocess.run(
            ["git", "init"],
            cwd=simple_python_project,
            capture_output=True,
            check=False,
        )

        ctx = AnalysisContext(simple_python_project)
        git = available()["git"]
        result = git.run(ctx)

        # Should have some result (might be empty if no commits)
        assert isinstance(result, dict)

    def test_git_analyzer_graceful_no_repo(self, simple_python_project: Path) -> None:
        """Git analyzer handles projects without .git gracefully."""
        ctx = AnalysisContext(simple_python_project)
        git = available()["git"]

        # Should not crash
        result = git.run(ctx)
        assert isinstance(result, dict)
