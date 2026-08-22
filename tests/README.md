# Drydock Regression Test Suite

This directory contains comprehensive regression tests for the 0.2 refactor.

## Running Tests

```bash
# Run all tests
pytest

# Run with verbose output
pytest -v

# Run a specific test file
pytest tests/test_cli.py

# Run a specific test
pytest tests/test_walker.py::TestSkipRulesComponentMatching::test_project_under_build_directory_is_analyzed

# Run slow tests (marked with @pytest.mark.slow)
pytest -m slow

# Run only fast tests (exclude slow)
pytest -m "not slow"

# Run tests requiring git
pytest -m requires_git

# With coverage
pytest --cov=drydock --cov-report=html
```

## Test Organization

### conftest.py
Shared pytest fixtures that create test project structures:

- `simple_python_project` — minimal Python package with basic imports
- `src_layout_project` — Python project with `src/` layout
- `nested_packages_project` — nested package hierarchy
- `relative_imports_project` — various relative import styles
- `syspath_shim_project` — sys.path manipulation like Drydock's own Tools/
- `isolated_file_project` — genuinely orphaned files
- `project_under_build_dir` — project under a `build/` parent directory
- `go_project` — simple Go project
- `python_privacy_project` — Python with __all__ and privacy conventions
- `rust_project` — simple Rust project
- `java_project` — simple Java project
- `csharp_project` — simple C# project

All fixtures use `tmp_path` so they're isolated and cleaned up automatically.

### test_paths.py
Tests for path identity and module resolution:

- FileId construction (POSIX paths with extensions)
- is_within boundary checks
- common_prefix for shared directories
- ModuleIndex resolution across layouts (src/, nested, sys.path shims, etc.)

**Regression tests:**
- Import resolution for nested packages
- Relative imports (`from . import sibling`) resolve to the sibling, not __init__.py
- sys.path.insert detection for flat sibling imports

### test_walker.py
Tests for the file walker and skip rules:

- Skip rules match path *components*, not substrings (projects under `build/` dir are analyzed)
- Role classification (source, test, config, docs, etc.)
- Entry point identification (main.go is, domain.go isn't)
- File metadata (size, line count, language)

**Regression tests:**
- Project with absolute path containing "build" still gets analyzed
- domain.go not treated as entry point (no substring matching)
- webapp.py not treated as entry point (no substring matching)

### test_models.py
Tests for core data models:

- FileId semantics (extension required)
- SourceFile, ImportRef, Symbols, Interface models
- Privacy filtering (underscore convention, __all__ honoring)

**Regression tests:**
- _SECRET_KEY constants excluded from interface (privacy filtering)
- __all__ declaration sets explicit public surface

### test_langs.py
Tests for language backends:

- Python (AST-based) with __all__, privacy filtering, sys.path detection
- Go, Rust, Java, C# (regex-based)
- Privacy filtering for each language
- Relative import symbol reporting

**Regression tests:**
- `from . import sibling` reports symbols=['sibling'] for correct resolution
- _SECRET_KEY constants are private
- Java and C# backends work (they were missing entirely pre-0.2)
- Each language backend implements the protocol

### test_analyzers.py
Tests for all analyzers:

- Boundaries: cluster detection, bridge files, orphans
- Codemap: file inventory and metadata
- Dependencies: import graph and resolution
- Interfaces: public surface extraction
- Structure, Platforms, Context, Git analyzers

**Regression tests:**
- Orphan detection: all orphans have extensions, no overlap with clusters
- No false orphans (not every file reported as orphan)
- Byte-deterministic output (sets iterate in order, not random)
- Budget flag trims output and records if trimming occurred

### test_cli.py
Tests for CLI interface:

- Uniform flag vocabulary (--markdown, --compact, --quiet, --no-tests, --max-files, -o)
- No --json flag (markdown is default output)
- Exit codes (0 for success, 2 for usage error)
- JSON output purity (progress on stderr, JSON on stdout)
- Markdown rendering of all sections

**Regression tests:**
- Every analyzer accepts the same flags
- No analyzer has a --markdown flag it doesn't read
- Exit code 0 on success, 2 on missing path
- stdout is valid JSON (no progress interleaved)

### test_plugin_api.py
Tests for plugin registration system:

- Analyzer and language registration via entry points
- Plugin implements contract (name, summary, description, options, run, to_markdown)
- Error handling (bad plugins don't crash the whole system)

**Tests the contract:**
- Dummy analyzer can be registered and used
- Dummy language parser can be registered and used
- available() includes all built-in analyzers
- support_matrix() includes all languages
- Options drive both CLI and MCP signatures

## Test Markers

- `@pytest.mark.slow` — tests that walk large trees or take > 1 second
- `@pytest.mark.requires_git` — tests that need git installed and initialized

## Regression Test Coverage

Each test corresponds to a verified bug in the shipped code:

1. **Orphans** — old code compared extensionless keys against real paths
2. **Import resolution** — only worked for packages at project root
3. **Skip rules** — used substring matching instead of component matching
4. **Entry points** — used endswith() instead of exact name
5. **Privacy filtering** — constants bypassed the privacy check
6. **Determinism** — iterated sets (undefined order)
7. **stdout purity** — progress interleaved with JSON output
8. **CLI vocabulary** — analyzers split 4/4 on conventions
9. **Exit codes** — always exited 0, even on error
10. **Budget trimming** — flag was accepted and silently ignored
11. **Markdown sections** — interfaces section silently dropped
12. **Language backends** — Java and C# marked "Partial" but didn't exist
13. **Plugin API** — no stable contract for third-party plugins
14. **Legacy shims** — documented commands must not break

## Writing New Tests

When adding tests:

1. Use fixtures from conftest.py rather than creating new projects
2. One clear assertion per behavior, with a message explaining the bug
3. Reference the bug in the docstring
4. Use `tmp_path` for any file creation during test
5. Mark slow tests with `@pytest.mark.slow`
6. Mark git-requiring tests with `@pytest.mark.requires_git`

Example:

```python
def test_my_regression(self, simple_python_project: Path) -> None:
    """Bug 42: Something specific was broken.
    
    This test verifies that orphans include file extensions and don't overlap
    with clustered files.
    """
    ctx = AnalysisContext(simple_python_project)
    boundaries = available()["boundaries"]
    result = boundaries.run(ctx)
    
    orphans = set(result.get("orphans", []))
    assert all(o.endswith(".py") for o in orphans), \
        "All orphans must have file extension"
```

## Debugging

- Use `pytest -vv` for verbose output with full diff
- Use `pytest -s` to see print() output (not captured)
- Use `pytest --pdb` to drop into debugger on failure
- Use `pytest -k test_name` to run just matching tests
