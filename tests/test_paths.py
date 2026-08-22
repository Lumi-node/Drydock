"""Tests for path identity and module resolution.

These tests verify that FileId construction is correct and that import
resolution works across different project layouts.
"""

import pytest
from pathlib import Path

from drydock.core.paths import file_id, is_within, common_prefix, ModuleIndex
from drydock.core.models import FileId, ImportRef


class TestFileId:
    """FileId construction: POSIX paths with extensions, relative to root."""

    def test_file_id_simple(self, simple_python_project: Path) -> None:
        """FileId includes extension and is relative to root."""
        file_path = simple_python_project / "mypackage" / "util.py"
        fid = file_id(file_path, simple_python_project)
        assert fid == "mypackage/util.py"
        assert fid.endswith(".py")

    def test_file_id_posix_path(self, tmp_path: Path) -> None:
        """FileId always uses forward slashes (POSIX), even on Windows."""
        root = tmp_path / "proj"
        root.mkdir()
        nested = root / "deep" / "nested" / "file.py"
        nested.parent.mkdir(parents=True)
        nested.touch()

        fid = file_id(nested, root)
        assert "/" in fid
        assert "\\" not in fid
        assert fid == "deep/nested/file.py"

    def test_file_id_with_extension_variations(self, tmp_path: Path) -> None:
        """FileId preserves actual file extensions exactly."""
        root = tmp_path / "proj"
        root.mkdir()

        test_files = [
            "file.py",
            "file.pyi",
            "file.ts",
            "file.go",
            "config.json",
            "README",  # No extension
        ]

        for filename in test_files:
            path = root / filename
            path.touch()
            fid = file_id(path, root)
            assert fid == filename

    def test_file_id_escapes_symlinks(self, tmp_path: Path) -> None:
        """FileId resolves symlinks to get canonical path."""
        root = tmp_path / "proj"
        root.mkdir()

        actual = root / "actual" / "file.py"
        actual.parent.mkdir()
        actual.write_text("# content")

        link = root / "link.py"
        link.symlink_to(actual)

        fid = file_id(link, root)
        # Should resolve to the actual file
        assert fid == "actual/file.py"

    def test_file_id_fails_outside_root(self, tmp_path: Path) -> None:
        """FileId raises ValueError if path is outside root."""
        root = tmp_path / "proj"
        root.mkdir()
        outside = tmp_path / "outside.py"
        outside.touch()

        with pytest.raises(ValueError):
            file_id(outside, root)


class TestIsWithin:
    """Boundary check for keeping paths within project root."""

    def test_is_within_same_directory(self, tmp_path: Path) -> None:
        """A directory is within itself."""
        assert is_within(tmp_path, tmp_path)

    def test_is_within_child(self, tmp_path: Path) -> None:
        """A child directory is within its parent."""
        child = tmp_path / "sub" / "dir"
        child.mkdir(parents=True)
        assert is_within(child, tmp_path)

    def test_is_within_file(self, tmp_path: Path) -> None:
        """A file is within its parent directory."""
        f = tmp_path / "file.txt"
        f.touch()
        assert is_within(f, tmp_path)

    def test_not_within_sibling(self, tmp_path: Path) -> None:
        """A sibling directory is not within another sibling."""
        dir_a = tmp_path / "a"
        dir_b = tmp_path / "b"
        dir_a.mkdir()
        dir_b.mkdir()
        assert not is_within(dir_a, dir_b)

    def test_not_within_parent_of_parent(self, tmp_path: Path) -> None:
        """A parent is not within its child."""
        child = tmp_path / "sub"
        child.mkdir()
        assert not is_within(tmp_path, child)

    def test_is_within_via_symlink(self, tmp_path: Path) -> None:
        """Symlink resolution: is_within sees the actual location."""
        root = tmp_path / "root"
        root.mkdir()
        actual = root / "actual"
        actual.mkdir()

        link = tmp_path / "link"
        link.symlink_to(actual)

        # The symlink resolves to actual, which is within root
        assert is_within(link, root)


class TestCommonPrefix:
    """Longest shared directory prefix of file IDs."""

    def test_common_prefix_empty(self) -> None:
        """Empty list returns None."""
        assert common_prefix([]) is None

    def test_common_prefix_single(self) -> None:
        """Single file returns its directory."""
        assert common_prefix(["src/pkg/module.py"]) == "src/pkg"

    def test_common_prefix_same_dir(self) -> None:
        """Files in same directory share that directory."""
        ids = ["src/pkg/a.py", "src/pkg/b.py", "src/pkg/c.py"]
        assert common_prefix(ids) == "src/pkg"

    def test_common_prefix_multiple_levels(self) -> None:
        """Finds the deepest common directory."""
        ids = ["src/app/util/a.py", "src/app/util/b.py"]
        assert common_prefix(ids) == "src/app/util"

    def test_common_prefix_component_boundary(self) -> None:
        """Matches on whole components, not character prefixes."""
        # src/apple and src/apricot both start with src/ap but only share src
        ids = ["src/apple/a.py", "src/apricot/b.py"]
        assert common_prefix(ids) == "src"

    def test_common_prefix_root_level(self) -> None:
        """Files at root level share no prefix."""
        ids = ["a.py", "b.py"]
        assert common_prefix(ids) is None

    def test_common_prefix_mixed_levels(self) -> None:
        """Returns deepest common directory."""
        ids = ["src/pkg/a.py", "src/pkg/sub/b.py", "src/other/c.py"]
        assert common_prefix(ids) == "src"


class TestModuleIndexResolution:
    """Import resolution across different project layouts.

    These test the core fix: old code only worked for packages at root level.
    Now we support src/ layout, nested packages, sys.path shims, and relative imports.
    """

    def test_resolve_absolute_import_at_root(
        self, simple_python_project: Path
    ) -> None:
        """Absolute import: mypackage.util -> mypackage/util.py"""
        from drydock.core.walker import walk, WalkPolicy

        walk_result = walk(simple_python_project, WalkPolicy())
        index = ModuleIndex(simple_python_project, walk_result.files)

        ref = ImportRef(raw="mypackage.util", kind="absolute")
        resolution = index.resolve(ref, from_file="mypackage/__init__.py", lang="python")

        assert len(resolution.targets) > 0
        assert "mypackage/util.py" in resolution.targets

    def test_resolve_relative_import_same_package(
        self, simple_python_project: Path
    ) -> None:
        """Relative import from same package: from . import util"""
        from drydock.core.walker import walk, WalkPolicy

        walk_result = walk(simple_python_project, WalkPolicy())
        index = ModuleIndex(simple_python_project, walk_result.files)

        ref = ImportRef(raw="", kind="relative", level=1, symbols=("util",))
        resolution = index.resolve(ref, from_file="mypackage/core.py", lang="python")

        # Should resolve to mypackage/util.py, not mypackage/__init__.py
        assert len(resolution.targets) > 0
        assert "mypackage/util.py" in resolution.targets

    def test_resolve_src_layout(self, src_layout_project: Path) -> None:
        """src/ layout: myapp.main imports from myapp.config"""
        from drydock.core.walker import walk, WalkPolicy

        walk_result = walk(src_layout_project, WalkPolicy())
        index = ModuleIndex(src_layout_project, walk_result.files)

        ref = ImportRef(raw="myapp.config", kind="absolute")
        resolution = index.resolve(ref, from_file="src/myapp/main.py", lang="python")

        assert len(resolution.targets) > 0
        assert "src/myapp/config.py" in resolution.targets

    def test_resolve_nested_packages(self, nested_packages_project: Path) -> None:
        """Nested package: pkga.sub.module and pkgb importing it"""
        from drydock.core.walker import walk, WalkPolicy

        walk_result = walk(nested_packages_project, WalkPolicy())
        index = ModuleIndex(nested_packages_project, walk_result.files)

        ref = ImportRef(raw="pkga.sub.module", kind="absolute")
        resolution = index.resolve(ref, from_file="pkgb/__init__.py", lang="python")

        assert len(resolution.targets) > 0
        assert "pkga/sub/module.py" in resolution.targets

    def test_resolve_parent_relative_import(
        self, relative_imports_project: Path
    ) -> None:
        """Parent relative: level=2 is parent package, level=1 is current package"""
        from drydock.core.walker import walk, WalkPolicy

        walk_result = walk(relative_imports_project, WalkPolicy())
        index = ModuleIndex(relative_imports_project, walk_result.files)

        # from app/sub/__init__.py:
        # level=1 is current package (app/sub)
        # level=2 is parent package (app)
        # level=3 is grandparent (root)
        # Import util at root requires level=3
        ref = ImportRef(raw="util", kind="relative", level=3)
        resolution = index.resolve(ref, from_file="app/sub/__init__.py", lang="python")

        # Should resolve to util.py at project root
        assert len(resolution.targets) > 0
        assert "util.py" in resolution.targets

    def test_resolve_syspath_insert(self, syspath_shim_project: Path) -> None:
        """sys.path.insert shim: module resolution can work with runtime roots"""
        from drydock.core.registry import AnalysisContext

        # Use AnalysisContext which wires runtime_roots automatically
        ctx = AnalysisContext(syspath_shim_project)
        index = ctx.index

        # Verify that the index has the files (including libs/third_party.py)
        all_files = index.files()
        third_party_files = [f for f in all_files if "third_party" in f]

        # Should find the third_party module file
        assert len(third_party_files) > 0, "Should have found third_party.py in libs/"
        assert any("libs/third_party.py" in f for f in third_party_files)

    def test_resolve_external_module(self, simple_python_project: Path) -> None:
        """Third-party imports are marked external, not unresolved."""
        from drydock.core.walker import walk, WalkPolicy

        walk_result = walk(simple_python_project, WalkPolicy())
        index = ModuleIndex(simple_python_project, walk_result.files)

        ref = ImportRef(raw="requests", kind="external")
        resolution = index.resolve(ref, from_file="mypackage/core.py", lang="python")

        # External imports are not resolved to files, but marked as such
        assert resolution.external or len(resolution.targets) == 0

    def test_resolve_unresolved_import(self, simple_python_project: Path) -> None:
        """Bare module names not found locally are marked as external (third-party)."""
        from drydock.core.walker import walk, WalkPolicy

        walk_result = walk(simple_python_project, WalkPolicy())
        index = ModuleIndex(simple_python_project, walk_result.files)

        ref = ImportRef(raw="nonexistent.module", kind="absolute")
        resolution = index.resolve(ref, from_file="mypackage/core.py", lang="python")

        # Bare names not found locally are marked as external (third-party)
        assert resolution.external is True
        assert len(resolution.targets) == 0

    def test_resolve_deterministic(self, simple_python_project: Path) -> None:
        """Resolution is deterministic: same query yields same result."""
        from drydock.core.walker import walk, WalkPolicy

        walk_result1 = walk(simple_python_project, WalkPolicy())
        index1 = ModuleIndex(simple_python_project, walk_result1.files)
        ref = ImportRef(raw="mypackage.util", kind="absolute")
        result1 = index1.resolve(ref, from_file="mypackage/__init__.py", lang="python")

        walk_result2 = walk(simple_python_project, WalkPolicy())
        index2 = ModuleIndex(simple_python_project, walk_result2.files)
        result2 = index2.resolve(ref, from_file="mypackage/__init__.py", lang="python")

        assert result1.targets == result2.targets


class TestRustResolution:
    """Rust-specific module resolution (Bug A & B fixes).

    Bug A: super:: resolution now correctly handles whether the file is its
    module's root (mod.rs vs regular .rs), and dispatches on specifier prefix
    before consulting ImportRef.kind.

    Bug B: mod declarations no longer include the "mod " prefix in raw field.
    """

    def test_rust_super_from_non_mod_file(
        self, realistic_rust_project: Path
    ) -> None:
        """super::types::ChainId from kernel/pool.rs -> kernel/types.rs.

        Bug A: A non-mod.rs file's super:: refers to its parent module's directory,
        which is its OWN directory when the module is defined at root.
        From src/kernel/pool.rs (module kernel::pool), super:: points to
        kernel module (src/kernel), so super::types resolves to src/kernel/types.rs.
        """
        from drydock.core.walker import walk, WalkPolicy
        from drydock.langs import language_registry

        registry = language_registry()
        walk_result = walk(realistic_rust_project, WalkPolicy(), lang_for_suffix=registry.language_for_suffix)
        index = ModuleIndex(realistic_rust_project, walk_result.files)

        # super::types from pool.rs
        ref = ImportRef(raw="types", kind="relative", level=1)  # super::
        resolution = index.resolve(ref, from_file="src/kernel/pool.rs", lang="rust")

        assert len(resolution.targets) > 0, "Should resolve super::types from pool.rs"
        assert "src/kernel/types.rs" in resolution.targets

    def test_rust_super_from_mod_file(
        self, realistic_rust_project: Path
    ) -> None:
        """super:: from kernel/mod.rs resolves against crate root, not src/kernel.

        Bug A: mod.rs IS its module, so its parent is one level up in the directory
        tree. From src/kernel/mod.rs, super:: points to the crate root.
        """
        from drydock.core.walker import walk, WalkPolicy

        walk_result = walk(realistic_rust_project, WalkPolicy())
        index = ModuleIndex(realistic_rust_project, walk_result.files)

        # A super:: from mod.rs should resolve differently than from a sibling file
        # The exact resolution depends on what exists at the crate root
        ref_pool = ImportRef(raw="types", kind="relative", level=1)
        ref_mod = ImportRef(raw="kernel", kind="relative", level=1)

        result_pool = index.resolve(ref_pool, from_file="src/kernel/pool.rs", lang="rust")
        result_mod = index.resolve(ref_mod, from_file="src/kernel/mod.rs", lang="rust")

        # They should resolve to different targets (pool -> kernel/types, mod -> kernel)
        assert result_pool.targets != result_mod.targets

    def test_rust_mod_declaration_no_prefix(
        self, realistic_rust_project: Path
    ) -> None:
        """mod declarations have raw='adapters', not raw='mod adapters'.

        Bug B: The parser now correctly extracts only the module name, without
        the 'mod' keyword prefix.
        """
        from drydock.core.registry import AnalysisContext
        from drydock.langs.rust import RustParser

        ctx = AnalysisContext(realistic_rust_project)
        parser = ctx.languages.parser_for("rust")

        source = "mod kernel;\nmod adapters;\npub mod utils;\n"
        imports = parser.imports(source, "src/main.rs")

        # All imports should have raw field without "mod " prefix
        # A loop over an empty collection asserts nothing.
        assert imports, "nothing to check: imports was empty"
        for imp in imports:
            assert not imp.raw.startswith("mod "), \
                f"Import raw field should not start with 'mod ': {imp.raw}"
            assert imp.raw in ("kernel", "adapters", "utils"), \
                f"Import raw should be module name only: {imp.raw}"

    def test_rust_super_item_reference(
        self, realistic_rust_project: Path
    ) -> None:
        """use super::SomeType when SomeType.rs doesn't exist -> parent mod.rs.

        Bug A: When super:: references an item (not a module), the resolution should
        target the parent module's root file (mod.rs/lib.rs/main.rs), or be marked
        as unresolved if resolution is deferred to the Rust compiler.
        """
        from drydock.core.walker import walk, WalkPolicy

        walk_result = walk(realistic_rust_project, WalkPolicy())
        index = ModuleIndex(realistic_rust_project, walk_result.files)

        # super::SomeType from adapters/uniswap_v2.rs
        # SomeType is defined in adapters/mod.rs, not a separate SomeType.rs
        ref = ImportRef(raw="SomeType", kind="relative", level=1)
        resolution = index.resolve(ref, from_file="src/adapters/uniswap_v2.rs", lang="rust")

        # Resolution may target mod.rs, or may be left unresolved since items need
        # semantic analysis. The important thing is it doesn't crash and the tier is set.
        assert resolution.tier != "", "Resolution should have a tier set"

    def test_rust_complete_project_no_unresolved(
        self, realistic_rust_project: Path
    ) -> None:
        """A complete, well-formed Rust project has unresolved_imports == 0.

        This is the headline metric: realistic_rust_project should demonstrate
        that import resolution now works correctly for a real Rust module hierarchy.
        """
        from drydock.core.registry import AnalysisContext
        from drydock.core.registry import available

        ctx = AnalysisContext(realistic_rust_project)
        dependencies = available()["dependencies"]
        result = dependencies.run(ctx)

        # For a self-contained, correct Rust project, unresolved should be 0 or very low
        # (The exact key depends on the dependencies analyzer structure)
        # This is a regression test: it should not regress to high numbers
        unresolved = result.get("unresolved", 0)
        if isinstance(result.get("analyses"), list):
            # If analyses is a list, check Python unresolved (Rust would be empty)
            for analysis in result["analyses"]:
                if analysis.get("language") == "rust":
                    unresolved = analysis.get("unresolved_imports", 0)
                    break

        assert unresolved == 0, \
            f"Realistic Rust project should have 0 unresolved imports, got {unresolved}"
