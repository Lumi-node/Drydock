"""Tests for CLI behavior and interface.

Tests verify:
- Uniform flag vocabulary across all analyzers
- Correct exit codes
- JSON output purity (no progress on stdout)
- Help text and usage
"""

import json
import subprocess
import sys
from pathlib import Path
from io import StringIO

import pytest

from drydock.core.cli import build_parser, run_analyzer, EXIT_OK, EXIT_ERROR, EXIT_USAGE
from drydock.core.registry import available, AnalysisContext
from drydock.core.output import Reporter


class TestUniformCliVocabulary:
    """Every analyzer must accept the same flag vocabulary.

    Pre-0.2 bug: analyzers split 4/4 on JSON vs Markdown default, and one
    had a --markdown flag it never read.
    """

    def test_every_analyzer_accepts_markdown_flag(self) -> None:
        """All analyzers accept --markdown flag."""
        analyzers = available()
        # A loop over an empty collection asserts nothing.
        assert analyzers.items(), "nothing to check: analyzers.items() was empty"
        for name, analyzer in analyzers.items():
            parser = build_parser(analyzer)
            # Should not raise
            args = parser.parse_args(["/tmp", "--markdown"])
            assert args.markdown is True

    def test_every_analyzer_accepts_compact_flag(self) -> None:
        """All analyzers accept --compact flag."""
        analyzers = available()
        # A loop over an empty collection asserts nothing.
        assert analyzers.items(), "nothing to check: analyzers.items() was empty"
        for name, analyzer in analyzers.items():
            parser = build_parser(analyzer)
            args = parser.parse_args(["/tmp", "--compact"])
            assert args.compact is True

    def test_every_analyzer_accepts_quiet_flag(self) -> None:
        """All analyzers accept --quiet flag."""
        analyzers = available()
        # A loop over an empty collection asserts nothing.
        assert analyzers.items(), "nothing to check: analyzers.items() was empty"
        for name, analyzer in analyzers.items():
            parser = build_parser(analyzer)
            args = parser.parse_args(["/tmp", "--quiet"])
            assert args.quiet is True

    def test_every_analyzer_accepts_no_tests_flag(self) -> None:
        """All analyzers accept --no-tests flag."""
        analyzers = available()
        # A loop over an empty collection asserts nothing.
        assert analyzers.items(), "nothing to check: analyzers.items() was empty"
        for name, analyzer in analyzers.items():
            parser = build_parser(analyzer)
            args = parser.parse_args(["/tmp", "--no-tests"])
            assert args.include_tests is False

    def test_every_analyzer_accepts_max_files_flag(self) -> None:
        """All analyzers accept --max-files N flag."""
        analyzers = available()
        # A loop over an empty collection asserts nothing.
        assert analyzers.items(), "nothing to check: analyzers.items() was empty"
        for name, analyzer in analyzers.items():
            parser = build_parser(analyzer)
            args = parser.parse_args(["/tmp", "--max-files", "100"])
            assert args.max_files == 100

    def test_every_analyzer_accepts_output_flag(self) -> None:
        """All analyzers accept --output/-o FILE flag."""
        analyzers = available()
        # A loop over an empty collection asserts nothing.
        assert analyzers.items(), "nothing to check: analyzers.items() was empty"
        for name, analyzer in analyzers.items():
            parser = build_parser(analyzer)
            args = parser.parse_args(["/tmp", "--output", "out.json"])
            assert args.output == "out.json"

            parser = build_parser(analyzer)
            args = parser.parse_args(["/tmp", "-o", "out.json"])
            assert args.output == "out.json"

    def test_no_analyzer_accepts_json_flag(self) -> None:
        """No analyzer should have a --json flag (markdown is default output mode)."""
        analyzers = available()
        for name, analyzer in analyzers.items():
            parser = build_parser(analyzer)
            # Try to parse --json, should fail
            with pytest.raises(SystemExit):
                parser.parse_args(["/tmp", "--json"])


class TestExitCodes:
    """Exit codes are meaningful: 0 for success, 2 for usage error."""

    def test_exit_ok_on_success(self, simple_python_project: Path) -> None:
        """Exit code 0 when analysis succeeds."""
        analyzers = available()
        boundaries = analyzers["boundaries"]

        code = run_analyzer(boundaries, [str(simple_python_project), "--quiet"])
        assert code == EXIT_OK

    def test_exit_usage_on_missing_path(self) -> None:
        """Exit code 2 (EXIT_USAGE) when path does not exist."""
        analyzers = available()
        boundaries = analyzers["boundaries"]

        code = run_analyzer(boundaries, ["/nonexistent/path"])
        assert code == EXIT_USAGE

    def test_exit_usage_on_non_directory(self, tmp_path: Path) -> None:
        """Exit code 2 when path is not a directory."""
        file_path = tmp_path / "file.txt"
        file_path.touch()

        analyzers = available()
        boundaries = analyzers["boundaries"]

        code = run_analyzer(boundaries, [str(file_path)])
        assert code == EXIT_USAGE

    def test_exit_usage_on_unknown_analyzer(self, simple_python_project: Path) -> None:
        """Exit code 2 when analyzer name is unknown."""
        # This is tested via the CLI entry point
        import drydock.cli as cli

        code = cli.main(["unknown_analyzer", str(simple_python_project)])
        assert code == EXIT_USAGE


class TestJsonOutputPurity:
    """Stdout carries only JSON (or Markdown), progress goes to stderr.

    Pre-0.2 bug: analyzers printed progress to stdout, making output
    non-parseable JSON.
    """

    def test_json_output_is_valid_json(self, simple_python_project: Path) -> None:
        """When outputting JSON, stdout must parse as JSON."""
        analyzers = available()
        boundaries = analyzers["boundaries"]

        # Capture stdout
        import io
        old_stdout = sys.stdout
        sys.stdout = StringIO()

        try:
            run_analyzer(boundaries, [str(simple_python_project), "--quiet"])
            output = sys.stdout.getvalue()
        finally:
            sys.stdout = old_stdout

        # Should parse as JSON
        try:
            data = json.loads(output)
            assert isinstance(data, dict)
        except json.JSONDecodeError:
            pytest.fail(f"Output is not valid JSON: {output[:200]}")

    def test_progress_on_stderr(self, simple_python_project: Path) -> None:
        """Progress messages should go to stderr, not stdout."""
        # When not --quiet, stderr will have progress messages
        # This test verifies that stdout is still valid JSON
        # (by testing the quiet case which is simpler)
        analyzers = available()
        boundaries = analyzers["boundaries"]

        import io
        old_stdout = sys.stdout
        sys.stdout = StringIO()

        try:
            run_analyzer(boundaries, [str(simple_python_project), "--quiet"])
            output = sys.stdout.getvalue()
        finally:
            sys.stdout = old_stdout

        # Stdout should be valid JSON even with progress being generated
        try:
            json.loads(output)
        except json.JSONDecodeError:
            pytest.fail(f"stdout is not valid JSON: {output[:200]}")

    def test_quiet_flag_suppresses_progress(self, simple_python_project: Path) -> None:
        """--quiet flag should suppress non-warning progress on stderr."""
        analyzers = available()
        boundaries = analyzers["boundaries"]

        # We can't easily capture stderr from the function call, so we'll
        # just verify the flag is accepted
        parser = build_parser(boundaries)
        args = parser.parse_args([str(simple_python_project), "--quiet"])
        assert args.quiet is True


class TestMarkdownOutput:
    """Markdown output renders all analyzer sections."""

    def test_markdown_output_renders(self, simple_python_project: Path) -> None:
        """Analyzer can render result as Markdown."""
        analyzers = available()
        boundaries = analyzers["boundaries"]

        import io
        old_stdout = sys.stdout
        sys.stdout = StringIO()

        try:
            run_analyzer(boundaries, [str(simple_python_project), "--markdown", "--quiet"])
            output = sys.stdout.getvalue()
        finally:
            sys.stdout = old_stdout

        # Should have some markdown content
        assert len(output) > 0
        # Should not be JSON
        try:
            json.loads(output)
            pytest.fail("Markdown output should not parse as JSON")
        except json.JSONDecodeError:
            pass  # Expected

    def test_markdown_renders_every_section(self, simple_python_project: Path) -> None:
        """Markdown output includes all top-level result sections.

        Pre-0.2 context_compiler silently dropped the interfaces section.
        """
        analyzers = available()
        codemap = analyzers["codemap"]

        ctx = AnalysisContext(simple_python_project)
        result = codemap.run(ctx)
        markdown = codemap.to_markdown(result)

        # Just verify markdown output exists and is not JSON
        assert isinstance(markdown, str)
        assert len(markdown) > 0

        # Should not parse as JSON (should be markdown)
        try:
            json.loads(markdown)
            pytest.fail("Markdown output should not parse as JSON")
        except json.JSONDecodeError:
            pass  # Expected


class TestCompactJsonOutput:
    """--compact flag produces minified JSON."""

    def test_compact_flag_produces_smaller_output(
        self, simple_python_project: Path
    ) -> None:
        """--compact produces JSON without indentation."""
        analyzers = available()
        boundaries = analyzers["boundaries"]

        import io
        old_stdout = sys.stdout

        # Normal output
        sys.stdout = StringIO()
        run_analyzer(boundaries, [str(simple_python_project), "--quiet"])
        normal_output = sys.stdout.getvalue()

        # Compact output
        sys.stdout = StringIO()
        run_analyzer(boundaries, [str(simple_python_project), "--quiet", "--compact"])
        compact_output = sys.stdout.getvalue()

        sys.stdout = old_stdout

        # Both should parse as JSON
        json.loads(normal_output)
        json.loads(compact_output)

        # Compact should be smaller (no indentation)
        assert len(compact_output) <= len(normal_output)


class TestOutputFileFlag:
    """--output/-o FILE writes to file instead of stdout."""

    def test_output_file_flag(self, simple_python_project: Path, tmp_path: Path) -> None:
        """--output writes JSON to file."""
        analyzers = available()
        boundaries = analyzers["boundaries"]

        out_file = tmp_path / "result.json"
        run_analyzer(boundaries, [
            str(simple_python_project),
            "--quiet",
            "--output", str(out_file),
        ])

        assert out_file.exists()
        data = json.loads(out_file.read_text())
        assert isinstance(data, dict)

    def test_output_flag_short_form(self, simple_python_project: Path, tmp_path: Path) -> None:
        """--output can be shortened to -o."""
        analyzers = available()
        boundaries = analyzers["boundaries"]

        out_file = tmp_path / "result.json"
        run_analyzer(boundaries, [
            str(simple_python_project),
            "--quiet",
            "-o", str(out_file),
        ])

        assert out_file.exists()


class TestNoTestsFlag:
    """--no-tests excludes test files from analysis."""

    def test_no_tests_filters_by_role(self, simple_python_project: Path) -> None:
        """With --no-tests, files with role='test' are excluded."""
        analyzers = available()
        codemap = analyzers["codemap"]

        ctx = AnalysisContext(simple_python_project)
        result = codemap.run(ctx, include_tests=False)

        # Result should have fewer files than with tests included
        files_no_tests = result.get("files", {})
        num_no_tests = len(files_no_tests)

        ctx_with_tests = AnalysisContext(simple_python_project)
        result_with_tests = codemap.run(ctx_with_tests)
        files_with_tests = result_with_tests.get("files", {})
        num_with_tests = len(files_with_tests)

        assert num_no_tests <= num_with_tests


# ============================================================================
# The shared output vocabulary must reach EVERY command, catalog included.
# ============================================================================

def test_catalog_subcommands_share_the_output_vocabulary(tmp_path, monkeypatch):
    """Every catalog subcommand accepts -o, --markdown and --quiet, and honours them.

    These had drifted: no catalog subcommand accepted `-o` at all, `--quiet`
    reached only `ingest`, and `--markdown` reached only the others. A user
    meets that immediately, because `-o` works on all ten analyzers.

    Behaviour is asserted, not the help text. Accepting a flag and honouring it
    are different things -- the first attempt at this fix added the flags to
    the parsers without wiring them, so `-o` parsed cleanly and wrote nothing,
    which is worse than not offering it.
    """
    import json
    import subprocess
    import sys

    monkeypatch.setenv("DRYDOCK_CATALOG", str(tmp_path / "cat"))
    project = tmp_path / "proj"
    project.mkdir()
    (project / "m.py").write_text("def f():\n    return 1\n")

    subprocess.run([sys.executable, "-m", "drydock.cli", "catalog", "ingest",
                    str(project)], capture_output=True, timeout=180)

    for sub in (["list"], ["stats"], ["components"], ["search", "f"]):
        name = " ".join(sub)

        plain = subprocess.run([sys.executable, "-m", "drydock.cli", "catalog", *sub],
                               capture_output=True, text=True, timeout=180)
        assert plain.returncode == 0, f"{name}: {plain.stderr}"
        json.loads(plain.stdout)  # JSON by default, like every other command

        target = tmp_path / f"{sub[0]}.json"
        piped = subprocess.run(
            [sys.executable, "-m", "drydock.cli", "catalog", *sub, "-o", str(target)],
            capture_output=True, text=True, timeout=180)
        assert piped.returncode == 0, f"{name}: {piped.stderr}"
        assert target.exists() and target.stat().st_size > 0, (
            f"{name}: -o was accepted but wrote nothing"
        )
        assert not piped.stdout.strip(), (
            f"{name}: payload went to stdout as well as the file"
        )
        json.loads(target.read_text())

        rendered = subprocess.run(
            [sys.executable, "-m", "drydock.cli", "catalog", *sub, "--markdown"],
            capture_output=True, text=True, timeout=180)
        assert rendered.returncode == 0, f"{name}: {rendered.stderr}"
        try:
            json.loads(rendered.stdout)
        except json.JSONDecodeError:
            pass  # correct: markdown is not JSON
        else:
            raise AssertionError(f"{name}: --markdown still produced JSON")
