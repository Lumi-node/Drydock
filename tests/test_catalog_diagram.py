"""`drydock catalog diagram` used to import a function that did not exist and
always failed with "diagram module not available"."""

from __future__ import annotations

import json

import pytest

from drydock.catalog.cli import main as catalog_main


@pytest.fixture
def ingested(tmp_path):
    project = tmp_path / "proj"
    (project / "pkg").mkdir(parents=True)
    (project / "pkg" / "__init__.py").write_text("")
    (project / "pkg" / "base.py").write_text("from abc import ABC, abstractmethod\nclass Base(ABC):\n    @abstractmethod\n    def run(self): ...\n")
    (project / "pkg" / "a.py").write_text("from pkg.base import Base\nclass A(Base):\n    pass\n")
    (project / "pkg" / "b.py").write_text("from pkg.base import Base\nclass B(Base):\n    pass\n")
    (project / "app.py").write_text("from pkg import a, b\n")
    catalog = str(tmp_path / "catalog")
    assert catalog_main(["ingest", str(project), "--catalog", catalog]) == 0
    return catalog, project


@pytest.mark.parametrize("kind,marker", [
    ("layers", "graph TD"),
    ("packages", "graph LR"),
    ("seam", "Implementers"),
])
def test_diagram_kinds_emit_mermaid_json(ingested, capsys, kind, marker):
    catalog, _ = ingested
    capsys.readouterr()
    assert catalog_main(["diagram", "proj", "--kind", kind, "--catalog", catalog]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["diagram_kind"] == kind
    assert marker in payload["mermaid"]


def test_diagram_markdown_prints_source(ingested, capsys):
    catalog, _ = ingested
    capsys.readouterr()
    assert catalog_main(["diagram", "proj", "-m", "--catalog", catalog]) == 0
    assert capsys.readouterr().out.startswith("graph TD")


def test_diagram_named_seam(ingested, capsys):
    catalog, _ = ingested
    capsys.readouterr()
    assert catalog_main(
        ["diagram", "proj", "--kind", "seam", "--seam", "pkg/base.py", "-m", "--catalog", catalog]
    ) == 0
    assert "Implementers" in capsys.readouterr().out


def test_diagram_unknown_seam_fails(ingested, capsys):
    catalog, _ = ingested
    assert catalog_main(
        ["diagram", "proj", "--kind", "seam", "--seam", "nope.py", "--catalog", catalog]
    ) == 1
    assert "no seam" in capsys.readouterr().err


def test_diagram_source_gone_fails_clearly(ingested, capsys):
    import shutil

    catalog, project = ingested
    shutil.rmtree(project)
    assert catalog_main(["diagram", "proj", "--catalog", catalog]) == 1
    assert "no longer at" in capsys.readouterr().err
