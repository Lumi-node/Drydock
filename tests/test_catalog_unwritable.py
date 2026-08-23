"""The catalog lives under $HOME, which is not always writable.

CI runners, containers run as a non-root user and locked-down workstations all
hit this. Found by running `drydock catalog ingest` inside a container with a
read-only HOME: every phase failed, the command printed warnings, and then
**exited 0** -- a scripted run would have gone green over an empty catalog.
"""

from __future__ import annotations

import stat

import pytest

from drydock.catalog.cli import main as catalog_main


@pytest.fixture
def unwritable_root(tmp_path):
    """A directory this process genuinely cannot write to.

    Skips rather than passing vacuously when the permission does not bind --
    root ignores the mode bits, so as root this fixture would hand back a
    perfectly writable directory and every assertion below would still pass
    while testing nothing.
    """
    root = tmp_path / "rohome"
    root.mkdir()
    root.chmod(stat.S_IRUSR | stat.S_IXUSR)  # r-x------
    try:
        canary = root / "canary"
        canary.write_text("")
    except (PermissionError, OSError):
        pass
    else:
        canary.unlink()
        root.chmod(stat.S_IRWXU)
        pytest.skip("cannot make a directory unwritable for this user (running as root?)")

    yield root / "catalog"
    root.chmod(stat.S_IRWXU)  # so pytest can clean up


def test_ingest_into_an_unwritable_catalog_exits_nonzero(unwritable_root, tmp_path, capsys):
    """The shipped bug: warnings printed, exit code 0, catalog empty."""
    project = tmp_path / "proj"
    project.mkdir()
    (project / "mod.py").write_text("def f():\n    return 1\n")

    code = catalog_main(["ingest", str(project), "--catalog", str(unwritable_root)])

    assert code != 0, "ingest reported success while recording nothing"
    assert "recorded nothing" in capsys.readouterr().err


def test_stats_on_an_unwritable_catalog_names_the_escape_hatch(unwritable_root, capsys):
    """A bare errno does not tell anyone that --catalog exists."""
    code = catalog_main(["stats", "--catalog", str(unwritable_root)])

    assert code != 0
    err = capsys.readouterr().err
    assert "--catalog" in err and "DRYDOCK_CATALOG" in err, err


def test_successful_ingest_still_exits_zero(tmp_path):
    """The guard must not turn ordinary partial results into failures."""
    project = tmp_path / "proj"
    project.mkdir()
    (project / "mod.py").write_text("def f():\n    return 1\n")

    assert catalog_main(["ingest", str(project), "--catalog", str(tmp_path / "cat")]) == 0


def test_empty_project_ingests_cleanly(tmp_path):
    """Zero components with zero failures is a clean exit, not an error."""
    project = tmp_path / "empty"
    project.mkdir()

    assert catalog_main(["ingest", str(project), "--catalog", str(tmp_path / "cat")]) == 0
