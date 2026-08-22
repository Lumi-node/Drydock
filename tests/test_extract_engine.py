"""Regression tests for the extraction engine.

Tests cover the safety guarantees: never touching the source, staging correctly,
handling non-empty destinations, validating paths, and ensuring the source
remains unchanged after all operations.
"""

import hashlib
import json
import shutil
import tempfile
try:  # tomllib is stdlib from 3.11; tomli is the 3.10 backport (dev extra)
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - only on Python 3.10
    import tomli as tomllib
from pathlib import Path
from typing import Callable

import pytest

from drydock.core.registry import AnalysisContext
from drydock.core.walker import WalkPolicy
from drydock.extract import (
    ExtractionError,
    execute_plan,
    plan_extraction,
)
from drydock.extract.packaging import generate_packaging
from drydock.extract.report import render_extraction_md, render_component_readme


def hash_tree(root: Path) -> str:
    """Compute SHA256 hash of all files in a tree (content + names)."""
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file():
            h.update(p.relative_to(root).as_posix().encode())
            h.update(p.read_bytes())
    return h.hexdigest()


class TestSourceNotTouched:
    """Bug 8 & 12: Refuses to extract INTO source, and source unchanged after.

    Source is never touched. Extraction refuses destinations that resolve inside
    the source tree. The source project is byte-for-byte unchanged after every
    extraction attempt (including failures).
    """

    def test_refuses_extract_into_source(self, simple_python_project: Path) -> None:
        """Refuse to extract INTO the source project."""
        root = simple_python_project

        ctx = AnalysisContext(root, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if not f.role == "test"}
        plan = plan_extraction(ctx, selected, component="test_pkg", closure=True)

        # Try to extract into a subdirectory of source
        output = root / "output"

        with pytest.raises(ExtractionError) as exc_info:
            execute_plan(plan, output)

        assert "extract into the source project" in str(exc_info.value).lower()

    def test_refuses_extract_into_parent_of_source(self, tmp_path: Path) -> None:
        """Refuse to extract into a parent of the source project."""
        # Create structure: tmp_path/project/src
        project = tmp_path / "project"
        project.mkdir()
        src = project / "src"
        src.mkdir()
        (src / "module.py").write_text("# code\n")

        ctx = AnalysisContext(project, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files()}
        plan = plan_extraction(ctx, selected, component="pkg", closure=True)

        # Try to extract to parent (tmp_path)
        with pytest.raises(ExtractionError) as exc_info:
            execute_plan(plan, tmp_path)

        assert "parent of the source project" in str(exc_info.value).lower()

    def test_source_unchanged_after_failed_extraction(
        self, simple_python_project: Path, tmp_path: Path
    ) -> None:
        """Source remains unchanged after a failed extraction."""
        root = simple_python_project

        # Hash the source before
        hash_before = hash_tree(root)

        ctx = AnalysisContext(root, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if not f.role == "test"}

        # Create a plan with blocking issues
        plan = plan_extraction(ctx, selected, component="pkg", closure=False)

        # Try extraction without allow_blocking; should fail
        output = tmp_path / "output"
        try:
            execute_plan(plan, output, allow_blocking=False)
        except ExtractionError:
            pass  # Expected to fail

        # Hash after
        hash_after = hash_tree(root)
        assert hash_before == hash_after, "Source should be unchanged after failed extraction"

    def test_source_unchanged_after_successful_extraction(
        self, simple_python_project: Path, tmp_path: Path
    ) -> None:
        """Source remains unchanged after successful extraction."""
        root = simple_python_project

        hash_before = hash_tree(root)

        ctx = AnalysisContext(root, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if not f.role == "test"}
        plan = plan_extraction(ctx, selected, component="pkg", closure=True)

        output = tmp_path / "output"
        execute_plan(plan, output)

        hash_after = hash_tree(root)
        assert hash_before == hash_after, "Source should be unchanged after successful extraction"


class TestNonEmptyDestination:
    """Bug 9: Refuses non-empty destination without force.

    Non-empty output requires explicit force=True. Existing contents survive
    if extraction fails.
    """

    def test_refuses_non_empty_destination(
        self, simple_python_project: Path, tmp_path: Path
    ) -> None:
        """Refuse to extract into non-empty destination without force."""
        root = simple_python_project

        ctx = AnalysisContext(root, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if not f.role == "test"}
        plan = plan_extraction(ctx, selected, component="pkg", closure=True)

        # Create non-empty destination
        output = tmp_path / "output"
        output.mkdir()
        sentinel = output / "sentinel.txt"
        sentinel.write_text("existing content\n")

        # Should fail without force
        with pytest.raises(ExtractionError) as exc_info:
            execute_plan(plan, output, force=False)

        assert "not empty" in str(exc_info.value).lower()

        # Sentinel should still exist
        assert sentinel.exists(), "Existing content should survive failed extraction"

    def test_allows_non_empty_with_force(
        self, simple_python_project: Path, tmp_path: Path
    ) -> None:
        """Allow extraction into non-empty destination with force=True."""
        root = simple_python_project

        ctx = AnalysisContext(root, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if not f.role == "test"}
        plan = plan_extraction(ctx, selected, component="pkg", closure=True)

        # Create non-empty destination
        output = tmp_path / "output"
        output.mkdir()
        old_file = output / "old.txt"
        old_file.write_text("old\n")

        # Should succeed with force
        result = execute_plan(plan, output, force=True)

        # Output should exist and be non-empty
        assert output.exists(), "Output should be created"
        assert result.files_written > 0, "Files should be written"

        # Old file should be gone (replaced)
        assert not old_file.exists(), "Old contents should be replaced"


class TestBlockingBreakages:
    """Bug 10: Refuses plans with blocking breakages unless allow_blocking."""

    def test_refuses_blocking_breakages(
        self, simple_python_project: Path, tmp_path: Path
    ) -> None:
        """Refuse to extract a plan with blocking breakages."""
        root = simple_python_project

        ctx = AnalysisContext(root, policy=WalkPolicy())
        # Select a single file with internal deps
        selected = {
            f.id for f in ctx.source_files()
            if f.id.endswith("core.py")
        }

        plan = plan_extraction(ctx, selected, component="pkg", closure=False)

        # Fixture must produce blocking issues
        assert plan.blocking, "fixture must produce blocking issues"
        output = tmp_path / "output"

        with pytest.raises(ExtractionError) as exc_info:
            execute_plan(plan, output, allow_blocking=False)

        assert "blocking" in str(exc_info.value).lower()

    def test_allows_blocking_with_flag(
        self, simple_python_project: Path, tmp_path: Path
    ) -> None:
        """With allow_blocking=True, proceed despite blocking breakages."""
        root = simple_python_project

        ctx = AnalysisContext(root, policy=WalkPolicy())
        selected = {
            f.id for f in ctx.source_files()
            if f.id.endswith("core.py")
        }

        plan = plan_extraction(ctx, selected, component="pkg", closure=False)

        # Fixture must produce blocking issues
        assert plan.blocking, "fixture must produce blocking issues"
        output = tmp_path / "output"
        # Should not raise
        result = execute_plan(plan, output, allow_blocking=True)
        assert result.files_written > 0


class TestUnsafeDestinations:
    """Bug 11: Rejects destinations that escape output root via .. or /.

    Inject unsafe paths into a plan and verify they're rejected at write time.
    """

    def test_rejects_escape_via_parent_dirs(
        self, simple_python_project: Path, tmp_path: Path
    ) -> None:
        """Reject destination with .. that escapes output root.

        Note: PlannedFile is frozen, so we must create a new plan with modified files.
        """
        root = simple_python_project

        ctx = AnalysisContext(root, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if not f.role == "test"}
        plan = plan_extraction(ctx, selected, component="pkg", closure=True)

        # Create a modified plan with unsafe destination
        # We must create new PlannedFile objects since they're frozen
        from drydock.extract.models import PlannedFile
        if plan.files:
            # Replace first file with unsafe destination
            original = plan.files[0]
            unsafe_file = PlannedFile(
                source=original.source,
                destination="../../evil.py",
                reason=original.reason,
                lang=original.lang,
                rewrites=original.rewrites,
                synthesized=original.synthesized,
            )
            plan.files = [unsafe_file] + plan.files[1:]

        output = tmp_path / "output"

        with pytest.raises(ExtractionError) as exc_info:
            execute_plan(plan, output)

        error_msg = str(exc_info.value).lower()
        assert "escape" in error_msg or "unsafe" in error_msg

    def test_rejects_absolute_paths(
        self, simple_python_project: Path, tmp_path: Path
    ) -> None:
        """Reject absolute destination paths."""
        root = simple_python_project

        ctx = AnalysisContext(root, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if not f.role == "test"}
        plan = plan_extraction(ctx, selected, component="pkg", closure=True)

        # Create a modified plan with absolute destination
        from drydock.extract.models import PlannedFile
        if plan.files:
            original = plan.files[0]
            unsafe_file = PlannedFile(
                source=original.source,
                destination="/etc/passwd",
                reason=original.reason,
                lang=original.lang,
                rewrites=original.rewrites,
                synthesized=original.synthesized,
            )
            plan.files = [unsafe_file] + plan.files[1:]

        output = tmp_path / "output"

        with pytest.raises(ExtractionError) as exc_info:
            execute_plan(plan, output)

        assert "unsafe" in str(exc_info.value).lower()


class TestStagingCleanup:
    """Bug 13: No staging directory left behind after a failure."""

    def test_staging_cleaned_on_failure(
        self, simple_python_project: Path, tmp_path: Path
    ) -> None:
        """Staging directory is removed after a failed extraction."""
        root = simple_python_project

        ctx = AnalysisContext(root, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if not f.role == "test"}
        plan = plan_extraction(ctx, selected, component="pkg", closure=True)

        output = tmp_path / "output"

        # Create a modified plan with unsafe destination
        from drydock.extract.models import PlannedFile
        if plan.files:
            original = plan.files[0]
            unsafe_file = PlannedFile(
                source=original.source,
                destination="../evil.py",
                reason=original.reason,
                lang=original.lang,
                rewrites=original.rewrites,
                synthesized=original.synthesized,
            )
            plan.files = [unsafe_file] + plan.files[1:]

        try:
            execute_plan(plan, output)
        except ExtractionError:
            pass

        # No staging directories should be left behind
        staging_dirs = list(output.parent.glob(".drydock-extract-*"))
        assert len(staging_dirs) == 0, f"Staging dirs not cleaned: {staging_dirs}"


class TestParentDirectoryCreation:
    """Bug 14: Extraction into path whose parent doesn't exist works.

    Staging is created beside the destination, so the parent must be made first.
    This was a real crash.
    """

    def test_creates_parent_directory(
        self, simple_python_project: Path, tmp_path: Path
    ) -> None:
        """Extract into a path whose parent doesn't exist yet."""
        root = simple_python_project

        ctx = AnalysisContext(root, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if not f.role == "test"}
        plan = plan_extraction(ctx, selected, component="pkg", closure=True)

        # Output path with non-existent parent
        output = tmp_path / "new_parent" / "new_child" / "output"
        assert not output.parent.exists(), "Parent should not exist initially"

        result = execute_plan(plan, output)

        assert output.exists(), "Output should be created with parent"
        assert result.files_written > 0


class TestPackagingGeneration:
    """Bug 22-26: Generated packaging files are valid and complete."""

    def test_package_json_is_valid_json(self, simple_python_project: Path) -> None:
        """Generated package.json is valid JSON (no comments)."""
        ctx = AnalysisContext(simple_python_project, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if not f.role == "test"}
        plan = plan_extraction(ctx, selected, component="test_pkg", closure=True)
        plan.languages.append("javascript")

        packaging = generate_packaging(plan)

        if "package.json" in packaging:
            content = packaging["package.json"]
            try:
                json.loads(content)
            except json.JSONDecodeError as e:
                pytest.fail(f"Generated package.json is not valid JSON: {e}")

    def test_pyproject_toml_is_valid_toml(self, simple_python_project: Path) -> None:
        """Generated pyproject.toml is valid TOML."""
        ctx = AnalysisContext(simple_python_project, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if not f.role == "test"}
        plan = plan_extraction(ctx, selected, component="test_pkg", closure=True)

        packaging = generate_packaging(plan)

        if "pyproject.toml" in packaging:
            content = packaging["pyproject.toml"]
            try:
                tomllib.loads(content)
            except Exception as e:
                pytest.fail(f"Generated pyproject.toml is not valid TOML: {e}")

    def test_pyproject_has_wheel_packages(self, simple_python_project: Path) -> None:
        """pyproject.toml declares [tool.hatch.build.targets.wheel] packages."""
        ctx = AnalysisContext(simple_python_project, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if not f.role == "test"}
        plan = plan_extraction(ctx, selected, component="test_pkg", closure=True)

        packaging = generate_packaging(plan)

        assert "pyproject.toml" in packaging, "fixture must generate pyproject.toml"
        content = packaging["pyproject.toml"]
        parsed = tomllib.loads(content)

        # Must have the wheel packages declaration
        assert "tool" in parsed, "Missing [tool] section"
        assert "hatch" in parsed["tool"], "Missing [tool.hatch] section"
        assert "build" in parsed["tool"]["hatch"], "Missing [tool.hatch.build] section"
        assert "targets" in parsed["tool"]["hatch"]["build"], \
            "Missing [tool.hatch.build.targets] section"
        assert "wheel" in parsed["tool"]["hatch"]["build"]["targets"], \
            "Missing [tool.hatch.build.targets.wheel] section"
        assert "packages" in parsed["tool"]["hatch"]["build"]["targets"]["wheel"], \
            "Missing packages in [tool.hatch.build.targets.wheel]"

    def test_cargo_toml_is_valid_toml(self, rust_project: Path) -> None:
        """Generated Cargo.toml is valid TOML."""
        ctx = AnalysisContext(rust_project, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files()}
        plan = plan_extraction(ctx, selected, component="my_lib", closure=True)
        plan.languages = ["rust"]

        packaging = generate_packaging(plan)

        if "Cargo.toml" in packaging:
            content = packaging["Cargo.toml"]
            try:
                tomllib.loads(content)
            except Exception as e:
                pytest.fail(f"Generated Cargo.toml is not valid TOML: {e}")

    def test_no_packaging_overwrites_plan_files(self, tmp_path: Path) -> None:
        """Packaging never overwrites files the plan is already copying.

        When files are already explicitly copied in plan.files, packaging should
        not generate conflicting content for them (though it may still include
        them in the output package).
        """
        root = tmp_path / "no_overwrite"
        root.mkdir()

        pkg = root / "pkg"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")

        ctx = AnalysisContext(root, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files()}
        plan = plan_extraction(ctx, selected, component="pkg", closure=True)

        # The property this test is named for: packaging must NOT generate a
        # file the plan is already copying, or it would silently clobber the
        # component's real build file. Asserting merely that some files were
        # generated would pass against an implementation that overwrites.
        baseline = generate_packaging(plan)
        assert "pyproject.toml" in baseline, (
            "a Python component should get a generated pyproject.toml"
        )

        from drydock.extract.models import PlannedFile
        plan.files.append(
            PlannedFile(source="pyproject.toml",
                        destination="pkg/pyproject.toml",
                        reason="selected", lang=None)
        )
        plan.files.append(
            PlannedFile(source="pyproject.toml",
                        destination="pyproject.toml",
                        reason="selected", lang=None)
        )
        guarded = generate_packaging(plan)
        assert "pyproject.toml" not in guarded, (
            "packaging overwrote a file the plan was already copying"
        )

    def test_packaging_output_deterministic(self, simple_python_project: Path) -> None:
        """Same plan produces identical packaging output."""
        ctx = AnalysisContext(simple_python_project, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if not f.role == "test"}
        plan = plan_extraction(ctx, selected, component="test_pkg", closure=True)

        # Generate twice
        pkg1 = generate_packaging(plan)
        pkg2 = generate_packaging(plan)

        assert pkg1 == pkg2, "Packaging output should be deterministic"

    def test_rendering_markdown_works(self, simple_python_project: Path, tmp_path: Path) -> None:
        """Extraction markdown report renders correctly."""
        ctx = AnalysisContext(simple_python_project, policy=WalkPolicy())
        selected = {f.id for f in ctx.source_files() if not f.role == "test"}
        plan = plan_extraction(ctx, selected, component="test_pkg", closure=True)

        output = tmp_path / "output"
        result = execute_plan(plan, output)

        # render_extraction_md should work
        md = render_extraction_md(plan, result)
        assert isinstance(md, str)
        assert "test_pkg" in md

        # render_component_readme should work
        readme = render_component_readme(plan)
        assert isinstance(readme, str)
        assert "test_pkg" in readme
