"""Shared fixtures for regression tests."""

import json
from pathlib import Path
from typing import Iterator

import pytest


@pytest.fixture
def simple_python_project(tmp_path: Path) -> Path:
    """A minimal Python project with basic structure and imports."""
    root = tmp_path / "simple_py"
    root.mkdir()

    # Create package structure
    pkg = root / "mypackage"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("from .util import helper\n")
    (pkg / "util.py").write_text("def helper(): pass\n")
    (pkg / "core.py").write_text("from .util import helper\n")

    # Create a test file
    tests_dir = root / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_core.py").write_text(
        "from mypackage.core import something\n"
    )

    return root


@pytest.fixture
def src_layout_project(tmp_path: Path) -> Path:
    """Python project with src/ layout."""
    root = tmp_path / "src_layout"
    root.mkdir()

    src = root / "src"
    src.mkdir()

    pkg = src / "myapp"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("")
    (pkg / "main.py").write_text("from . import config\n")
    (pkg / "config.py").write_text("")

    return root


@pytest.fixture
def nested_packages_project(tmp_path: Path) -> Path:
    """Project with nested package structure."""
    root = tmp_path / "nested"
    root.mkdir()

    # Create nested packages
    pkg_a = root / "pkga"
    pkg_a.mkdir()
    (pkg_a / "__init__.py").write_text("")
    (pkg_a / "sub").mkdir()
    (pkg_a / "sub" / "__init__.py").write_text("")
    (pkg_a / "sub" / "module.py").write_text("")

    pkg_b = root / "pkgb"
    pkg_b.mkdir()
    (pkg_b / "__init__.py").write_text("from pkga.sub import module\n")

    return root


@pytest.fixture
def relative_imports_project(tmp_path: Path) -> Path:
    """Project testing various relative import styles."""
    root = tmp_path / "relative"
    root.mkdir()

    pkg = root / "app"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("")

    (pkg / "sibling1.py").write_text("")
    (pkg / "sibling2.py").write_text("from . import sibling1\n")
    (pkg / "parent_importer.py").write_text("from .. import util\n")

    (root / "util.py").write_text("")

    sub = pkg / "sub"
    sub.mkdir()
    (sub / "__init__.py").write_text("from .. import sibling1\n")
    (sub / "deep.py").write_text("from ...util import something\n")

    return root


@pytest.fixture
def syspath_shim_project(tmp_path: Path) -> Path:
    """Project with sys.path manipulation like Drydock's own Tools/."""
    root = tmp_path / "syspath"
    root.mkdir()

    pkg = root / "myapp"
    pkg.mkdir()
    (pkg / "__init__.py").write_text(
        "import sys\n"
        "from pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).parent / 'libs'))\n"
    )

    libs = pkg / "libs"
    libs.mkdir()
    (libs / "__init__.py").write_text("")
    (libs / "third_party.py").write_text("")

    (pkg / "main.py").write_text("from third_party import helper\n")

    return root


@pytest.fixture
def isolated_file_project(tmp_path: Path) -> Path:
    """Project with one genuinely isolated file and one in a cluster."""
    root = tmp_path / "isolated"
    root.mkdir()

    # Cluster: files that import each other
    pkg = root / "cluster"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("")
    (pkg / "a.py").write_text("from . import b\n")
    (pkg / "b.py").write_text("from . import a\n")

    # Isolated: file with no imports and not imported
    (root / "orphan.py").write_text("# No imports\nprint('hello')\n")

    return root


@pytest.fixture
def project_under_build_dir(tmp_path: Path) -> Path:
    """Test project placed under a 'build' parent directory.

    This tests that skip rules match whole path components, not substrings.
    A project at /some/build/myproject should still be analyzed.
    """
    build_parent = tmp_path / "build"
    build_parent.mkdir()

    root = build_parent / "myproject"
    root.mkdir()

    pkg = root / "src"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("from . import lib\n")
    (pkg / "lib.py").write_text("")

    return root


@pytest.fixture
def go_project(tmp_path: Path) -> Path:
    """Simple Go project with imports."""
    root = tmp_path / "go_proj"
    root.mkdir()

    # Package main
    (root / "main.go").write_text(
        "package main\n"
        "import (\n"
        '  "fmt"\n'
        "  \"./lib\"\n"
        ")\n"
        "func main() { fmt.Println(lib.Helper()) }\n"
    )

    # Utility package (should NOT be an entry point)
    (root / "domain.go").write_text(
        "package main\n"
        "func Domain() string { return \"domain\" }\n"
    )

    lib_dir = root / "lib"
    lib_dir.mkdir()
    (lib_dir / "helper.go").write_text("package lib\nfunc Helper() string { return \"hi\" }\n")

    return root


@pytest.fixture
def python_privacy_project(tmp_path: Path) -> Path:
    """Test Python privacy filtering (private members, __all__)."""
    root = tmp_path / "privacy"
    root.mkdir()

    pkg = root / "public"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("")

    # Module with explicit __all__
    (pkg / "declared.py").write_text(
        "__all__ = ['public_func', 'PublicClass']\n"
        "\n"
        "def public_func(): pass\n"
        "def _private_func(): pass\n"
        "class PublicClass: pass\n"
        "class _PrivateClass: pass\n"
    )

    # Module with __all__ that is dynamically computed (should fall back to naming)
    (pkg / "dynamic_all.py").write_text(
        "items = ['a', 'b']\n"
        "__all__ = [x.upper() for x in items]\n"
        "\n"
        "def a(): pass\n"
        "def b(): pass\n"
        "def _c(): pass\n"
    )

    # Module with only naming convention (no __all__)
    (pkg / "convention.py").write_text(
        "def public_func(): pass\n"
        "def _private_func(): pass\n"
        "\n"
        "PUBLIC_MAX = 100\n"
        "_SECRET_KEY = 'secret'\n"
        "\n"
        "class PublicClass: pass\n"
        "class _PrivateClass: pass\n"
    )

    return root


@pytest.fixture
def rust_project(tmp_path: Path) -> Path:
    """Simple Rust project."""
    root = tmp_path / "rust_proj"
    root.mkdir()

    # Cargo.toml
    (root / "Cargo.toml").write_text(
        "[package]\n"
        "name = \"my_lib\"\n"
        "version = \"0.1.0\"\n"
    )

    src = root / "src"
    src.mkdir()
    (src / "lib.rs").write_text("pub mod util;\n")
    (src / "util.rs").write_text("pub fn helper() {}\n")

    return root


@pytest.fixture
def java_project(tmp_path: Path) -> Path:
    """Simple Java project."""
    root = tmp_path / "java_proj"
    root.mkdir()

    src = root / "src"
    src.mkdir()

    pkg_dir = src / "com" / "example"
    pkg_dir.mkdir(parents=True)
    (pkg_dir / "Main.java").write_text(
        "package com.example;\n"
        "import com.example.util.Helper;\n"
        "public class Main {\n"
        "  public static void main(String[] args) {\n"
        "    Helper.help();\n"
        "  }\n"
        "}\n"
    )

    util_dir = src / "com" / "example" / "util"
    util_dir.mkdir(parents=True)
    (util_dir / "Helper.java").write_text(
        "package com.example.util;\n"
        "public class Helper {\n"
        "  public static void help() {}\n"
        "}\n"
    )

    return root


@pytest.fixture
def csharp_project(tmp_path: Path) -> Path:
    """Simple C# project."""
    root = tmp_path / "csharp_proj"
    root.mkdir()

    (root / "Program.cs").write_text(
        "using MyApp.Utils;\n"
        "namespace MyApp {\n"
        "  class Program {\n"
        "    static void Main() {\n"
        "      Helper.Do();\n"
        "    }\n"
        "  }\n"
        "}\n"
    )

    (root / "Utils.cs").write_text(
        "namespace MyApp.Utils {\n"
        "  public class Helper {\n"
        "    public static void Do() {}\n"
        "  }\n"
        "}\n"
    )

    return root


@pytest.fixture
def realistic_rust_project(tmp_path: Path) -> Path:
    """Realistic Rust project with nested modules and various import styles.

    Tests Rust module resolution including super::, self::, mod declarations, and
    pub mod forms. Verifies no unresolved imports in a complete module hierarchy.
    """
    root = tmp_path / "rust_realistic"
    root.mkdir()

    # Cargo.toml
    (root / "Cargo.toml").write_text(
        "[package]\n"
        "name = \"mev_scanner\"\n"
        "version = \"0.1.0\"\n"
        "[dependencies]\n"
    )

    src = root / "src"
    src.mkdir()

    # Main entry point with module declarations
    (src / "main.rs").write_text(
        "mod kernel;\n"
        "mod adapters;\n"
        "pub mod utils;\n"
        "\n"
        "use crate::kernel::pool::Pool;\n"
        "use crate::adapters::uniswap_v2::UniswapV2Adapter;\n"
        "\n"
        "fn main() {\n"
        "    let _pool = Pool::new();\n"
        "    let _adapter = UniswapV2Adapter::new();\n"
        "}\n"
    )

    # Kernel module hierarchy
    kernel = src / "kernel"
    kernel.mkdir()

    # kernel/mod.rs - module root
    (kernel / "mod.rs").write_text(
        "pub mod pool;\n"
        "pub mod types;\n"
        "pub mod graph;\n"
        "\n"
        "pub use pool::Pool;\n"
    )

    # kernel/types.rs - defines types
    (kernel / "types.rs").write_text(
        "use super::pool::PoolState;\n"
        "\n"
        "pub struct ChainId(pub u64);\n"
        "pub struct Token(pub String);\n"
    )

    # kernel/pool.rs - uses super:: to reference types
    (kernel / "pool.rs").write_text(
        "use super::types::ChainId;\n"
        "use super::graph::Graph;\n"
        "\n"
        "pub struct Pool {\n"
        "    id: u64,\n"
        "    chain: ChainId,\n"
        "}\n"
        "\n"
        "impl Pool {\n"
        "    pub fn new() -> Self {\n"
        "        Self { id: 0, chain: ChainId(1) }\n"
        "    }\n"
        "}\n"
        "\n"
        "pub struct PoolState;\n"
    )

    # kernel/graph.rs
    (kernel / "graph.rs").write_text(
        "use super::types::Token;\n"
        "\n"
        "pub struct Graph {\n"
        "    nodes: Vec<Token>,\n"
        "}\n"
    )

    # Adapters module hierarchy
    adapters = src / "adapters"
    adapters.mkdir()

    # adapters/mod.rs
    (adapters / "mod.rs").write_text(
        "pub mod uniswap_v2;\n"
        "\n"
        "use crate::kernel::types::Token;\n"
        "\n"
        "pub use uniswap_v2::UniswapV2Adapter;\n"
        "\n"
        "pub struct SomeType;\n"
    )

    # adapters/uniswap_v2.rs
    (adapters / "uniswap_v2.rs").write_text(
        "use super::SomeType;\n"
        "use crate::kernel::pool::Pool;\n"
        "\n"
        "pub struct UniswapV2Adapter;\n"
        "\n"
        "impl UniswapV2Adapter {\n"
        "    pub fn new() -> Self {\n"
        "        UniswapV2Adapter\n"
        "    }\n"
        "}\n"
    )

    # Utils module
    (src / "utils.rs").write_text(
        "pub fn helper() {\n"
        "    // utility function\n"
        "}\n"
    )

    return root


def parse_json_output(output: str) -> dict:
    """Parse JSON output from an analyzer, handling potential parse errors."""
    try:
        return json.loads(output)
    except json.JSONDecodeError as e:
        pytest.fail(f"Output is not valid JSON: {e}\nOutput: {output[:500]}")


# -- Test helpers for architecture analyzer tests --


class ManualContext:
    """Minimal test context for building graphs directly."""

    def __init__(self) -> None:
        self.files: dict = {}
        self.imports_map: dict = {}
        self.symbols_map: dict = {}
        self.meta_data: dict = {"project": "test"}

    def add_file(self, fid: str, lang: str = "python", role: str = "source") -> None:
        from drydock.core.models import SourceFile
        self.files[fid] = SourceFile(
            id=fid,
            path=Path(f"/test/{fid}"),
            lang=lang,
            role=role,
        )

    def add_import(
        self, fid: str, target: str, scope: str = "module", raw: str = ""
    ) -> None:
        from drydock.core.models import ImportRef
        if fid not in self.imports_map:
            self.imports_map[fid] = []
        self.imports_map[fid].append(
            ImportRef(raw=raw or target, scope=scope, kind="absolute")  # type: ignore
        )

    def add_symbols(self, fid: str, classes=None) -> None:
        from drydock.core.models import Symbols
        self.symbols_map[fid] = Symbols(
            classes=tuple(classes or []),
            functions=(),
            constants=(),
            types=(),
            exports=(),
        )

    def source_files(self) -> list:
        return list(self.files.values())

    def imports(self, sf) -> list:
        return self.imports_map.get(sf.id, [])

    def symbols(self, sf):
        return self.symbols_map.get(sf.id)

    def meta(self) -> dict:
        return self.meta_data


class SimpleModuleIndex:
    """Minimal module index for resolving imports in tests."""

    def __init__(self, ctx: "ManualContext") -> None:
        self.ctx = ctx

    def resolve(self, imp, from_file: str, lang: str):
        """Resolve import to file(s) or mark as external/unresolved."""
        target = imp.raw
        # Try exact match first
        if target in self.ctx.files:
            return type('Result', (), {'targets': [target], 'external': False})()  # type: ignore

        # Strip .py extension from target if present for comparison
        target_key = target
        if target.endswith('.py'):
            target_key = target[:-3]

        # Try Python-style module imports
        for fid in self.ctx.files:
            fid_key = fid[:-3] if fid.endswith('.py') else fid
            # Try exact match on normalized name
            if fid_key == target_key:
                return type('Result', (), {'targets': [fid], 'external': False})()  # type: ignore
            # Try relative imports
            if fid.replace("/", ".") == target.replace(".", "/"):
                return type('Result', (), {'targets': [fid], 'external': False})()  # type: ignore

        # Mark as external if it looks like a standard library
        if any(c in target for c in ['.', '/']):
            return type('Result', (), {'targets': [], 'external': True})()  # type: ignore
        # Otherwise unresolved
        return type('Result', (), {'targets': [], 'external': False})()  # type: ignore


class MockReporter:
    """Minimal reporter mock for analyzer testing."""

    def step(self, message: str) -> None:
        pass

    def warn(self, message: str) -> None:
        pass

    def error(self, message: str) -> None:
        pass


class MockAnalysisContext:
    """Full mock context for testing build_graph."""

    def __init__(self, ctx: "ManualContext") -> None:
        self.index = SimpleModuleIndex(ctx)
        self._ctx = ctx
        self.reporter = MockReporter()

    def source_files(self) -> list:
        return self._ctx.source_files()

    def imports(self, sf):
        return self._ctx.imports(sf)

    def symbols(self, sf):
        return self._ctx.symbols(sf)

    def meta(self) -> dict:
        return self._ctx.meta()
