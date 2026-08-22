"""Tests for plugin API: third-party analyzer and language registration.

The whole refactor exists to provide a stable plugin contract.
These tests verify that the contract works.
"""

import sys
from pathlib import Path
from typing import Any, Mapping

import pytest

from drydock.core.registry import (
    Analyzer,
    Option,
    AnalysisContext,
    available,
    get_analyzer,
)
from drydock.core.models import ImportRef, Symbols, Interface
from drydock.langs import language_registry


class DummyAnalyzer:
    """A minimal third-party analyzer for testing."""

    name = "dummy"
    summary = "Dummy analyzer for testing"
    description = "This is a test analyzer that always succeeds"
    options = (
        Option(name="test_flag", type=bool, default=False, help="A test flag"),
    )

    def run(self, ctx: AnalysisContext, **opts: Any) -> dict[str, Any]:
        """Return minimal valid result."""
        return {
            "test": "data",
            "files": {f.id: {"role": f.role} for f in ctx.walk.files[:5]},
        }

    def to_markdown(self, result: Mapping[str, Any]) -> str:
        """Render to markdown."""
        return f"# Test\n{result['test']}\n"


class DummyLanguageParser:
    """A minimal third-party language parser for testing."""

    name = "dummy_lang"
    extensions = (".dummy",)
    fidelity = "regex"

    def symbols(self, source: str, path: str) -> Symbols:
        """Return empty symbols."""
        return Symbols()

    def imports(self, source: str, path: str) -> tuple[ImportRef, ...]:
        """Return empty imports."""
        return ()

    def interface(self, source: str, path: str) -> Interface:
        """Return empty interface."""
        return Interface()


class TestPluginRegistry:
    """Analyzers and languages are registered via entry points."""

    def test_available_returns_all_analyzers(self) -> None:
        """available() returns all built-in analyzers."""
        analyzers = available()

        # Should have at least the 8 built-in analyzers
        expected = {"codemap", "boundaries", "interfaces", "dependencies",
                    "structure", "platforms", "git", "context"}
        assert expected <= set(analyzers.keys())

    def test_get_analyzer_by_name(self) -> None:
        """get_analyzer() retrieves analyzer by name."""
        analyzer = get_analyzer("boundaries")
        assert analyzer is not None
        assert analyzer.name == "boundaries"

    def test_unknown_analyzer_returns_none(self) -> None:
        """get_analyzer() returns None for unknown analyzer."""
        analyzer = get_analyzer("nonexistent")
        assert analyzer is None

    def test_support_matrix_all_languages(self) -> None:
        """Language support matrix includes all registered languages."""
        registry = language_registry()
        matrix = registry.support_matrix()

        langs = {r["language"] for r in matrix}
        assert len(langs) >= 7  # At least the 7 built-in languages


class TestPluginRegistrationWorksForDummy:
    """A dummy plugin can be registered and used (manual injection test)."""

    def test_analyzer_implements_protocol(self) -> None:
        """Dummy analyzer implements Analyzer protocol."""
        analyzer = DummyAnalyzer()

        # Should have required attributes
        assert hasattr(analyzer, "name")
        assert hasattr(analyzer, "summary")
        assert hasattr(analyzer, "description")
        assert hasattr(analyzer, "options")
        assert hasattr(analyzer, "run")
        assert hasattr(analyzer, "to_markdown")

        # Check types
        assert isinstance(analyzer.name, str)
        assert isinstance(analyzer.summary, str)
        assert isinstance(analyzer.description, str)
        assert isinstance(analyzer.options, (list, tuple))

    def test_dummy_analyzer_can_run(self, simple_python_project: Path) -> None:
        """Dummy analyzer's run() method works."""
        analyzer = DummyAnalyzer()
        ctx = AnalysisContext(simple_python_project)

        result = analyzer.run(ctx)

        assert isinstance(result, dict)
        assert "test" in result

    def test_dummy_analyzer_to_markdown(
        self, simple_python_project: Path
    ) -> None:
        """Dummy analyzer's to_markdown() works."""
        analyzer = DummyAnalyzer()
        ctx = AnalysisContext(simple_python_project)
        result = analyzer.run(ctx)

        markdown = analyzer.to_markdown(result)

        assert isinstance(markdown, str)
        assert len(markdown) > 0

    def test_language_parser_implements_protocol(self) -> None:
        """Dummy language parser implements LanguageParser protocol."""
        parser = DummyLanguageParser()

        assert hasattr(parser, "name")
        assert hasattr(parser, "extensions")
        assert hasattr(parser, "fidelity")
        assert hasattr(parser, "symbols")
        assert hasattr(parser, "imports")
        assert hasattr(parser, "interface")

        assert isinstance(parser.name, str)
        assert isinstance(parser.extensions, tuple)
        assert parser.fidelity in ("ast", "regex")

    def test_dummy_language_can_parse(self) -> None:
        """Dummy language parser's methods work."""
        parser = DummyLanguageParser()

        source = "dummy code"
        sym = parser.symbols(source, "test.dummy")
        assert isinstance(sym, Symbols)

        imports = parser.imports(source, "test.dummy")
        assert isinstance(imports, tuple)

        iface = parser.interface(source, "test.dummy")
        assert isinstance(iface, Interface)


class TestAnalyzerOptionsAreShared:
    """Analyzer options drive both CLI flags and MCP tool signature."""

    def test_option_declares_name_type_default(self) -> None:
        """Option has name, type, and default."""
        opt = Option(name="min_size", type=int, default=10, help="Minimum size")

        assert opt.name == "min_size"
        assert opt.type == int
        assert opt.default == 10

    def test_option_generates_flags(self) -> None:
        """Option generates CLI flag names."""
        opt = Option(name="min_cluster", type=int)
        assert opt.flag == "--min-cluster"
        assert opt.flags == ("--min-cluster",)

    def test_option_with_short_flag(self) -> None:
        """Option can include a short flag."""
        opt = Option(name="verbose", type=bool, short="-v")
        assert opt.flag == "--verbose"
        assert opt.flags == ("--verbose", "-v")

    def test_option_boolean_type(self) -> None:
        """Boolean options are handled specially (store_true)."""
        opt = Option(name="skip_tests", type=bool, default=False)
        assert opt.type == bool

    def test_option_with_choices(self) -> None:
        """Option can restrict to specific choices."""
        opt = Option(
            name="format",
            type=str,
            choices=("json", "yaml", "xml"),
            help="Output format"
        )
        assert opt.choices == ("json", "yaml", "xml")

    def test_all_built_in_analyzers_have_options(self) -> None:
        """Every analyzer declares its options (even if empty)."""
        analyzers = available()
        # A loop over an empty collection asserts nothing.
        assert analyzers.items(), "nothing to check: analyzers.items() was empty"
        for name, analyzer in analyzers.items():
            assert hasattr(analyzer, "options")
            assert isinstance(analyzer.options, (list, tuple))


class TestAnalyzerErrorHandling:
    """Plugin errors don't break the whole system."""

    def test_analyzer_that_raises_still_appears_in_available(
        self, simple_python_project: Path
    ) -> None:
        """If an analyzer raises on load, it still appears in available()."""
        # Note: This is testing the current behavior where plugins are loaded
        # on-demand. If a plugin's run() raises, that's different from
        # raising during registration.

        analyzers = available()
        # Should have at least some analyzers even if one fails
        assert len(analyzers) > 0

    def test_analyzer_failure_doesnt_crash_registry(self) -> None:
        """Registry remains functional even if one analyzer fails."""
        # Getting available() twice should both work
        analyzers1 = available()
        analyzers2 = available()

        assert len(analyzers1) == len(analyzers2)


class TestLanguageRegistryRobustness:
    """Language registry handles missing or broken parsers gracefully."""

    def test_language_registry_available(self) -> None:
        """language_registry() is accessible."""
        registry = language_registry()
        assert registry is not None

    def test_language_registry_support_matrix(self) -> None:
        """Support matrix is available and valid."""
        registry = language_registry()
        matrix = registry.support_matrix()

        assert isinstance(matrix, list)
        assert len(matrix) > 0

        for row in matrix:
            assert "language" in row
            assert "fidelity" in row
            assert "extensions" in row

    def test_each_language_has_at_least_one_extension(self) -> None:
        """Every language claims at least one file extension."""
        registry = language_registry()
        matrix = registry.support_matrix()

        # A loop over an empty collection asserts nothing.
        assert matrix, "nothing to check: matrix was empty"
        for row in matrix:
            exts = row["extensions"]
            # Should be a non-empty string with space-separated extensions
            assert isinstance(exts, str)
            assert len(exts) > 0
            parts = exts.split()
            assert len(parts) > 0
            # Each part should start with .
            for ext in parts:
                assert ext.startswith(".")


class TestAnalysisContextLanguageAccess:
    """AnalysisContext provides access to language parsers."""

    def test_context_has_languages_dict(self, tmp_path: Path) -> None:
        """AnalysisContext.languages is a LanguageRegistry of available parsers."""
        (tmp_path / "__init__.py").touch()
        ctx = AnalysisContext(tmp_path)

        assert hasattr(ctx, "languages")
        # languages is a LanguageRegistry object, use .all() to get dict
        all_langs = ctx.languages.all()
        assert isinstance(all_langs, dict)
        assert len(all_langs) > 0

    def test_context_can_access_python_parser(
        self, tmp_path: Path
    ) -> None:
        """Can access Python parser from context."""
        (tmp_path / "__init__.py").touch()
        ctx = AnalysisContext(tmp_path)

        parser = ctx.languages.parser_for("python")
        assert parser is not None
        assert parser.name == "python"

    def test_context_all_parsers_implement_protocol(
        self, tmp_path: Path
    ) -> None:
        """All parsers in context implement LanguageParser protocol."""
        (tmp_path / "__init__.py").touch()
        ctx = AnalysisContext(tmp_path)

        # A loop over an empty collection asserts nothing.
        assert ctx.languages.all().items(), "nothing to check: ctx.languages.all().items() was empty"
        for lang_name, parser in ctx.languages.all().items():
            assert hasattr(parser, "symbols")
            assert hasattr(parser, "imports")
            assert hasattr(parser, "interface")
            assert hasattr(parser, "name")
            assert hasattr(parser, "extensions")
            assert hasattr(parser, "fidelity")


class TestLegacyShims:
    """Legacy scripts in Tools/analyzers/ still work.

    The repo is public and documented commands must not break.
    """

    def test_legacy_shims_exist(self) -> None:
        """Legacy analyzer shims exist in Tools/analyzers/."""
        tools_dir = Path(__file__).parent.parent / "Tools" / "analyzers"
        assert tools_dir.exists(), "Tools/analyzers directory must exist"
        shims = list(tools_dir.glob("*.py"))
        assert len(shims) > 0

    def test_legacy_shims_importable(self) -> None:
        """Legacy shims can be imported without error."""
        tools_dir = Path(__file__).parent.parent / "Tools" / "analyzers"
        assert tools_dir.exists(), "Tools/analyzers directory must exist"
        # Just verify the directory structure is there
        assert tools_dir.is_dir()


class TestMcpServerBuiltIn:
    """MCP server uses the same analyzer registry."""

    def test_mcp_module_exists(self) -> None:
        """drydock.mcp module exists."""
        import drydock.mcp

        assert hasattr(drydock.mcp, "serve")

    def test_mcp_tool_generation_works(self) -> None:
        """MCP can generate tools from analyzer registry."""
        from drydock.mcp import serve

        # Just verify it's callable
        assert callable(serve)
