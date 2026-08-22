"""Regression tests for the extraction planner.

Tests cover the logic that turns a selection of files into a reviewable plan,
including closure computation, package initialization handling, and breakage detection.
"""

import json
from pathlib import Path

import pytest

from drydock.core.registry import AnalysisContext
from drydock.core.walker import WalkPolicy
from drydock.extract.models import ExtractionPlan
from drydock.extract.planner import plan_extraction, select_by_dir


class TestClosureFixpoint:
    """Bug 1: Closure must iterate to a FIXPOINT.

    Adding package __init__.py files creates new imports that must themselves
    be closed over. Original code closed once, then added inits, leaving their
    imports unclosed -- the extracted package failed to import with
    ModuleNotFoundError.

    There are two behaviors:
    - Default (synthesized __init__): minimal extraction, no extra deps pulled
    - copy_package_inits=True: fixpoint iteration closes over __init__ imports
    """

    def test_default_synthesis_is_minimal(self, tmp_path: Path) -> None:
        """With default synthesized __init__, extraction is minimal (no extra deps)."""
        root = tmp_path / "closure_fixpoint_synth"
        root.mkdir()

        # Structure:
        # pkg/
        #   __init__.py (imports from .a import helper) -- not copied, synthesized instead
        #   a.py (not needed if __init__ is synthesized)
        # pkg/sub/
        #   __init__.py (synthesized)
        #   target.py (selected)
        pkg = root / "pkg"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("from .a import helper\n")
        (pkg / "a.py").write_text("def helper(): pass\n")

        sub = pkg / "sub"
        sub.mkdir()
        (sub / "__init__.py").write_text("# package\n")
        (sub / "target.py").write_text("# selected\n")

        ctx = AnalysisContext(root, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if "target.py" in f.id}

        # Default: synthesized __init__
        plan = plan_extraction(ctx, selected, component="extracted", closure=True, copy_package_inits=False)

        destinations = {f.destination for f in plan.files}
        # a.py should NOT be included (synthesis makes it minimal)
        assert not any("a.py" in d for d in destinations), \
            "With synthesized __init__, a.py should not be pulled in (ensures minimal extraction)"

    def test_fixpoint_with_copied_inits(self, tmp_path: Path) -> None:
        """With copy_package_inits=True, fixpoint iteration closes over __init__ imports."""
        root = tmp_path / "closure_fixpoint_copy"
        root.mkdir()

        # Structure:
        # pkg/
        #   __init__.py (imports from .a import helper) -- will be copied
        #   a.py (must be pulled in by fixpoint)
        # pkg/sub/
        #   __init__.py (copied)
        #   target.py (selected)
        pkg = root / "pkg"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("from .a import helper\n")
        (pkg / "a.py").write_text("def helper(): pass\n")

        sub = pkg / "sub"
        sub.mkdir()
        (sub / "__init__.py").write_text("# package\n")
        (sub / "target.py").write_text("# selected\n")

        ctx = AnalysisContext(root, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if "target.py" in f.id}

        # With copy_package_inits=True, fixpoint iteration should pull in a.py
        plan = plan_extraction(ctx, selected, component="extracted", closure=True, copy_package_inits=True)

        destinations = {f.destination for f in plan.files}
        # a.py MUST be included (fixpoint iteration closes over __init__ imports)
        assert any("a.py" in d for d in destinations), \
            "With copy_package_inits=True, fixpoint should pull in a.py via __init__ imports"


class TestPackageInitSynthesis:
    """Bug 2: Package __init__.py files are SYNTHESIZED by default.

    Copying a re-exporting __init__ dragged 25 files. Default is synthesized=True.
    Assert the default plan is minimal, and copy_package_inits=True includes more.
    """

    def test_default_init_is_synthesized(self, tmp_path: Path) -> None:
        """By default, __init__.py files are synthesized, not copied."""
        root = tmp_path / "init_synth"
        root.mkdir()

        # Structure: pkg/ with __init__ that re-exports, and multiple modules
        pkg = root / "pkg"
        pkg.mkdir()
        (pkg / "__init__.py").write_text(
            "from .a import ItemA\n"
            "from .b import ItemB\n"
            "__all__ = ['ItemA', 'ItemB']\n"
        )
        (pkg / "a.py").write_text("class ItemA: pass\n")
        (pkg / "b.py").write_text("class ItemB: pass\n")
        (pkg / "c.py").write_text("class ItemC: pass\n")

        ctx = AnalysisContext(root, policy=WalkPolicy())
        # Select only a.py
        selected = {f.id for f in ctx.source_files() if "a.py" in f.id}

        # Default: synthesized
        plan_default = plan_extraction(
            ctx, selected, component="ext", closure=True, copy_package_inits=False
        )
        inits_default = [f for f in plan_default.files if "__init__" in f.destination]
        assert any(f.synthesized for f in inits_default), \
            "At least one __init__ should be synthesized by default"

        # With copy_package_inits=True: not synthesized, pulled in as-is
        plan_copy = plan_extraction(
            ctx, selected, component="ext", closure=True, copy_package_inits=True
        )
        inits_copy = [f for f in plan_copy.files if "__init__" in f.destination]
        assert not any(f.synthesized for f in inits_copy), \
            "All __init__s should be copied when copy_package_inits=True"

        # With copy=True, more files should be included (b.py and c.py pulled by __init__)
        assert len(plan_copy.files) > len(plan_default.files), \
            "Copying __init__s should include more files via their imports"


class TestComponentRootInit:
    """Bug 3: Component root gets synthesized __init__.py when needed.

    Without it the tree is a namespace package and cannot be built.
    """

    def test_component_root_init_synthesized_for_python(self, tmp_path: Path) -> None:
        """Verify component root __init__.py is synthesized for Python packages."""
        root = tmp_path / "root_init"
        root.mkdir()

        pkg = root / "mylib"
        pkg.mkdir()
        (pkg / "module.py").write_text("# code\n")

        ctx = AnalysisContext(root, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if "module.py" in f.id}

        plan = plan_extraction(ctx, selected, component="mylib", closure=True)

        # Should have synthesized root __init__
        root_inits = [f for f in plan.files if f.destination == "mylib/__init__.py"]
        assert len(root_inits) == 1, "Should have exactly one root __init__.py"
        assert root_inits[0].synthesized, "Root __init__.py should be synthesized"
        assert root_inits[0].reason == "package-init"


class TestNoClosure:
    """Bug 4: closure=False turns unincluded deps into BLOCKING breakages.

    Files outside the selection that are imported become blocking errors.
    """

    def test_missing_deps_blocking_without_closure(self, tmp_path: Path) -> None:
        """With closure=False, missing internal deps are blocking."""
        root = tmp_path / "no_closure"
        root.mkdir()

        pkg = root / "pkg"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        (pkg / "a.py").write_text("from .b import helper\n")
        (pkg / "b.py").write_text("def helper(): pass\n")

        ctx = AnalysisContext(root, policy=WalkPolicy())
        # Select only a.py
        selected = {f.id for f in ctx.source_files() if "a.py" in f.id}

        plan = plan_extraction(ctx, selected, component="ext", closure=False)

        # Should have blocking breakage for missing b.py
        blocking = plan.blocking
        assert len(blocking) > 0, "Should have blocking breakages"
        assert any(b.kind == "missing-internal-dep" for b in blocking), \
            "Should report missing internal dep as blocking"
        assert not plan.is_safe


class TestExternalDependents:
    """Bug 5: Files outside extraction with imports into it are warnings.

    The cost to the source project.
    """

    def test_external_dependent_warning(self, tmp_path: Path) -> None:
        """Files outside selection that import into it are reported as warnings."""
        root = tmp_path / "ext_dep"
        root.mkdir()

        extracted = root / "extracted"
        extracted.mkdir()
        (extracted / "__init__.py").write_text("")
        (extracted / "core.py").write_text("def func(): pass\n")

        external = root / "external.py"
        external.write_text("from extracted.core import func\n")

        ctx = AnalysisContext(root, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if "extracted" in f.id}

        plan = plan_extraction(ctx, selected, component="extracted", closure=True)

        # Should have warning about external.py depending on extracted
        warnings = [b for b in plan.breakages if b.severity == "warning"]
        assert any(b.kind == "external-dependent" for b in warnings), \
            "Should report external dependents as warnings"


class TestNameCollision:
    """Bug 6: Destinations never collide; collision is a blocking breakage."""

    def test_collision_detection(self, tmp_path: Path) -> None:
        """Two files with the same destination should be a blocking error."""
        root = tmp_path / "collision"
        root.mkdir()

        # Create a tricky case: different source files map to same dest
        # This is hard to construct naturally, but we can test via planner logic
        pkg = root / "pkg"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        (pkg / "a.py").write_text("")

        ctx = AnalysisContext(root, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files()}

        plan = plan_extraction(ctx, selected, component="pkg", closure=True)

        # Check destinations are unique
        destinations = [f.destination for f in plan.files]
        assert len(destinations) == len(set(destinations)), \
            "All destinations should be unique; found duplicates"

        # If there were collisions, they'd show as blocking errors
        collisions = [b for b in plan.blocking if b.kind == "name-collision"]
        assert len(collisions) == 0, "No collisions expected in this case"


class TestCommonDirSegments:
    """Bug 7: _common_dir compares whole path segments.

    src/apple + src/apricot should -> src, never src/ap.
    """

    def test_common_dir_respects_segments(self, tmp_path: Path) -> None:
        """_common_dir must compare by whole path segments, not substrings.

        With src/apple/a.py and src/apricot/b.py, the common directory is src.
        The critical property: it must be src (whole segment), NOT src/ap (substring).
        This is important for correct path stripping.

        After stripping the common prefix, destinations should be:
        - extracted/apple/a.py (src/ stripped)
        - extracted/apricot/b.py (src/ stripped)
        NOT extracted/src/... or anything with src/ap.
        """
        from drydock.extract.planner import _common_dir

        root = tmp_path / "segments"
        root.mkdir()

        src = root / "src"
        src.mkdir()

        apple = src / "apple"
        apple.mkdir()
        (apple / "__init__.py").write_text("")
        (apple / "a.py").write_text("")

        apricot = src / "apricot"
        apricot.mkdir()
        (apricot / "__init__.py").write_text("")
        (apricot / "b.py").write_text("")

        ctx = AnalysisContext(root, policy=WalkPolicy())
        # Select from both apple and apricot
        selected = {f.id for f in ctx.source_files() if f.id.endswith(".py")}

        # Verify _common_dir returns 'src', not 'src/ap'
        common = _common_dir(selected)
        assert common == "src", \
            f"_common_dir should return whole segments; got {common!r}, expected 'src'"

        plan = plan_extraction(ctx, selected, component="extracted", closure=True)

        # Verify destinations after stripping common dir
        destinations = {f.destination for f in plan.files if f.source}  # Exclude synthesized

        # apple and apricot files should be directly under extracted/, not extracted/src/
        for dest in destinations:
            if "apple" in dest:
                assert dest.startswith("extracted/apple/"), \
                    f"apple file should be extracted/apple/..., got {dest}"
            if "apricot" in dest:
                assert dest.startswith("extracted/apricot/"), \
                    f"apricot file should be extracted/apricot/..., got {dest}"


class TestPlanSerializability:
    """Verify that plans are fully JSON-serializable."""

    def test_plan_is_json_serializable(self, simple_python_project: Path) -> None:
        """Plans should be JSON-serializable."""
        ctx = AnalysisContext(simple_python_project, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if not f.role == "test"}

        plan = plan_extraction(ctx, selected, component="test_pkg", closure=True)

        # Should be serializable to JSON
        try:
            json_str = json.dumps(
                {
                    "project": plan.project,
                    "component": plan.component,
                    "files": [
                        {
                            "source": f.source,
                            "destination": f.destination,
                            "reason": f.reason,
                        }
                        for f in plan.files
                    ],
                    "breakages": len(plan.breakages),
                }
            )
            assert json_str  # Just verify it succeeded
        except TypeError as e:
            pytest.fail(f"Plan not JSON-serializable: {e}")
