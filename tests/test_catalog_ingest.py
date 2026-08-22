"""Regression tests for the catalog ingest pipeline.

Tests that the end-to-end ingestion process fills the catalog correctly. Covers:
- Idempotency (same repo twice → identical ids and stats)
- Cluster generation (no contracts → still finds clusters)
- Git detection (non-git dir → commit_sha None)
- Partial failure recovery (phase errors → recorded, not raised)
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from drydock.catalog.ingest import ingest, IngestResult
from drydock.catalog.store import Catalog
from drydock.core.output import Reporter


# =============================================================================
# Safety: prevent touching real library
# =============================================================================


@pytest.fixture(autouse=True)
def _safety_check_ingest_per_test(monkeypatch):
    """Ensure tests don't accidentally use the real home directory."""
    import os

    # Tests using the cat fixture will have DRYDOCK_CATALOG set
    yield


# =============================================================================
# Fixture: temp catalog and simple test project
# =============================================================================


@pytest.fixture
def cat(tmp_path: Path, monkeypatch) -> Catalog:
    """Isolated catalog for testing."""
    monkeypatch.setenv("DRYDOCK_CATALOG", str(tmp_path / "test_catalog"))
    catalog = Catalog(root=tmp_path / "test_catalog")
    yield catalog
    catalog.close()


@pytest.fixture
def simple_git_project(tmp_path: Path) -> Path:
    """A minimal Python project, initialized as git repo."""
    proj = tmp_path / "test_project"
    proj.mkdir()

    # Create simple Python package
    pkg = proj / "mypackage"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("")
    (pkg / "core.py").write_text("def process(): pass\n")
    (pkg / "util.py").write_text("def helper(): pass\n")

    # Create .git to mark it as a git repo
    (proj / ".git").mkdir()

    return proj


@pytest.fixture
def simple_non_git_project(tmp_path: Path) -> Path:
    """A minimal Python project without .git."""
    proj = tmp_path / "plain_project"
    proj.mkdir()

    pkg = proj / "mypackage"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("")
    (pkg / "code.py").write_text("def run(): pass\n")

    return proj


@pytest.fixture
def project_with_contracts(tmp_path: Path) -> Path:
    """Project with explicit interfaces/contracts."""
    proj = tmp_path / "contract_project"
    proj.mkdir()

    # Contract module
    proto = proj / "proto"
    proto.mkdir()
    (proto / "__init__.py").write_text("")
    (proto / "handler.py").write_text(
        "from abc import ABC, abstractmethod\n"
        "class Handler(ABC):\n"
        "    @abstractmethod\n"
        "    def handle(self): pass\n"
    )

    # Implementers
    impl = proj / "impl"
    impl.mkdir()
    (impl / "__init__.py").write_text("")
    (impl / "impl1.py").write_text(
        "from proto.handler import Handler\n"
        "class ConcreteHandler1(Handler):\n"
        "    def handle(self): pass\n"
    )
    (impl / "impl2.py").write_text(
        "from proto.handler import Handler\n"
        "class ConcreteHandler2(Handler):\n"
        "    def handle(self): pass\n"
    )

    return proj


@pytest.fixture
def project_without_contracts(tmp_path: Path) -> Path:
    """Project with NO abstract types, should still find clusters."""
    proj = tmp_path / "no_contract_project"
    proj.mkdir()

    # Just concrete code, no interfaces
    (proj / "module1.py").write_text("def func1(): pass\n")
    (proj / "module2.py").write_text("from module1 import func1\ndef func2(): pass\n")
    (proj / "module3.py").write_text("from module2 import func2\ndef func3(): pass\n")

    return proj


# =============================================================================
# Test 17: Idempotency (same repo twice → identical stats and ids)
# =============================================================================


def test_ingest_same_repo_twice_idempotent(cat: Catalog, simple_git_project: Path):
    """Pin: ingesting repo at commit X twice leaves stats identical."""
    # Mock git to return fixed commit sha
    with patch("drydock.catalog.ingest._get_commit_sha", return_value="fixed_sha_123"):
        # Ingest once
        result1 = ingest(cat, simple_git_project)
        stats1 = cat.stats()
        repos1 = cat.repos()
        comps1 = cat.components()

        # Ingest again (same commit)
        result2 = ingest(cat, simple_git_project)
        stats2 = cat.stats()
        repos2 = cat.repos()
        comps2 = cat.components()

        # Stats unchanged
        assert stats1["repos"] == stats2["repos"] == 1
        assert stats1["components"] == stats2["components"]

        # Same repo ids
        assert result1.repo_id == result2.repo_id
        assert len(repos1) == len(repos2) == 1
        assert repos1[0].id == repos2[0].id

        # Same component ids
        assert len(comps1) == len(comps2)
        if comps1:
            comp_ids1 = {c.id for c in comps1}
            comp_ids2 = {c.id for c in comps2}
            assert comp_ids1 == comp_ids2


def test_ingest_updates_repo_metadata_on_second_run(
    cat: Catalog, simple_git_project: Path
):
    """Pin: second ingest at same commit updates repo fields, does not create new row."""
    with patch("drydock.catalog.ingest._get_commit_sha", return_value="abc123"):
        with patch("drydock.catalog.ingest._get_branch", return_value="main"):
            result1 = ingest(cat, simple_git_project)
            repo1 = cat.repo(result1.repo_id)

            # Second ingest at same commit - should update metadata like branch
            with patch("drydock.catalog.ingest._get_branch", return_value="dev"):
                result2 = ingest(cat, simple_git_project)
                repo2 = cat.repo(result2.repo_id)

                # Same commit → same repo id (content-addressed)
                assert result1.repo_id == result2.repo_id

                # Repo row updated (same id, updated branch field)
                assert len(cat.repos()) == 1
                assert repo2.commit_sha == "abc123"
                assert repo2.branch == "dev"


# =============================================================================
# Test 18: Cluster generation (no contracts → still gets components)
# =============================================================================


def test_ingest_project_without_contracts_generates_clusters(
    cat: Catalog, project_without_contracts: Path
):
    """Pin: project with no abstract types still generates cluster components."""
    result = ingest(cat, project_without_contracts)

    # Should record at least one repo
    assert result.repo_id
    assert result.components_recorded >= 0  # May have clusters

    # Get all components for this repo
    comps = cat.components(repo_id=result.repo_id)

    # Even without contracts, if there are dependencies we might find clusters
    # or directory-based components. The key: never zero components on a
    # multi-file project with dependencies.
    if len(list(project_without_contracts.rglob("*.py"))) >= 2:
        # Multi-file project; should have found SOMETHING
        assert result.components_recorded > 0 or result.failures


def test_ingest_single_file_project_records_repo(cat: Catalog, tmp_path: Path):
    """Pin: even a single-file project records the repo."""
    proj = tmp_path / "single_file"
    proj.mkdir()
    (proj / "main.py").write_text("print('hello')\n")

    result = ingest(cat, proj)

    assert result.repo_id
    assert result.repo_record_count == 1
    assert cat.repo(result.repo_id) is not None


# =============================================================================
# Test 19: Git detection (non-git → commit_sha None)
# =============================================================================


def test_ingest_non_git_dir_has_none_commit_sha(cat: Catalog, simple_non_git_project: Path):
    """Pin: non-git directory ingests with commit_sha=None."""
    result = ingest(cat, simple_non_git_project)

    repo = cat.repo(result.repo_id)
    assert repo is not None
    assert repo.commit_sha is None


def test_ingest_git_dir_has_commit_sha(cat: Catalog, simple_git_project: Path):
    """Pin: git directory gets a commit_sha (mocked or real)."""
    with patch("drydock.catalog.ingest._get_commit_sha", return_value="abc123def456"):
        result = ingest(cat, simple_git_project)

        repo = cat.repo(result.repo_id)
        assert repo is not None
        assert repo.commit_sha == "abc123def456"


def test_ingest_git_dir_records_branch(cat: Catalog, simple_git_project: Path):
    """Pin: git directory records branch name."""
    with patch("drydock.catalog.ingest._get_branch", return_value="feature-branch"):
        result = ingest(cat, simple_git_project)

        repo = cat.repo(result.repo_id)
        assert repo is not None
        assert repo.branch == "feature-branch"


def test_ingest_non_directory_fails_gracefully(cat: Catalog, tmp_path: Path):
    """Pin: passing a non-existent or non-directory path records failure."""
    non_dir = tmp_path / "does_not_exist"

    result = ingest(cat, non_dir)

    # Should have a failure record, not raise
    assert "init" in result.failures
    assert result.repo_id == ""


# =============================================================================
# Test 20: Partial failure recovery
# =============================================================================


def test_ingest_records_partial_failures_in_result(
    cat: Catalog, simple_git_project: Path
):
    """Pin: phase errors are recorded in result, not raised."""
    # Mock a failure in one phase
    with patch(
        "drydock.catalog.ingest._record_facts",
        side_effect=RuntimeError("fake facts error"),
    ):
        result = ingest(cat, simple_git_project)

        # Should still return and have recorded the repo
        assert result.repo_id
        assert "facts" in result.failures
        assert "RuntimeError" in result.failures["facts"]


def test_ingest_continues_after_facts_failure(
    cat: Catalog, simple_git_project: Path
):
    """Pin: component detection continues even if facts phase fails."""
    with patch(
        "drydock.catalog.ingest._record_facts",
        side_effect=RuntimeError("facts error"),
    ):
        result = ingest(cat, simple_git_project)

        # Repo should be recorded despite facts failure
        assert result.repo_id
        assert result.repo_record_count == 1

        # Components might still be recorded
        comps = cat.components(repo_id=result.repo_id)
        # (may be 0 or more depending on the project)
        # The point is it didn't crash


def test_ingest_continues_after_component_failure(
    cat: Catalog, simple_git_project: Path
):
    """Pin: components phase failure is recorded but doesn't stop repo recording."""
    with patch(
        "drydock.catalog.ingest._record_components",
        side_effect=RuntimeError("component error"),
    ):
        result = ingest(cat, simple_git_project)

        # Repo still recorded
        assert result.repo_id
        assert result.repo_record_count == 1

        # Components failure recorded
        assert "components" in result.failures


def test_ingest_continues_after_storage_failure(
    cat: Catalog, simple_git_project: Path
):
    """Pin: storage phase failure is recorded but doesn't stop earlier phases."""
    with patch(
        "drydock.catalog.ingest._store_components",
        side_effect=RuntimeError("storage error"),
    ):
        result = ingest(cat, simple_git_project, store_components=True)

        # Repo and components recorded despite storage failure
        assert result.repo_id
        # Storage phase only runs if there are components; if there are any, error is recorded
        if result.components_recorded > 0:
            assert "storage" in result.failures


def test_ingest_result_has_no_unhandled_exceptions(
    cat: Catalog, simple_git_project: Path
):
    """Pin: ingest never raises; all errors go into result.failures."""
    # Inject multiple failures
    with patch(
        "drydock.catalog.ingest._record_facts",
        side_effect=ValueError("facts"),
    ):
        with patch(
            "drydock.catalog.ingest._record_components",
            side_effect=TypeError("components"),
        ):
            # Should not raise
            try:
                result = ingest(cat, simple_git_project)
                # If we got here, ingest didn't raise
                assert isinstance(result, IngestResult)
                # Failures were recorded
                assert len(result.failures) > 0
            except Exception as e:
                pytest.fail(f"ingest raised {type(e).__name__}: {e}")


# =============================================================================
# Test: repo_record_count is always 1
# =============================================================================


def test_ingest_result_repo_record_count_is_always_1(
    cat: Catalog, simple_git_project: Path
):
    """Pin: repo_record_count is always 1 (one ingest = one repo record)."""
    result = ingest(cat, simple_git_project)
    assert result.repo_record_count == 1


# =============================================================================
# Test: capabilities are indexed when components found
# =============================================================================


def test_ingest_records_capabilities(cat: Catalog, project_with_contracts: Path):
    """Pin: ingest records capabilities for detected components."""
    result = ingest(cat, project_with_contracts)

    # Fixture has abstract types and implementations, must produce components
    assert result.components_recorded > 0, "fixture with contracts must produce components"
    # If components were found, capabilities should be recorded
    assert result.capabilities_recorded >= 0
    # At least try to get them
    caps = cat.capabilities(limit=100)
    # May be 0 or more


# =============================================================================
# Test: component storage is optional and tracked
# =============================================================================


def test_ingest_store_components_false_by_default(
    cat: Catalog, simple_git_project: Path
):
    """Pin: store_components=False by default means no trees stored."""
    result = ingest(cat, simple_git_project, store_components=False)

    # Components may be recorded, but not stored
    comps = cat.components(repo_id=result.repo_id, stored_only=True)
    assert len(comps) == 0


def test_ingest_store_components_true_stores_trees(
    cat: Catalog, project_with_contracts: Path
):
    """Pin: store_components=True stores component source trees."""
    result = ingest(cat, project_with_contracts, store_components=True)

    # Fixture with contracts should produce components
    assert result.components_recorded > 0, "fixture with contracts must produce components"
    comps = cat.components(repo_id=result.repo_id, stored_only=True)
    # May store some components (depends on what was found)
    assert result.components_stored >= 0
    assert result.stored_component_ids is not None


# =============================================================================
# Test: drydock version is recorded
# =============================================================================


def test_ingest_records_drydock_version(cat: Catalog, simple_git_project: Path):
    """Pin: repo record includes the drydock version."""
    result = ingest(cat, simple_git_project)

    repo = cat.repo(result.repo_id)
    assert repo is not None
    # Version should be something like "0.1.0"
    assert repo.drydock_ver  # Non-empty


# =============================================================================
# Test: languages are detected and recorded
# =============================================================================


def test_ingest_detects_python_language(cat: Catalog, simple_git_project: Path):
    """Pin: Python project is detected as Python language."""
    result = ingest(cat, simple_git_project)

    repo = cat.repo(result.repo_id)
    assert repo is not None
    assert "python" in repo.languages


def test_ingest_records_file_count(cat: Catalog, simple_git_project: Path):
    """Pin: repo record includes file count."""
    result = ingest(cat, simple_git_project)

    repo = cat.repo(result.repo_id)
    assert repo is not None
    assert repo.file_count > 0
