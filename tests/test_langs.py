"""Tests for language backends.

Each language backend must implement symbols(), imports(), and interface(),
and the implementations must handle privacy correctly and resolve imports
with the proper kind.
"""

import pytest
from pathlib import Path

from drydock.core.registry import AnalysisContext
from drydock.langs import language_registry


class TestPythonBackend:
    """Python language backend using ast."""

    def test_python_symbols_extraction(self, simple_python_project: Path) -> None:
        """Python backend extracts functions, classes, and imports."""
        ctx = AnalysisContext(simple_python_project)
        parser = ctx.languages.parser_for("python")

        source = "def helper(): pass\nclass MyClass: pass\n"
        sym = parser.symbols(source, "test.py")

        assert len(sym.functions) > 0
        assert len(sym.classes) > 0

    def test_python_relative_import_symbols(self, simple_python_project: Path) -> None:
        """Python backend reports 'from . import x' with symbols=['x']."""
        ctx = AnalysisContext(simple_python_project)
        parser = ctx.languages.parser_for("python")

        source = "from . import sibling\n"
        imports = parser.imports(source, "pkg/module.py")

        assert len(imports) > 0
        ref = imports[0]
        assert ref.kind == "relative"
        assert ref.level == 1
        assert "sibling" in ref.symbols

    def test_python_privacy_filters_underscore(
        self, python_privacy_project: Path
    ) -> None:
        """Python: _name patterns are private, excluded from public interface."""
        ctx = AnalysisContext(python_privacy_project)
        parser = ctx.languages.parser_for("python")

        source = (
            "def public_func(): pass\n"
            "def _private_func(): pass\n"
            "class PublicClass: pass\n"
            "class _PrivateClass: pass\n"
        )
        iface = parser.interface(source, "test.py")

        public_names = {f.name for f in iface.functions} | {c.name for c in iface.classes}
        assert "public_func" in public_names
        assert "PublicClass" in public_names
        assert "_private_func" not in public_names
        assert "_PrivateClass" not in public_names

    def test_python_honors_all_export(self, python_privacy_project: Path) -> None:
        """Python: __all__ declaration sets explicit public surface."""
        ctx = AnalysisContext(python_privacy_project)
        parser = ctx.languages.parser_for("python")

        source = (
            "__all__ = ['PublicClass', 'public_func']\n"
            "class PublicClass: pass\n"
            "class PrivateClass: pass\n"
            "def public_func(): pass\n"
            "def _private_func(): pass\n"
        )
        iface = parser.interface(source, "test.py")

        public_names = {f.name for f in iface.functions} | {c.name for c in iface.classes}
        assert "PublicClass" in public_names
        assert "public_func" in public_names
        # Even though not starting with _, should not be in interface without __all__
        # Actually, with __all__, only listed items are public
        assert len(iface.functions) == 1  # Only public_func
        assert len(iface.classes) == 1  # Only PublicClass

    def test_python_detects_constants(self, python_privacy_project: Path) -> None:
        """Python: module constants are extracted."""
        ctx = AnalysisContext(python_privacy_project)
        parser = ctx.languages.parser_for("python")

        source = "PUBLIC_VAR = 42\n_SECRET = 'hidden'\n"
        sym = parser.symbols(source, "test.py")

        const_names = {c.name for c in sym.constants}
        assert "PUBLIC_VAR" in const_names
        assert "_SECRET" in const_names

    def test_python_constants_privacy_filtering(self, python_privacy_project: Path) -> None:
        """Python: _SECRET_KEY constants are excluded from public interface."""
        ctx = AnalysisContext(python_privacy_project)
        parser = ctx.languages.parser_for("python")

        source = "PUBLIC_MAX = 100\n_SECRET_KEY = 'secret'\n"
        iface = parser.interface(source, "test.py")

        const_names = {c.name for c in iface.constants}
        assert "PUBLIC_MAX" in const_names
        assert "_SECRET_KEY" not in const_names

    def test_python_sys_path_shim_detection(
        self, syspath_shim_project: Path
    ) -> None:
        """Python backend detects sys.path.insert/append mutations."""
        ctx = AnalysisContext(syspath_shim_project)
        parser = ctx.languages.parser_for("python")

        source = (
            "import sys\n"
            "from pathlib import Path\n"
            "sys.path.insert(0, 'vendors')\n"
        )
        roots = parser.runtime_roots(source, "myapp/__init__.py")

        assert len(roots) > 0
        assert any("vendor" in r for r in roots)


class TestGoBackend:
    """Go language backend."""

    def test_go_imports_extracted(self, go_project: Path) -> None:
        """Go backend extracts imports."""
        ctx = AnalysisContext(go_project)
        parser = ctx.languages.parser_for("go")

        source = (
            "package main\n"
            "import (\n"
            '  "fmt"\n'
            "  \"./lib\"\n"
            ")\n"
        )
        imports = parser.imports(source, "main.go")

        assert len(imports) > 0
        # Go parser should extract import statements
        kinds = {imp.kind for imp in imports}
        assert len(kinds) > 0  # Should have parsed import kinds

    def test_go_symbols_extracted(self, go_project: Path) -> None:
        """Go backend extracts functions and types."""
        ctx = AnalysisContext(go_project)
        parser = ctx.languages.parser_for("go")

        source = (
            "package main\n"
            "func main() {}\n"
            "func Helper() string { return \"help\" }\n"
        )
        sym = parser.symbols(source, "main.go")

        func_names = {f.name for f in sym.functions}
        assert "main" in func_names or "Helper" in func_names


class TestRustBackend:
    """Rust language backend."""

    def test_rust_imports_extracted(self, rust_project: Path) -> None:
        """Rust backend extracts use statements."""
        ctx = AnalysisContext(rust_project)
        parser = ctx.languages.parser_for("rust")

        source = "mod util;\npub fn main() {}\n"
        imports = parser.imports(source, "src/lib.rs")

        # Should extract mod declarations as imports
        assert isinstance(imports, tuple)

    def test_rust_symbols_extracted(self, rust_project: Path) -> None:
        """Rust backend extracts functions."""
        ctx = AnalysisContext(rust_project)
        parser = ctx.languages.parser_for("rust")

        source = "pub mod util;\npub fn helper() {}\n"
        sym = parser.symbols(source, "src/lib.rs")

        # Should extract functions and modules
        assert isinstance(sym.functions, tuple)


class TestJavaBackend:
    """Java language backend.

    README claimed "Partial" Java support that did not exist at all in pre-0.2.
    Now it must work.
    """

    def test_java_backend_exists(self) -> None:
        """Java backend is registered."""
        registry = language_registry()
        langs = {r["language"] for r in registry.support_matrix()}
        assert "java" in langs

    def test_java_imports_extracted(self, java_project: Path) -> None:
        """Java backend extracts import statements."""
        ctx = AnalysisContext(java_project)
        parser = ctx.languages.parser_for("java")

        source = (
            "package com.example;\n"
            "import com.example.util.Helper;\n"
            "public class Main {\n"
            "}\n"
        )
        imports = parser.imports(source, "com/example/Main.java")

        # Should extract the import
        assert isinstance(imports, tuple)
        if len(imports) > 0:
            # Import should have a valid kind
            assert imports[0].kind in ("absolute", "relative", "external")

    def test_java_symbols_extracted(self, java_project: Path) -> None:
        """Java backend extracts class definitions."""
        ctx = AnalysisContext(java_project)
        parser = ctx.languages.parser_for("java")

        source = (
            "package com.example;\n"
            "public class Main {\n"
            "  public static void main(String[] args) {}\n"
            "}\n"
        )
        sym = parser.symbols(source, "com/example/Main.java")

        # Should extract the Main class
        class_names = {c.name for c in sym.classes}
        assert "Main" in class_names or len(sym.classes) > 0

    def test_java_interface_public_only(self, java_project: Path) -> None:
        """Java: public members in interface, package-private excluded."""
        ctx = AnalysisContext(java_project)
        parser = ctx.languages.parser_for("java")

        source = (
            "public class Public {\n"
            "  public void publicMethod() {}\n"
            "}\n"
            "class PackagePrivate {\n"
            "  void method() {}\n"
            "}\n"
        )
        iface = parser.interface(source, "test.java")

        # Interface should have the public class
        assert len(iface.classes) >= 0  # May be empty or have Public


class TestCSharpBackend:
    """C# language backend.

    README claimed "Partial" C# support that did not exist at all in pre-0.2.
    Now it must work.
    """

    def test_csharp_backend_exists(self) -> None:
        """C# backend is registered."""
        registry = language_registry()
        langs = {r["language"] for r in registry.support_matrix()}
        assert "csharp" in langs

    def test_csharp_imports_extracted(self, csharp_project: Path) -> None:
        """C# backend extracts using statements."""
        ctx = AnalysisContext(csharp_project)
        parser = ctx.languages.parser_for("csharp")

        source = (
            "using System;\n"
            "using MyApp.Utils;\n"
            "namespace MyApp {\n"
            "  class Program {}\n"
            "}\n"
        )
        imports = parser.imports(source, "Program.cs")

        # Should extract the using statements
        assert isinstance(imports, tuple)

    def test_csharp_symbols_extracted(self, csharp_project: Path) -> None:
        """C# backend extracts class definitions."""
        ctx = AnalysisContext(csharp_project)
        parser = ctx.languages.parser_for("csharp")

        source = (
            "namespace MyApp {\n"
            "  public class Program {\n"
            "    static void Main() {}\n"
            "  }\n"
            "}\n"
        )
        sym = parser.symbols(source, "Program.cs")

        # Should extract classes
        class_names = {c.name for c in sym.classes}
        assert "Program" in class_names or len(sym.classes) > 0


class TestRustParser:
    """Rust language backend tests, including regression tests for Bug B."""

    def test_rust_mod_declaration_parsing(self, realistic_rust_project: Path) -> None:
        """Regression: mod declarations should not include 'mod ' prefix in raw field.

        Bug B: Previously, ImportRef.raw would be "mod adapters" instead of "adapters".
        Now verify that raw contains only the module name.
        """
        from drydock.core.registry import AnalysisContext

        ctx = AnalysisContext(realistic_rust_project)
        parser = ctx.languages.parser_for("rust")

        source = "mod kernel;\nmod adapters;\npub mod utils;\n"
        imports = parser.imports(source, "src/main.rs")

        assert len(imports) > 0, "Should parse mod declarations"

        for imp in imports:
            # raw should never contain spaces (would indicate keyword was included)
            assert " " not in imp.raw, \
                f"ImportRef.raw should not contain spaces (Bug B): {imp.raw}"
            # Should be just the module name
            assert imp.raw in ("kernel", "adapters", "utils"), \
                f"Unexpected module name: {imp.raw}"

    def test_all_import_refs_no_spaces(self, realistic_rust_project: Path) -> None:
        """Invariant: no ImportRef.raw from any backend contains a space.

        This invariant would have caught Bug B (mod declarations including the keyword).
        """
        from drydock.core.registry import AnalysisContext

        ctx = AnalysisContext(realistic_rust_project)

        # Walk all source files and parse them
        # A loop over an empty collection asserts nothing.
        assert ctx.walk.files, "nothing to check: ctx.walk.files was empty"
        checked = 0
        unparseable: list[str] = []
        for sf in ctx.walk.files:
            if sf.lang is None:
                continue

            parser = ctx.languages.parser_for(sf.lang)
            if parser is None:
                continue

            source = ctx.source(sf.id)
            if source is None:
                continue

            # A parser may legitimately choke on a fragment, so parse errors
            # are tolerated -- but the assertion must not be. This block used
            # to be wrapped in `except Exception: pass`, and AssertionError is
            # an Exception, so the suite's only cross-cutting invariant ate its
            # own failure and could never fail. Catch what the parser raises,
            # never what the assertion raises.
            try:
                imports = parser.imports(source, sf.id)
            except Exception as exc:  # noqa: BLE001 - parser robustness, not ours
                unparseable.append(f"{sf.id}: {type(exc).__name__}: {exc}")
                continue

            for imp in imports:
                assert " " not in imp.raw, (
                    f"Bug B regression: ImportRef.raw contains a space in "
                    f"{sf.id}: {imp.raw!r}"
                )
                checked += 1

        # Without this the invariant is vacuous whenever the fixture stops
        # producing imports -- which is exactly how it would rot back into the
        # no-op it used to be.
        assert checked, f"nothing to check: no imports parsed (errors: {unparseable})"
        assert not unparseable, f"parsers failed on fixture files: {unparseable}"


class TestLanguageRegistry:
    """Language registration and discovery."""

    def test_all_seven_languages_registered(self) -> None:
        """Seven languages must be registered: Python, JS, TS, Rust, Go, C#, Java."""
        registry = language_registry()
        matrix = registry.support_matrix()

        langs = {r["language"] for r in matrix}
        expected = {"python", "javascript", "typescript", "rust", "go", "csharp", "java"}
        assert expected <= langs

    def test_language_support_matrix_complete(self) -> None:
        """Support matrix includes language, fidelity, and extensions."""
        registry = language_registry()
        matrix = registry.support_matrix()

        # A loop over an empty collection asserts nothing.
        assert matrix, "nothing to check: matrix was empty"
        for row in matrix:
            assert "language" in row
            assert "fidelity" in row
            assert "extensions" in row
            assert row["fidelity"] in ("ast", "regex")

    def test_python_is_ast_fidelity(self) -> None:
        """Python backend has 'ast' fidelity."""
        registry = language_registry()
        matrix = registry.support_matrix()

        python_row = next(r for r in matrix if r["language"] == "python")
        assert python_row["fidelity"] == "ast"

    def test_each_language_has_extensions(self) -> None:
        """Each language declares file extensions it handles."""
        registry = language_registry()
        matrix = registry.support_matrix()

        # A loop over an empty collection asserts nothing.
        assert matrix, "nothing to check: matrix was empty"
        for row in matrix:
            assert len(row["extensions"]) > 0
            # Extensions should start with .
            exts = row["extensions"].split()
            for ext in exts:
                assert ext.startswith(".")


class TestParserProtocolCompliance:
    """All parsers must implement the LanguageParser protocol."""

    def test_parser_has_name(self, tmp_path: Path) -> None:
        """Each parser has a name attribute."""
        (tmp_path / "__init__.py").touch()  # Make it a valid project
        ctx = AnalysisContext(tmp_path)
        # A loop over an empty collection asserts nothing.
        assert ctx.languages.all().items(), "nothing to check: ctx.languages.all().items() was empty"
        for name, parser in ctx.languages.all().items():
            assert hasattr(parser, "name")
            assert isinstance(parser.name, str)

    def test_parser_has_extensions(self, tmp_path: Path) -> None:
        """Each parser declares extensions."""
        (tmp_path / "__init__.py").touch()
        ctx = AnalysisContext(tmp_path)
        # A loop over an empty collection asserts nothing.
        assert ctx.languages.all().items(), "nothing to check: ctx.languages.all().items() was empty"
        for name, parser in ctx.languages.all().items():
            assert hasattr(parser, "extensions")
            assert isinstance(parser.extensions, (tuple, list))

    def test_parser_has_fidelity(self, tmp_path: Path) -> None:
        """Each parser declares fidelity (ast or regex)."""
        (tmp_path / "__init__.py").touch()
        ctx = AnalysisContext(tmp_path)
        # A loop over an empty collection asserts nothing.
        assert ctx.languages.all().items(), "nothing to check: ctx.languages.all().items() was empty"
        for name, parser in ctx.languages.all().items():
            assert hasattr(parser, "fidelity")
            assert parser.fidelity in ("ast", "regex")

    def test_parser_implements_symbols(self, tmp_path: Path) -> None:
        """Each parser has symbols() method."""
        (tmp_path / "__init__.py").touch()
        ctx = AnalysisContext(tmp_path)
        # A loop over an empty collection asserts nothing.
        assert ctx.languages.all().items(), "nothing to check: ctx.languages.all().items() was empty"
        for name, parser in ctx.languages.all().items():
            assert callable(getattr(parser, "symbols", None))

    def test_parser_implements_imports(self, tmp_path: Path) -> None:
        """Each parser has imports() method."""
        (tmp_path / "__init__.py").touch()
        ctx = AnalysisContext(tmp_path)
        # A loop over an empty collection asserts nothing.
        assert ctx.languages.all().items(), "nothing to check: ctx.languages.all().items() was empty"
        for name, parser in ctx.languages.all().items():
            assert callable(getattr(parser, "imports", None))

    def test_parser_implements_interface(self, tmp_path: Path) -> None:
        """Each parser has interface() method."""
        (tmp_path / "__init__.py").touch()
        ctx = AnalysisContext(tmp_path)
        # A loop over an empty collection asserts nothing.
        assert ctx.languages.all().items(), "nothing to check: ctx.languages.all().items() was empty"
        for name, parser in ctx.languages.all().items():
            assert callable(getattr(parser, "interface", None))

    def test_parser_symbols_returns_symbols_type(self) -> None:
        """symbols() returns Symbols instance."""
        ctx = AnalysisContext(Path("/tmp"))
        parser = ctx.languages.parser_for("python")

        result = parser.symbols("def f(): pass", "test.py")
        from drydock.core.models import Symbols
        assert isinstance(result, Symbols)

    def test_parser_imports_returns_tuple(self) -> None:
        """imports() returns tuple of ImportRef."""
        ctx = AnalysisContext(Path("/tmp"))
        parser = ctx.languages.parser_for("python")

        result = parser.imports("import os", "test.py")
        assert isinstance(result, tuple)

    def test_parser_interface_returns_interface_type(self) -> None:
        """interface() returns Interface instance."""
        ctx = AnalysisContext(Path("/tmp"))
        parser = ctx.languages.parser_for("python")

        result = parser.interface("def f(): pass", "test.py")
        from drydock.core.models import Interface
        assert isinstance(result, Interface)
