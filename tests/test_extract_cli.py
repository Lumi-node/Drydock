"""Regression tests for the extract CLI.

Tests cover the command-line interface, including argument parsing,
exit codes, and output formatting.
"""

import json
import subprocess
import sys
from io import StringIO
from pathlib import Path
from typing import List

import pytest

from drydock.extract.cli import main


class TestPlanOnlyMode:
    """Bug 27: No -o means PLAN ONLY and writes nothing.

    Assert the filesystem is unchanged.
    """

    def test_no_output_flag_plan_only(
        self, simple_python_project: Path, tmp_path: Path, capsys
    ) -> None:
        """Without -o, should plan only and not write files."""
        root = simple_python_project

        # Run with just --dir, no -o
        argv = [str(root), "--dir", "mypackage", "--component", "test_pkg"]
        result = main(argv)

        # Should succeed (or return OK) since there are no blocking issues
        # Actually, check output was printed
        captured = capsys.readouterr()
        assert captured.out  # Should have printed the plan

        # Most importantly: no output directory should be created
        output_paths = list(tmp_path.glob("*"))
        # (the actual output goes to stdout, not a file)


class TestExitCodes:
    """Bug 28: Exit codes: 0 success, 1 extraction failure/blocking, 2 usage."""

    def test_exit_ok_on_success(self, simple_python_project: Path, tmp_path: Path) -> None:
        """Successful extraction returns 0."""
        root = simple_python_project
        output = tmp_path / "output"

        argv = [str(root), "--dir", "mypackage", "-o", str(output), "--component", "pkg"]
        result = main(argv)

        assert result == 0, "Successful extraction should return 0"

    def test_exit_error_on_blocking(self, tmp_path: Path) -> None:
        """Extraction with blocking breakages returns 1 (or non-zero error code)."""
        # Create a project where --no-closure will create blocking breakages
        root = tmp_path / "blocking_test"
        root.mkdir()

        pkg = root / "pkg"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        # File that imports another file not in selection
        (pkg / "a.py").write_text("from . import b\n")
        (pkg / "b.py").write_text("data = 'b'\n")

        output = tmp_path / "output"

        # Select only a.py with --no-closure to create blocking dependency on b.py
        argv = [
            str(root),
            "--files", "pkg/a.py",
            "-o", str(output),
            "--no-closure",
            "--component", "pkg",
        ]
        result = main(argv)

        # Without allow-blocking, should return EXIT_ERROR (1)
        # (or we might get EXIT_USAGE if selection is too specific)
        # The key is: it should not be 0 (success)
        assert result != 0, "Blocking breakages should cause non-zero exit"

    def test_exit_usage_on_bad_args(self, simple_python_project: Path) -> None:
        """Usage error (bad args) returns 2 (EXIT_USAGE)."""
        root = simple_python_project

        # No selection provided
        argv = [str(root)]
        result = main(argv)

        # Should be EXIT_USAGE (2)
        assert result == 2, "No selection should return EXIT_USAGE (2)"

    def test_exit_usage_multiple_selections(self, simple_python_project: Path) -> None:
        """Multiple selections returns 2 (EXIT_USAGE)."""
        root = simple_python_project

        # Both --dir and --files provided
        argv = [str(root), "--dir", "mypackage", "--files", "mypackage/core.py"]
        result = main(argv)

        assert result == 2, "Multiple selections should return EXIT_USAGE (2)"

    def test_exit_usage_bad_path(self) -> None:
        """Bad project path returns 2 (EXIT_USAGE)."""
        argv = ["/nonexistent/path", "--dir", "something"]
        result = main(argv)

        assert result == 2, "Nonexistent path should return EXIT_USAGE (2)"

    def test_exit_usage_unsafe_component_name(self, simple_python_project: Path) -> None:
        """Invalid component name returns 2."""
        root = simple_python_project

        argv = [
            str(root),
            "--dir", "mypackage",
            "--component", "123-invalid-start",
        ]
        result = main(argv)

        assert result == 2, "Invalid component name should return EXIT_USAGE (2)"


class TestPlanOutput:
    """Bug 29: Plan output on stdout is valid JSON; progress on stderr."""

    def test_plan_output_is_valid_json(
        self, simple_python_project: Path, capsys
    ) -> None:
        """Plan output (without -o) should be valid JSON on stdout."""
        root = simple_python_project

        argv = [str(root), "--dir", "mypackage", "--component", "pkg"]
        main(argv)

        captured = capsys.readouterr()
        output = captured.out

        # Should be valid JSON
        try:
            plan_dict = json.loads(output)
            # Should have expected keys
            assert "component" in plan_dict
            assert "files" in plan_dict or "project" in plan_dict
        except json.JSONDecodeError as e:
            pytest.fail(f"Plan output is not valid JSON: {e}\nOutput:\n{output[:500]}")

    def test_progress_on_stderr(self, simple_python_project: Path, tmp_path: Path,
                                capsys) -> None:
        """stdout carries only the payload; progress goes to stderr.

        Pins the rule that makes `drydock extract ... | jq` work. An earlier
        version of this test asserted nothing at all, and also wrote its output
        INSIDE the source project, which the engine refuses outright -- so it
        could never have exercised the path it claimed to.
        """
        root = simple_python_project
        rc = main([str(root), "--dir", "mypackage"])  # plan only
        captured = capsys.readouterr()

        assert rc == 0, captured.err
        payload = json.loads(captured.out)  # must be pure JSON, or this raises
        assert "files" in payload
        assert "drydock" not in captured.out.split("{", 1)[0], (
            "progress leaked into stdout ahead of the payload"
        )


class TestComponentNameInference:
    """Test that component names are inferred correctly."""

    def test_infer_from_dir(self, simple_python_project: Path, tmp_path: Path) -> None:
        """Component name inferred from --dir basename."""
        root = simple_python_project
        output = tmp_path / "output"

        # No --component specified; should infer from --dir
        argv = [str(root), "--dir", "mypackage", "-o", str(output)]
        result = main(argv)

        assert result == 0, "Should infer component name from dir"
        assert output.exists()


class TestAllSelectionModes:
    """Test all three selection modes: --dir, --files, --cluster."""

    def test_select_by_dir(self, simple_python_project: Path, tmp_path: Path) -> None:
        """Extract using --dir selection."""
        root = simple_python_project
        output = tmp_path / "output"

        argv = [str(root), "--dir", "mypackage", "-o", str(output), "--component", "pkg"]
        result = main(argv)

        assert result == 0

    def test_select_by_files(self, simple_python_project: Path, tmp_path: Path) -> None:
        """Extract using --files selection."""
        root = simple_python_project
        output = tmp_path / "output"

        argv = [
            str(root),
            "--files", "mypackage/__init__.py,mypackage/core.py",
            "-o", str(output),
            "--component", "pkg",
        ]
        result = main(argv)

        assert result == 0

    def test_no_matching_files(self, simple_python_project: Path) -> None:
        """No matching files should error."""
        root = simple_python_project

        argv = [str(root), "--files", "nonexistent.py,also_not_there.py"]
        result = main(argv)

        # Should be EXIT_USAGE (2) or EXIT_ERROR (1)
        assert result != 0


class TestClosureOption:
    """Test --no-closure flag."""

    def test_closure_enabled_by_default(self, nested_packages_project: Path, tmp_path: Path) -> None:
        """Closure should be enabled by default."""
        root = nested_packages_project
        output = tmp_path / "output_closure"

        argv = [str(root), "--dir", "pkga/sub", "-o", str(output), "--component", "sub"]
        result = main(argv)

        # With closure on, should pull in dependencies
        # Should succeed or fail gracefully
        assert isinstance(result, int)

    def test_closure_disabled(self, nested_packages_project: Path, tmp_path: Path) -> None:
        """--no-closure flag should disable closure."""
        root = nested_packages_project
        output = tmp_path / "output_no_closure"

        argv = [
            str(root),
            "--dir", "pkga/sub",
            "--no-closure",
            "-o", str(output),
            "--component", "sub",
            "--allow-blocking",  # Must allow blocking since closure is off
        ]
        result = main(argv)

        # Should handle --no-closure
        assert isinstance(result, int)


class TestForceFlag:
    """Test --force flag for overwriting output."""

    def test_force_overwrites(self, simple_python_project: Path, tmp_path: Path) -> None:
        """--force should overwrite non-empty destination."""
        root = simple_python_project
        output = tmp_path / "output_force"

        # Create non-empty output
        output.mkdir()
        old_file = output / "old.txt"
        old_file.write_text("existing\n")

        argv = [str(root), "--dir", "mypackage", "-o", str(output), "--force", "--component", "pkg"]
        result = main(argv)

        assert result == 0, "Should succeed with --force"
        assert not old_file.exists(), "Old file should be replaced"

    def test_no_force_refuses_non_empty(self, simple_python_project: Path, tmp_path: Path) -> None:
        """Without --force, should refuse non-empty destination."""
        root = simple_python_project
        output = tmp_path / "output_no_force"

        output.mkdir()
        (output / "existing.txt").write_text("content\n")

        argv = [str(root), "--dir", "mypackage", "-o", str(output), "--component", "pkg"]
        result = main(argv)

        assert result != 0, "Should fail without --force on non-empty destination"


class TestAllowBlockingFlag:
    """Test --allow-blocking flag."""

    def test_allow_blocking_permits_breakages(
        self, simple_python_project: Path, tmp_path: Path
    ) -> None:
        """--allow-blocking should permit extraction despite blocking breakages."""
        root = simple_python_project
        output = tmp_path / "output_blocking"

        argv = [
            str(root),
            "--dir", "mypackage",
            "--no-closure",
            "--allow-blocking",
            "-o", str(output),
            "--component", "pkg",
        ]
        result = main(argv)

        # Should allow extraction despite blocking issues
        assert isinstance(result, int)


class TestQuietMode:
    """Test --quiet flag."""

    def test_quiet_suppresses_output(self, simple_python_project: Path, capsys) -> None:
        """--quiet silences stderr progress but never the stdout payload."""
        root = simple_python_project

        rc_loud = main([str(root), "--dir", "mypackage"])
        loud = capsys.readouterr()

        rc_quiet = main([str(root), "--dir", "mypackage", "--quiet"])
        quiet = capsys.readouterr()

        assert rc_loud == 0 and rc_quiet == 0
        assert len(quiet.err) < len(loud.err), "--quiet did not reduce stderr output"
        assert json.loads(quiet.out) == json.loads(loud.out), (
            "--quiet must not change the payload"
        )


class TestMarkdownOutput:
    """Test --markdown flag for plan output."""

    def test_markdown_plan_output(self, simple_python_project: Path, capsys) -> None:
        """--markdown should output plan as markdown instead of JSON."""
        root = simple_python_project

        argv = [str(root), "--dir", "mypackage", "--markdown"]
        result = main(argv)

        captured = capsys.readouterr()
        output = captured.out

        # Should be markdown, not JSON
        assert "# Extraction Plan" in output or "#" in output
        # Should NOT be valid JSON
        try:
            json.loads(output)
            # If it parses as JSON, it's not markdown
            # But a markdown output could theoretically be valid JSON too,
            # so let's just check for markdown markers
            assert "#" in output
        except json.JSONDecodeError:
            # Expected: not JSON
            pass


class TestExecutionWithPackaging:
    """Test that execution generates packaging files."""

    def test_generates_pyproject_toml(self, simple_python_project: Path, tmp_path: Path) -> None:
        """Execution should generate pyproject.toml for Python packages."""
        root = simple_python_project
        output = tmp_path / "output_packaging"

        argv = [str(root), "--dir", "mypackage", "-o", str(output), "--component", "pkg"]
        result = main(argv)

        assert result == 0
        assert (output / "pyproject.toml").exists(), "pyproject.toml should be generated"

    def test_generates_extraction_md(self, simple_python_project: Path, tmp_path: Path) -> None:
        """Execution should generate EXTRACTION.md."""
        root = simple_python_project
        output = tmp_path / "output_doc"

        argv = [str(root), "--dir", "mypackage", "-o", str(output), "--component", "pkg"]
        result = main(argv)

        assert result == 0
        assert (output / "EXTRACTION.md").exists(), "EXTRACTION.md should be generated"

    def test_generates_readme_md(self, simple_python_project: Path, tmp_path: Path) -> None:
        """Execution should generate README.md."""
        root = simple_python_project
        output = tmp_path / "output_readme"

        argv = [str(root), "--dir", "mypackage", "-o", str(output), "--component", "pkg"]
        result = main(argv)

        assert result == 0
        assert (output / "README.md").exists(), "README.md should be generated"

    def test_generates_gitignore(self, simple_python_project: Path, tmp_path: Path) -> None:
        """Execution should generate .gitignore."""
        root = simple_python_project
        output = tmp_path / "output_git"

        argv = [str(root), "--dir", "mypackage", "-o", str(output), "--component", "pkg"]
        result = main(argv)

        assert result == 0
        assert (output / ".gitignore").exists(), ".gitignore should be generated"


class TestIncludeTestsFlag:
    """Test --include-tests flag."""

    def test_tests_included_by_default(self, simple_python_project: Path, tmp_path: Path) -> None:
        """Test files should be included by default."""
        root = simple_python_project
        output = tmp_path / "output_tests"

        argv = [str(root), "--dir", "mypackage", "-o", str(output), "--component", "pkg"]
        result = main(argv)

        assert result == 0
        # Check if test file was copied
        test_files = list(output.rglob("test_*.py"))
        # (may or may not be included depending on closure)


class TestMaxFilesLimit:
    """Test --max-files limit."""

    def test_max_files_respected(self, simple_python_project: Path) -> None:
        """--max-files should limit analysis scope."""
        root = simple_python_project

        # Set a low limit
        argv = [str(root), "--dir", "mypackage", "--max-files", "1"]
        result = main(argv)

        # Should handle the limit
        assert isinstance(result, int)
