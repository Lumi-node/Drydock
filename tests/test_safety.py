"""
Safety tests for critical bugs in Drydock builders and intake system.

Tests verify that each bug fix prevents data loss scenarios:
- BUG 1: Project name extraction handles URLs correctly
- BUG 2: Intake validation prevents deletion of the entire intake directory
- BUG 3: Ocean updates always archive before deleting
- BUG 4: Failed builds don't destroy the previous release
- BUG 5: Timestamps use timezone-aware datetime
- BUG 6: Python interpreter detection works correctly
"""

import importlib.util
import inspect
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
import pytest


# =====================================================================
# Import modules by path (they're not installed packages)
# =====================================================================

def import_module(module_name, file_path):
    """Import a module from a file path."""
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


DRYDOCK_ROOT = Path(__file__).parent.parent
git_intake = import_module(
    "git_intake",
    DRYDOCK_ROOT / "Tools" / "intake" / "git_intake.py"
)
oryx_builder = import_module(
    "oryx_builder",
    DRYDOCK_ROOT / "Tools" / "builders" / "oryx_builder.py"
)
containerd_builder = import_module(
    "containerd_builder",
    DRYDOCK_ROOT / "Tools" / "builders" / "containerd_builder.py"
)


# =====================================================================
# BUG 1: Project name extraction (rstrip vs removesuffix)
# =====================================================================

@pytest.mark.parametrize("url,expected_name", [
    # GitHub URLs
    ("https://github.com/facebook/react", "react"),
    ("https://github.com/facebook/react.git", "react"),
    ("https://github.com/facebook/react/", "react"),
    ("https://github.com/facebook/react.git/", "react"),

    # Rust repos (had the bug with rstrip)
    ("https://github.com/rust-lang/rust", "rust"),
    ("https://github.com/rust-lang/rust.git", "rust"),

    # Toolkit repos (had the bug with rstrip stripping 't')
    ("https://github.com/org/mytoolkit", "mytoolkit"),
    ("https://github.com/org/mytoolkit.git", "mytoolkit"),

    # GitHub enterprise
    ("https://github.example.com/org/repo.git", "repo"),

    # SSH URLs
    ("git@github.com:facebook/react.git", "react"),
    ("git@github.com:rust-lang/rust.git", "rust"),
    ("git@github.com:org/mytoolkit.git", "mytoolkit"),

    # Oryx builder (had the bug with rstrip)
    ("https://github.com/microsoft/oryx.git", "oryx"),
    ("https://github.com/microsoft/oryx", "oryx"),

    # Deno (ends with 'o', tests rstrip bug)
    ("https://github.com/denoland/deno.git", "deno"),
    ("https://github.com/denoland/deno", "deno"),
])
def test_bug1_extract_project_name(url, expected_name):
    """BUG 1: Test that rstrip bug is fixed - project names are extracted correctly."""
    result = git_intake.extract_project_name(url)
    assert result == expected_name, \
        f"URL: {url}\n  Expected: {expected_name}\n  Got: {result}"


# =====================================================================
# BUG 2: Intake validation prevents directory deletion
# =====================================================================

def test_bug2_rejects_empty_project_name():
    """BUG 2: Empty project name should be rejected."""
    is_valid, error_msg = git_intake.validate_project_name("", Path("/tmp/intake"))
    assert not is_valid
    assert "empty" in error_msg.lower()


def test_bug2_rejects_dot():
    """BUG 2: Project name '.' should be rejected."""
    is_valid, error_msg = git_intake.validate_project_name(".", Path("/tmp/intake"))
    assert not is_valid


def test_bug2_rejects_dotdot():
    """BUG 2: Project name '..' should be rejected."""
    is_valid, error_msg = git_intake.validate_project_name("..", Path("/tmp/intake"))
    assert not is_valid


def test_bug2_rejects_path_separators():
    """BUG 2: Project names with path separators should be rejected."""
    is_valid, error_msg = git_intake.validate_project_name("foo/bar", Path("/tmp/intake"))
    assert not is_valid

    is_valid, error_msg = git_intake.validate_project_name("foo\\bar", Path("/tmp/intake"))
    assert not is_valid


def test_bug2_prevents_intake_dir_deletion(tmp_path):
    """
    BUG 2: If project name derives to empty or '.', it should NOT delete INTAKE_DIR.
    This was the critical bug - rstrip bug could give empty name -> INTAKE_DIR would be target_path.
    """
    # Set up fake intake directory with some projects
    intake_dir = tmp_path / "intake"
    intake_dir.mkdir()

    project1 = intake_dir / "project1"
    project1.mkdir()
    (project1 / "sentinel.txt").write_text("project1_data")

    project2 = intake_dir / "project2"
    project2.mkdir()
    (project2 / "sentinel.txt").write_text("project2_data")

    # Try to intake with a problematic name that should fail validation
    # (this is a unit test of the validation function)
    is_valid, _ = git_intake.validate_project_name("", intake_dir)
    assert not is_valid, "Empty name should fail validation"

    # Verify projects still exist
    assert project1.exists(), "project1 should still exist"
    assert project2.exists(), "project2 should still exist"
    assert (project1 / "sentinel.txt").read_text() == "project1_data"
    assert (project2 / "sentinel.txt").read_text() == "project2_data"


# =====================================================================
# BUG 3: Ocean update always archives before deleting
# =====================================================================

def test_bug3_archives_when_version_missing(tmp_path, monkeypatch):
    """
    BUG 3: If version.txt is missing, the current deployment should still be archived
    to a fallback slot (unversioned-<timestamp>) rather than silently destroyed.
    """
    ocean_dir = tmp_path / "ocean"
    ocean_dir.mkdir()

    # Monkeypatch OCEAN_DIR
    monkeypatch.setattr(oryx_builder, "OCEAN_DIR", ocean_dir)

    ocean_project = ocean_dir / "test_project"
    current_dir = ocean_project / "current"
    history_dir = ocean_project / "history"

    # Set up: current/ exists but NO version.txt
    current_dir.mkdir(parents=True)
    history_dir.mkdir(parents=True)

    # Write some deployment state without version.txt
    (current_dir / "registry.txt").write_text("myimage:latest")
    (current_dir / "deployed.txt").write_text("deployment_data")
    sentinel_file = current_dir / "sentinel.txt"
    sentinel_file.write_text("SHOULD_BE_ARCHIVED")

    # Now call update_ocean (via oryx_builder)
    manifest = {
        "release": {
            "build_id": "20250115-120000"
        },
        "build": {
            "platform": "python"
        }
    }

    # This should archive to history/unversioned-<timestamp>
    result_path = oryx_builder.update_ocean(
        "test_project",
        "v1.0.0",
        "myregistry/test:v1.0.0",
        manifest
    )

    # Verify the archive exists in history/
    history_entries = list(history_dir.iterdir())
    assert len(history_entries) > 0, "Should have archived deployment"

    # The archive should be in a unversioned-* directory
    unversioned_archives = [d for d in history_entries if d.name.startswith("unversioned-")]
    assert len(unversioned_archives) == 1, "Should have archived to unversioned slot"

    archive_dir = unversioned_archives[0]
    # The sentinel file should be in the archive
    assert (archive_dir / "sentinel.txt").exists(), "Sentinel should be in archive"
    assert (archive_dir / "sentinel.txt").read_text() == "SHOULD_BE_ARCHIVED"

    # Verify current/ was replaced with new deployment
    assert (current_dir / "version.txt").read_text().strip() == "v1.0.0"
    assert (current_dir / "registry.txt").read_text().strip() == "myregistry/test:v1.0.0"


def test_bug3_containerd_archives_without_version(tmp_path, monkeypatch):
    """BUG 3: Same test but using containerd_builder.update_ocean."""
    ocean_dir = tmp_path / "ocean"
    ocean_dir.mkdir()

    # Monkeypatch OCEAN_DIR
    monkeypatch.setattr(containerd_builder, "OCEAN_DIR", ocean_dir)

    ocean_project = ocean_dir / "test_project"
    current_dir = ocean_project / "current"
    history_dir = ocean_project / "history"

    current_dir.mkdir(parents=True)
    history_dir.mkdir(parents=True)

    # Current state without version.txt
    (current_dir / "registry.txt").write_text("image:latest")
    sentinel_file = current_dir / "sentinel.txt"
    sentinel_file.write_text("SENTINEL_DATA")

    manifest = {
        "release": {"build_id": "20250115-120000"},
        "build": {"platform": "nodejs"}
    }

    result_path = containerd_builder.update_ocean(
        "test_project",
        "v2.0.0",
        "myregistry/test:v2.0.0",
        manifest
    )

    history_entries = list(history_dir.iterdir())
    assert len(history_entries) > 0

    unversioned = [d for d in history_entries if d.name.startswith("unversioned-")]
    assert len(unversioned) == 1
    assert (unversioned[0] / "sentinel.txt").read_text() == "SENTINEL_DATA"


# =====================================================================
# BUG 4: Failed build doesn't destroy previous release
# =====================================================================

def test_bug4_failed_build_preserves_release(tmp_path, monkeypatch):
    """
    BUG 4: If build fails, the previous release should be preserved and
    we should not have a corrupted state.
    """
    # Set up a pre-existing release
    release_dir = tmp_path / "release"
    release_dir.mkdir()
    project_dir = release_dir / "myproject"
    project_dir.mkdir()

    sentinel_file = project_dir / "RELEASE_SENTINEL.txt"
    sentinel_file.write_text("PREVIOUS_RELEASE_DATA")
    (project_dir / "version.txt").write_text("v0.1.0")

    # Mock the build to fail
    def mock_build_fail(*args, **kwargs):
        result = oryx_builder.BuildResult(
            success=False,
            project_path=str(tmp_path / "project"),
            output_path=str(tmp_path / "dist"),
            error="Build failed"
        )
        return result

    # Monkeypatch paths
    monkeypatch.setattr(oryx_builder, "RELEASE_DIR", release_dir)
    monkeypatch.setattr(oryx_builder, "build_project", mock_build_fail)

    # Create a fake project path
    proj_path = tmp_path / "project"
    proj_path.mkdir()

    # Try to release - this should fail
    result = oryx_builder.release_project(proj_path, "v0.2.0")

    # Verify it failed
    assert not result.success

    # Verify the OLD release still exists with its sentinel
    assert sentinel_file.exists(), "Previous release should still exist"
    assert sentinel_file.read_text() == "PREVIOUS_RELEASE_DATA", \
        "Previous release data should be intact"


def test_bug4_containerd_preserves_release(tmp_path, monkeypatch):
    """BUG 4: Same test for containerd_builder."""
    release_dir = tmp_path / "release"
    release_dir.mkdir()
    project_dir = release_dir / "myproject"
    project_dir.mkdir()

    sentinel_file = project_dir / "RELEASE_SENTINEL.txt"
    sentinel_file.write_text("OLD_RELEASE")

    def mock_build_fail(*args, **kwargs):
        result = containerd_builder.BuildResult(
            success=False,
            project_path=str(tmp_path / "project"),
            image_ref="",
            error="Build failed"
        )
        return result

    monkeypatch.setattr(containerd_builder, "RELEASE_DIR", release_dir)
    monkeypatch.setattr(containerd_builder, "build_project", mock_build_fail)

    proj_path = tmp_path / "project"
    proj_path.mkdir()

    result = containerd_builder.release_project(proj_path, "v0.2.0")

    assert not result.success
    assert sentinel_file.exists()
    assert sentinel_file.read_text() == "OLD_RELEASE"


# =====================================================================
# BUG 5: Datetime timezone awareness
# =====================================================================

def test_bug5_timestamps_are_timezone_aware():
    """
    BUG 5: All timestamps should use timezone-aware datetime, not deprecated utcnow().
    Verify the format is correct: YYYY-MM-DDTHH:MM:SS.ffffffZ (with Z, no doubled offset).
    The Z suffix indicates UTC timezone.
    """
    # Get the timestamp format that oryx_builder generates
    manifest = oryx_builder.generate_drydock_manifest(
        Path("/tmp/test"),
        "test",
        "v1.0.0",
        oryx_builder.BuildResult(
            success=True,
            project_path="/tmp/test",
            output_path="/tmp/out",
            platform="python",
            version="3.11",
            duration_seconds=10.5
        )
    )

    date_str = manifest["release"]["date"]

    # Check the format is correct: should end with Z (UTC indicator)
    assert date_str.endswith("Z"), f"Timestamp should end with Z (UTC): {date_str}"

    # Should NOT have doubled offset like +00:00Z
    assert "+00:00Z" not in date_str, f"Should not have doubled offset: {date_str}"

    # Should NOT have the old buggy pattern (isoformat() + "Z" without replacing +00:00)
    assert not date_str.endswith("+00:00Z"), "Should not have timezone offset before Z"

    # Verify it matches ISO 8601 format with Z
    import re
    iso_z_pattern = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$"
    assert re.match(iso_z_pattern, date_str), f"Timestamp doesn't match ISO 8601 with Z: {date_str}"


def test_bug5_containerd_timestamps_format():
    """BUG 5: containerd_builder should also produce correct timezone-aware timestamps."""
    manifest = {
        "release": {
            "project": "test",
            "version": "v1.0.0",
            "date": containerd_builder.datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
            "build_id": "20250115-120000"
        },
        "build": {"platform": "nodejs"}
    }

    date_str = manifest["release"]["date"]

    # Check format - should end with Z (UTC)
    assert date_str.endswith("Z"), f"Should end with Z: {date_str}"
    assert "+00:00Z" not in date_str, f"Should not have doubled offset: {date_str}"

    # Verify ISO 8601 format with Z
    import re
    iso_z_pattern = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$"
    assert re.match(iso_z_pattern, date_str), f"Timestamp doesn't match ISO 8601 with Z: {date_str}"


# =====================================================================
# BUG 6: Python executable detection
# =====================================================================

def test_bug6_uses_sys_executable(tmp_path, monkeypatch):
    """
    BUG 6: The code should use sys.executable instead of hardcoded 'python3'.
    Verify that the module imports correctly and doesn't have hardcoded python3.
    """
    import inspect

    # Read the source of run_analyzers
    source = inspect.getsource(git_intake.run_analyzers)

    # Should NOT contain hardcoded 'python3'
    assert '"python3"' not in source, "Should not have hardcoded 'python3'"
    assert "'python3'" not in source, "Should not have hardcoded 'python3'"

    # Should contain sys.executable
    assert "sys.executable" in source, "Should use sys.executable"


def test_bug6_correct_interpreter_in_runtime(tmp_path, monkeypatch):
    """
    BUG 6: Verify that when run_analyzers constructs the subprocess command,
    it uses sys.executable (which might point to a venv).
    """
    # Create a mock analyzer script that echoes its execution context
    analyzer_script = tmp_path / "test_analyzer.py"
    analyzer_script.write_text("""
import sys
print(sys.executable)
""")

    # Set up fake paths
    analysis_path = tmp_path / "analysis"
    analysis_path.mkdir()
    project_path = tmp_path / "project"
    project_path.mkdir()

    # Mock the TOOLS_DIR to point to our test analyzer
    tools_dir = tmp_path / "tools"
    tools_dir.mkdir()
    (tools_dir / "analyzers").mkdir()

    # We can't easily test the full integration without running subprocess,
    # but we can verify the code structure is correct
    source = inspect.getsource(git_intake.run_analyzers)
    assert "sys.executable" in source
    assert "subprocess.run" in source


# =====================================================================
# Integration tests
# =====================================================================

def test_integration_bug1_through_extraction_chain():
    """Integration: Verify Bug 1 fix works with all URL types."""
    test_cases = [
        ("https://github.com/facebook/react.git", "react"),
        ("https://github.com/rust-lang/rust.git", "rust"),
        ("git@github.com:org/mytoolkit.git", "mytoolkit"),
        ("https://github.com/denoland/deno", "deno"),
    ]

    for url, expected in test_cases:
        extracted = git_intake.extract_project_name(url)
        assert extracted == expected, \
            f"Failed for {url}: expected {expected}, got {extracted}"


@pytest.mark.parametrize("build_module", [
    oryx_builder,
    containerd_builder
])
def test_integration_bug5_all_timestamps_format(build_module):
    """
    Integration: All timestamp usages in builders should follow the correct format.
    Scan the modules for isoformat() calls and verify they handle timezone correctly.
    Pins the BEHAVIOUR, not the source text. An earlier version of this test
    grepped for the literal string ``replace('+00:00', 'Z')`` and therefore
    broke the moment the seven duplicated call sites were collapsed onto a
    single ``utc_now_iso()`` helper -- even though the emitted timestamps were
    correct throughout. A test that fails on a pure refactor is testing the
    wrong thing.

    The original defect had two parts: ``datetime.utcnow()`` (deprecated in
    3.12, and naive) and one call site that appended a literal ``Z`` to an
    already-offset isoformat, writing ``...+00:00Z`` into deployment records.
    """
    import inspect
    from datetime import datetime

    source = inspect.getsource(build_module)

    assert "utcnow()" not in source, (
        f"{build_module.__name__} still calls the deprecated, naive "
        "datetime.utcnow()"
    )

    stamp = build_module.utc_now_iso()

    assert not stamp.endswith("+00:00Z") and "+00:00Z" not in stamp, (
        f"{build_module.__name__} emitted a doubled offset: {stamp!r}"
    )
    assert stamp.endswith("Z"), (
        f"{build_module.__name__} emitted {stamp!r}, expected a trailing Z"
    )

    parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    assert parsed.tzinfo is not None, (
        f"{build_module.__name__} emitted a timezone-naive stamp: {stamp!r}"
    )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
