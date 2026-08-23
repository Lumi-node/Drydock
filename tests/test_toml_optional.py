"""TOML is optional, and every analyzer that reads it must survive its absence.

Python gained `tomllib` in 3.11. Drydock supports 3.10 with no required
dependencies, so on 3.10 there may be no TOML parser at all.

This was a real, shipped crash: `drydock codemap` died with
`ModuleNotFoundError: No module named 'tomli'` on a clean python:3.10-slim,
because the guarded import was duplicated at several call sites and one of
them wrapped it in `except (OSError, ValueError)` -- which does not catch
`ModuleNotFoundError`. CI never saw it because CI installs the `dev` extra,
which pulls in `tomli`.

These tests run the analyzers with the TOML reader forced to None, which is
what a bare 3.10 looks like from inside the process.
"""

from __future__ import annotations

import sys

import pytest

from drydock.core import toml as toml_mod
from drydock.core.registry import AnalysisContext
from drydock.analyzers.codemap import CodemapAnalyzer
from drydock.analyzers.dependencies import DependenciesAnalyzer
from drydock.analyzers.platforms import PlatformsAnalyzer


class _BlockTomlImports:
    """Meta-path hook that makes every TOML module unimportable.

    Patching the helper's cached `_READER` is not enough: it only simulates
    absence for code that goes through the helper, so the original crash --
    which came from a direct `import tomli` at the call site -- would still
    pass. Blocking at the import system reproduces a bare 3.10 for *any* code
    path, which is the only version of this fixture that can catch a
    regression back to a local guarded import.
    """

    BLOCKED = ("tomllib", "tomli")

    def find_module(self, fullname, path=None):  # pragma: no cover - legacy API
        return None

    def find_spec(self, fullname, path=None, target=None):
        if fullname in self.BLOCKED:
            raise ModuleNotFoundError(f"No module named {fullname!r}", name=fullname)
        return None


@pytest.fixture
def no_toml_reader(monkeypatch):
    """Make the environment look like 3.10 without the `tomli` backport."""
    for name in _BlockTomlImports.BLOCKED:
        monkeypatch.delitem(sys.modules, name, raising=False)
    monkeypatch.setattr(sys, "meta_path", [_BlockTomlImports(), *sys.meta_path])

    # Drop the helper's memoised reader so it re-resolves under the block.
    monkeypatch.setattr(toml_mod, "_READER", None)
    monkeypatch.setattr(toml_mod, "_CHECKED", False)

    with pytest.raises(ModuleNotFoundError):
        import tomllib  # noqa: F401
    with pytest.raises(ModuleNotFoundError):
        import tomli  # noqa: F401
    assert toml_mod.toml_available() is False


@pytest.fixture
def toml_project(tmp_path):
    """A project whose only interesting metadata lives in TOML files."""
    (tmp_path / "pyproject.toml").write_text(
        '[project]\n'
        'name = "widget"\n'
        'requires-python = ">=3.10"\n'
        'dependencies = ["requests>=2.0", "click"]\n'
        '\n'
        '[project.scripts]\n'
        'widget = "widget.cli:main"\n'
    )
    (tmp_path / "widget").mkdir()
    (tmp_path / "widget" / "__init__.py").write_text("")
    (tmp_path / "widget" / "cli.py").write_text(
        "import requests\n\n\ndef main() -> None:\n    print(requests)\n"
    )
    return tmp_path


ANALYZERS = [CodemapAnalyzer, DependenciesAnalyzer, PlatformsAnalyzer]


@pytest.mark.parametrize("cls", ANALYZERS, ids=lambda c: c.name)
def test_analyzer_runs_without_a_toml_reader(cls, toml_project, no_toml_reader):
    """The shipped 3.10 crash: this raised ModuleNotFoundError for codemap."""
    result = cls().run(AnalysisContext(root=toml_project))

    assert isinstance(result, dict)
    assert "summary" in result, f"{cls.name} produced no summary"


@pytest.mark.parametrize("cls", ANALYZERS, ids=lambda c: c.name)
def test_analyzer_uses_toml_when_a_reader_exists(cls, toml_project):
    """Guard against 'fixing' the crash by never reading TOML at all.

    Each analyzer must extract something from pyproject.toml that it cannot
    get any other way, so a regression to a no-op is visible here.
    """
    if not toml_mod.toml_available():  # pragma: no cover - 3.10 without tomli
        pytest.skip("no TOML reader in this environment")

    result = cls().run(AnalysisContext(root=toml_project))
    blob = repr(result)

    # Each of these facts exists ONLY inside pyproject.toml.
    expected = {
        "codemap": "widget.cli:main",   # [project.scripts]
        "dependencies": "requests",     # [project] dependencies
        "platforms": ">=3.10",          # project.requires-python
    }[cls.name]
    assert expected in blob, f"{cls.name} did not read {expected!r} from pyproject.toml"


def test_absent_reader_degrades_rather_than_erroring(toml_project, no_toml_reader):
    """Without a reader the TOML-only facts are simply missing, not faked."""
    result = CodemapAnalyzer().run(AnalysisContext(root=toml_project))
    assert "widget.cli:main" not in repr(result)


def test_load_toml_never_raises(tmp_path):
    """Malformed, missing and non-mapping input all return None."""
    bad = tmp_path / "bad.toml"
    bad.write_text("this is = = not toml")
    assert toml_mod.load_toml(bad) is None
    assert toml_mod.load_toml(tmp_path / "absent.toml") is None
    assert toml_mod.load_toml(tmp_path) is None  # a directory
    assert toml_mod.loads_toml("also = = broken") is None
    assert toml_mod.loads_toml("") == {}
