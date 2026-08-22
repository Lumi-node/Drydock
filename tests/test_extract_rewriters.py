"""Regression tests for the import rewriters.

Tests cover rewriting imports to point imports at their new locations after
extraction. Rewriters are pure functions that must never corrupt source files.
"""

import ast

import pytest

from drydock.extract.rewriters.base import BaseRewriter
from drydock.extract.rewriters.python import PythonRewriter


class TestEmptyModuleMap:
    """Bug 15: Empty module_map returns source byte-identical with count 0."""

    def test_empty_map_no_changes(self) -> None:
        """With empty module_map, every rewriter returns source unchanged."""
        rewriter = PythonRewriter()
        source = "import os\nfrom pathlib import Path\n"

        result, count = rewriter.rewrite(source, "test.py", {})

        assert result == source, "Source should be unchanged with empty map"
        assert count == 0, "Count should be 0 with empty map"


class TestIdempotence:
    """Bug 16: Rewriting twice equals rewriting once (idempotent)."""

    def test_rewrite_idempotent(self) -> None:
        """Rewriting the same source twice should produce the same result."""
        rewriter = PythonRewriter()
        source = "import mylib.core\nfrom mylib.utils import helper\n"
        module_map = {"mylib": "extracted.mylib"}

        # First rewrite
        result1, count1 = rewriter.rewrite(source, "test.py", module_map)

        # Second rewrite
        result2, count2 = rewriter.rewrite(result1, "test.py", module_map)

        assert result1 == result2, "Rewriting twice should be idempotent"
        assert count2 == 0, "Second rewrite should make no changes"


class TestPythonParseability:
    """Bug 17: After rewriting, result still parses as valid Python."""

    def test_rewritten_python_parses(self) -> None:
        """Rewritten Python must still be valid syntax."""
        rewriter = PythonRewriter()
        source = (
            "import mylib.core\n"
            "from mylib.utils import helper\n"
            "def func():\n"
            "    return mylib.core.get_value()\n"
        )
        module_map = {"mylib": "extracted"}

        result, count = rewriter.rewrite(source, "test.py", module_map)

        # Must parse
        try:
            ast.parse(result)
        except SyntaxError as e:
            pytest.fail(f"Rewritten code doesn't parse: {e}\n{result}")

    def test_all_drydock_files_parse(self) -> None:
        """All Python files in drydock/ should parse after rewriting."""
        from pathlib import Path
        import sys

        drydock_root = Path(__file__).parent.parent / "drydock"
        if not drydock_root.exists():
            pytest.skip("drydock directory not found")

        rewriter = PythonRewriter()
        module_map = {"drydock": "extracted.drydock"}

        for py_file in drydock_root.rglob("*.py"):
            if "__pycache__" in py_file.parts:
                continue

            try:
                source = py_file.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                continue

            # Rewrite
            result, _ = rewriter.rewrite(source, str(py_file.relative_to(drydock_root)), module_map)

            # Must parse
            try:
                ast.parse(result)
            except SyntaxError as e:
                pytest.fail(f"{py_file} rewritten code doesn't parse: {e}")


class TestRelativeImportsUntouched:
    """Bug 18: Relative imports are LEFT ALONE.

    A bug here produced from ..langpack.core.models import ... which broke.
    Assert relative imports are untouched and not counted.
    """

    def test_relative_imports_untouched(self) -> None:
        """Relative imports should not be rewritten."""
        rewriter = PythonRewriter()
        source = (
            "from . import sibling\n"
            "from ..parent import helper\n"
            "from ...root import func\n"
        )
        module_map = {"mylib": "extracted"}

        result, count = rewriter.rewrite(source, "mylib/sub/module.py", module_map)

        # Should not change
        assert result == source, "Relative imports should not be rewritten"
        assert count == 0, "Relative imports should not be counted"

    def test_mixed_absolute_and_relative(self) -> None:
        """Absolute imports should change; relative imports should not."""
        rewriter = PythonRewriter()
        source = (
            "from . import sibling\n"
            "import mylib.core\n"
            "from ..parent import helper\n"
        )
        module_map = {"mylib": "extracted"}

        result, count = rewriter.rewrite(source, "test.py", module_map)

        # Relative imports should still be there
        assert "from . import sibling" in result
        assert "from ..parent import helper" in result
        # Absolute import should be rewritten
        assert "extracted.core" in result
        # Count should be 1 (only the absolute import)
        assert count == 1


class TestAbsoluteImportRewriting:
    """Bug 19: Absolute imports ARE rewritten via the map."""

    def test_absolute_import_rewritten(self) -> None:
        """Absolute imports should be rewritten according to module_map."""
        rewriter = PythonRewriter()
        source = "import mylib.core\nfrom mylib.utils import helper\n"
        module_map = {"mylib": "extracted"}

        result, count = rewriter.rewrite(source, "test.py", module_map)

        assert "extracted.core" in result, "mylib.core should be rewritten"
        assert "extracted.utils" in result, "mylib.utils should be rewritten"
        assert "mylib" not in result, "old mylib references should be gone"
        assert count >= 2, "Should count at least 2 rewrites"

    def test_multiple_absolute_imports(self) -> None:
        """Multiple imports in one statement should all be rewritten."""
        rewriter = PythonRewriter()
        source = "import old.a, old.b\n"
        module_map = {"old": "new"}

        result, count = rewriter.rewrite(source, "test.py", module_map)

        assert "new.a" in result
        assert "new.b" in result
        assert "old" not in result


class TestLongestPrefixMatch:
    """Bug 20: Longest prefix wins (BaseRewriter.remap respects segments)."""

    def test_longest_prefix_match(self) -> None:
        """Longer mappings should take precedence over shorter ones."""
        rewriter = PythonRewriter()
        source = "from mylib.core.utils import helper\n"
        module_map = {
            "mylib": "pkg",
            "mylib.core": "pkg.core.inner",
        }

        result, count = rewriter.rewrite(source, "test.py", module_map)

        # Should use the longer match
        assert "pkg.core.inner.utils" in result, \
            "Should use longest prefix match (mylib.core -> pkg.core.inner)"
        assert count >= 1

    def test_segment_boundary_respected(self) -> None:
        """Mapping for 'pkg' must not match 'pkgutil'."""
        rewriter = PythonRewriter()
        source = (
            "import pkg.a\n"
            "import pkgutil\n"
        )
        module_map = {"pkg": "extracted"}

        result, count = rewriter.rewrite(source, "test.py", module_map)

        # pkg.a should be rewritten
        assert "extracted.a" in result
        # pkgutil should NOT be rewritten
        assert "pkgutil" in result, "pkgutil should not match mapping for pkg"
        assert count == 1, "Only one rewrite should occur"


class TestParseFailureHandling:
    """Bug 21: File that fails to parse returned unchanged with count 0."""

    def test_invalid_syntax_returns_unchanged(self) -> None:
        """If a file doesn't parse, return it unchanged."""
        rewriter = PythonRewriter()
        source = "import\n"  # Invalid syntax
        module_map = {"mylib": "extracted"}

        result, count = rewriter.rewrite(source, "test.py", module_map)

        assert result == source, "Unparseable source should be returned unchanged"
        assert count == 0, "Count should be 0 for unparseable source"

    def test_indentation_error_returns_unchanged(self) -> None:
        """Indentation errors should be handled gracefully."""
        rewriter = PythonRewriter()
        source = "def foo():\npass\n"  # Bad indentation
        module_map = {"old": "new"}

        result, count = rewriter.rewrite(source, "test.py", module_map)

        assert result == source
        assert count == 0


class TestComplexImportPatterns:
    """Test complex but realistic import patterns."""

    def test_from_import_with_alias(self) -> None:
        """Rewrite 'from X import Y as Z' correctly."""
        rewriter = PythonRewriter()
        source = "from mylib.core import Helper as H\n"
        module_map = {"mylib": "extracted"}

        result, count = rewriter.rewrite(source, "test.py", module_map)

        assert "extracted.core" in result
        assert "as H" in result
        assert count >= 1

    def test_multiline_import(self) -> None:
        """Rewrite multi-line import statements."""
        rewriter = PythonRewriter()
        source = (
            "from mylib.core import (\n"
            "    ClassA,\n"
            "    ClassB,\n"
            ")\n"
        )
        module_map = {"mylib": "extracted"}

        result, count = rewriter.rewrite(source, "test.py", module_map)

        assert "extracted.core" in result
        assert "ClassA" in result
        assert "ClassB" in result

    def test_import_with_as(self) -> None:
        """Rewrite 'import X as Y' correctly."""
        rewriter = PythonRewriter()
        source = "import mylib.core as mc\n"
        module_map = {"mylib": "extracted"}

        result, count = rewriter.rewrite(source, "test.py", module_map)

        assert "extracted.core" in result
        assert "as mc" in result

    def test_importlib_import_module(self) -> None:
        """Rewrite importlib.import_module() calls."""
        rewriter = PythonRewriter()
        source = 'import importlib\nmod = importlib.import_module("mylib.core")\n'
        module_map = {"mylib": "extracted"}

        result, count = rewriter.rewrite(source, "test.py", module_map)

        # The string should be rewritten
        assert '"extracted.core"' in result or "'extracted.core'" in result

    def test_dunder_import(self) -> None:
        """Rewrite __import__() calls."""
        rewriter = PythonRewriter()
        source = 'mod = __import__("mylib.core")\n'
        module_map = {"mylib": "extracted"}

        result, count = rewriter.rewrite(source, "test.py", module_map)

        # The string should be rewritten
        assert '"extracted.core"' in result or "'extracted.core'" in result


class TestBaseRewriterHelpers:
    """Test BaseRewriter utility methods."""

    def test_longest_prefix_match_utility(self) -> None:
        """BaseRewriter.longest_prefix_match respects segment boundaries."""
        module_map = {
            "pkg": "new_pkg",
            "pkg.sub": "new_pkg.sub",
        }

        # Should match pkg.sub.mod with "pkg.sub"
        result = BaseRewriter.longest_prefix_match("pkg.sub.mod", module_map)
        assert result == ("pkg.sub", "new_pkg.sub")

        # Should match pkg.other with "pkg"
        result = BaseRewriter.longest_prefix_match("pkg.other", module_map)
        assert result == ("pkg", "new_pkg")

        # Should NOT match pkgutil
        result = BaseRewriter.longest_prefix_match("pkgutil", module_map)
        assert result is None

    def test_remap_utility(self) -> None:
        """BaseRewriter.remap applies the longest match."""
        module_map = {
            "old": "new",
            "old.sub": "new.inner",
        }

        # old.sub.mod -> new.inner.mod
        result = BaseRewriter.remap("old.sub.mod", module_map)
        assert result == "new.inner.mod"

        # old.other -> new.other
        result = BaseRewriter.remap("old.other", module_map)
        assert result == "new.other"

        # unmapped -> None
        result = BaseRewriter.remap("unmapped", module_map)
        assert result is None
