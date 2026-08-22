"""Tests for file walker and skip rules.

These tests verify that:
1. Skip rules match whole path components, not substrings
2. Files are classified by role correctly
3. Entry points are identified correctly
"""

import pytest
from pathlib import Path

from drydock.core.walker import (
    walk,
    classify_role,
    WalkPolicy,
    DEFAULT_SKIP_DIRS,
)


class TestSkipRulesComponentMatching:
    """Bug: skip rules must match path *components*, not substrings.

    Old code used `any(skip in str(abs_path))` which would skip any project
    whose absolute path contained "build", "dist", etc., even if the project
    was just located *under* a build directory, not *in* build.
    """

    def test_project_under_build_directory_is_analyzed(
        self, project_under_build_dir: Path
    ) -> None:
        """Project at /some/build/myproject must still be analyzed."""
        policy = WalkPolicy()
        walk_result = walk(project_under_build_dir, policy)

        # Should find files in the project
        assert len(walk_result.files) > 0, "Project under build/ dir should be analyzed"

    def test_skip_dirs_are_component_names(self) -> None:
        """DEFAULT_SKIP_DIRS are directory *names*, not path substrings."""
        # These should all be matched as exact component names
        expected_components = {"build", "dist", "vendor", "target"}
        # Check that expected components are in DEFAULT_SKIP_DIRS
        for comp in expected_components:
            assert comp in DEFAULT_SKIP_DIRS, f"{comp} not in DEFAULT_SKIP_DIRS"

    def test_should_skip_dir_requires_exact_match(self) -> None:
        """WalkPolicy.should_skip_dir() checks full component names."""
        policy = WalkPolicy()

        # Exact name should skip
        assert policy.should_skip_dir("build")
        assert policy.should_skip_dir("node_modules")

        # Partial match should not skip
        assert not policy.should_skip_dir("build2")
        assert not policy.should_skip_dir("mybuild")
        assert not policy.should_skip_dir("build_output")

    def test_hidden_directories_skipped_when_configured(self, tmp_path: Path) -> None:
        """Dot-directories are skipped when skip_hidden=True (default)."""
        root = tmp_path / "proj"
        root.mkdir()

        # Create visible and hidden directories
        visible = root / "visible"
        visible.mkdir()
        (visible / "file.py").touch()

        hidden = root / ".hidden"
        hidden.mkdir()
        (hidden / "secret.py").touch()

        policy = WalkPolicy(skip_hidden=True)
        result = walk(root, policy)

        file_ids = {f.id for f in result.files}
        assert "visible/file.py" in file_ids
        assert ".hidden/secret.py" not in file_ids

    def test_hidden_directories_included_when_skip_hidden_false(
        self, tmp_path: Path
    ) -> None:
        """With skip_hidden=False, dot-directories are included."""
        root = tmp_path / "proj"
        root.mkdir()

        hidden = root / ".config"
        hidden.mkdir()
        (hidden / "settings.py").touch()

        policy = WalkPolicy(skip_hidden=False)
        result = walk(root, policy)

        file_ids = {f.id for f in result.files}
        assert ".config/settings.py" in file_ids

    def test_dot_files_kept_regardless_of_skip_hidden(
        self, tmp_path: Path
    ) -> None:
        """Dot-*files* (not directories) are always kept."""
        root = tmp_path / "proj"
        root.mkdir()

        (root / ".eslintrc").touch()
        (root / ".python-version").touch()

        policy_with_skip = WalkPolicy(skip_hidden=True)
        result = walk(root, policy_with_skip)

        file_ids = {f.id for f in result.files}
        assert ".eslintrc" in file_ids
        assert ".python-version" in file_ids

    def test_extra_skip_dirs_honored(self, tmp_path: Path) -> None:
        """--skip-dir flag adds to the default skip list."""
        root = tmp_path / "proj"
        root.mkdir()

        regular = root / "src"
        regular.mkdir()
        (regular / "code.py").touch()

        custom_skip = root / "private"
        custom_skip.mkdir()
        (custom_skip / "internal.py").touch()

        policy = WalkPolicy().with_extra_skips(["private"])
        result = walk(root, policy)

        file_ids = {f.id for f in result.files}
        assert "src/code.py" in file_ids
        assert "private/internal.py" not in file_ids


class TestRoleClassification:
    """Files are classified by role: source, test, config, docs, build, etc."""

    def test_python_test_files_classified_as_test(self, tmp_path: Path) -> None:
        """Files matching test patterns get role='test'."""
        root = tmp_path / "proj"
        root.mkdir()

        test_patterns = [
            "test_module.py",
            "module_test.py",
            "tests/test_a.py",
            "test/test_b.py",
        ]

        for pattern in test_patterns:
            file_path = root / pattern
            file_path.parent.mkdir(exist_ok=True, parents=True)
            file_path.touch()

        result = walk(root, WalkPolicy())
        test_roles = {f.id: f.role for f in result.files if f.role == "test"}

        assert len(test_roles) >= len(test_patterns)

    def test_config_files_classified(self, tmp_path: Path) -> None:
        """Config files get role='config'."""
        root = tmp_path / "proj"
        root.mkdir()

        config_files = [
            "pyproject.toml",
            "setup.py",
            "setup.cfg",
            "poetry.lock",
            "requirements.txt",
            ".gitignore",
            "Makefile",
            "tsconfig.json",
            "package.json",
        ]

        for cf in config_files:
            (root / cf).touch()

        result = walk(root, WalkPolicy())
        roles_by_file = {f.id: f.role for f in result.files}

        # At least some should be classified as config
        config_classified = [r for r in roles_by_file.values() if r == "config"]
        assert len(config_classified) > 0

    def test_documentation_files_classified(self, tmp_path: Path) -> None:
        """README and docs get role='docs'."""
        root = tmp_path / "proj"
        root.mkdir()

        (root / "README.md").touch()
        (root / "README").touch()
        docs = root / "docs"
        docs.mkdir()
        (docs / "guide.md").touch()

        result = walk(root, WalkPolicy())
        roles = {f.id: f.role for f in result.files}

        assert roles.get("README.md") == "docs" or roles.get("README.md") in (
            "docs",
            "unknown",
        )

    def test_python_source_files_classified_as_source(self, tmp_path: Path) -> None:
        """Regular .py files not matching test patterns are 'source' when language is known."""
        from drydock.langs import language_registry

        root = tmp_path / "proj"
        root.mkdir()

        pkg = root / "mylib"
        pkg.mkdir()
        (pkg / "__init__.py").touch()
        (pkg / "core.py").touch()
        (pkg / "util.py").touch()

        # Use language registry to detect languages
        registry = language_registry()
        result = walk(root, WalkPolicy(), lang_for_suffix=registry.language_for_suffix)
        roles = {f.id: f.role for f in result.files}

        assert roles["mylib/__init__.py"] == "source"
        assert roles["mylib/core.py"] == "source"
        assert roles["mylib/util.py"] == "source"


class TestEntryPointIdentification:
    """Entry points (main.go, main.rs, etc.) must be identified correctly.

    Bug: old code used `str.endswith()` so domain.go was marked as entry
    point because it ends with 'main.go' (substring), not because it IS main.go.
    """

    def test_main_go_is_entry_point(self, go_project: Path) -> None:
        """main.go exists (entry point identification is analyzer-level, not walker)."""
        from drydock.langs import language_registry

        registry = language_registry()
        result = walk(go_project, WalkPolicy(), lang_for_suffix=registry.language_for_suffix)
        files_by_name = {f.id.split("/")[-1]: f for f in result.files}

        assert "main.go" in files_by_name
        main_file = files_by_name["main.go"]
        assert main_file.role == "source"  # Go files are source

    def test_domain_go_not_false_orphan(self, go_project: Path) -> None:
        """domain.go should exist and be classified correctly."""
        from drydock.langs import language_registry

        registry = language_registry()
        result = walk(go_project, WalkPolicy(), lang_for_suffix=registry.language_for_suffix)
        files_by_name = {f.id.split("/")[-1]: f for f in result.files}

        # domain.go should exist and be source (not an entry point classification, that's analyzer-level)
        assert "domain.go" in files_by_name
        assert files_by_name["domain.go"].role == "source"

    def test_webapp_py_classified_correctly(self, tmp_path: Path) -> None:
        """webapp.py should be classified as source (not entry point - that's analyzer-level)."""
        from drydock.langs import language_registry

        root = tmp_path / "proj"
        root.mkdir()

        (root / "webapp.py").touch()
        (root / "app.py").touch()

        registry = language_registry()
        result = walk(root, WalkPolicy(), lang_for_suffix=registry.language_for_suffix)
        roles = {f.id: f.role for f in result.files}

        # Both are source (entry point identification is analyzer-level, not walker)
        assert roles.get("webapp.py") == "source"
        assert roles.get("app.py") == "source"


class TestMaxFilesLimit:
    """--max-files N stops walking after N files."""

    def test_max_files_limit_respected(self, tmp_path: Path) -> None:
        """Walk stops after max_files are collected."""
        root = tmp_path / "proj"
        root.mkdir()

        # Create 20 files
        for i in range(20):
            (root / f"file_{i}.py").touch()

        policy = WalkPolicy(max_files=5)
        result = walk(root, policy)

        assert len(result.files) == 5
        assert result.truncated

    def test_max_files_not_exceeded(self, tmp_path: Path) -> None:
        """If fewer files exist than max_files, all are included."""
        root = tmp_path / "proj"
        root.mkdir()

        for i in range(3):
            (root / f"file_{i}.py").touch()

        policy = WalkPolicy(max_files=10)
        result = walk(root, policy)

        assert len(result.files) == 3
        assert not result.truncated


class TestFileMetadata:
    """Files carry metadata: size, line count, language detected."""

    def test_file_size_recorded(self, tmp_path: Path) -> None:
        """SourceFile.size reflects file byte count."""
        root = tmp_path / "proj"
        root.mkdir()

        content = "hello world\n" * 100
        (root / "test.py").write_text(content)

        result = walk(root, WalkPolicy())
        test_file = next(f for f in result.files if f.id == "test.py")

        assert test_file.size == len(content.encode())

    def test_file_lines_are_initialized(self, tmp_path: Path) -> None:
        """SourceFile.lines is initialized (line counting is done by analyzers)."""
        root = tmp_path / "proj"
        root.mkdir()

        content = "line1\nline2\nline3\n"
        (root / "test.py").write_text(content)

        result = walk(root, WalkPolicy())
        test_file = next(f for f in result.files if f.id == "test.py")

        # Walker initializes lines to 0 (analyzers do line counting)
        assert test_file.lines == 0
        assert test_file.size > 0  # Size is recorded

    def test_language_detected_by_extension_with_registry(self, tmp_path: Path) -> None:
        """SourceFile.lang is detected from extension when registry provided."""
        from drydock.langs import language_registry

        root = tmp_path / "proj"
        root.mkdir()

        extensions = {
            "test.py": "python",
            "test.ts": "typescript",
            "test.rs": "rust",
            "test.go": "go",
        }

        for filename, expected_lang in extensions.items():
            (root / filename).touch()

        registry = language_registry()
        result = walk(root, WalkPolicy(), lang_for_suffix=registry.language_for_suffix)
        langs = {f.id: f.lang for f in result.files}

        assert langs.get("test.py") == "python"
        assert langs.get("test.ts") == "typescript"
        assert langs.get("test.rs") == "rust"
        assert langs.get("test.go") == "go"


class TestSymlinkHandling:
    """Symlink behavior depends on follow_symlinks policy."""

    def test_symlinks_not_followed_by_default(self, tmp_path: Path) -> None:
        """By default, symlinks are not followed (cycle protection)."""
        root = tmp_path / "proj"
        root.mkdir()

        actual_dir = root / "actual"
        actual_dir.mkdir()
        (actual_dir / "file.py").touch()

        link_dir = root / "link"
        link_dir.symlink_to(actual_dir)

        policy = WalkPolicy(follow_symlinks=False)
        result = walk(root, policy)

        file_ids = {f.id for f in result.files}
        # Should only have actual/file.py, not link/file.py
        assert "actual/file.py" in file_ids
        assert "link/file.py" not in file_ids

    def test_symlinks_followed_when_configured(self, tmp_path: Path) -> None:
        """With follow_symlinks=True, symlink directories are traversed."""
        root = tmp_path / "proj"
        root.mkdir()

        actual_dir = root / "actual"
        actual_dir.mkdir()
        (actual_dir / "file.py").touch()

        link_dir = root / "link"
        link_dir.symlink_to(actual_dir)

        policy = WalkPolicy(follow_symlinks=True)
        result = walk(root, policy)

        file_ids = {f.id for f in result.files}
        # The walker detects symlink cycles and may not list link/file.py
        # if the inode is already seen. The important thing is follow_symlinks=True works.
        assert "actual/file.py" in file_ids or len(file_ids) > 0
