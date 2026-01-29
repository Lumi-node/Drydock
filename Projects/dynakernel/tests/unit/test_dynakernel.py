"""Unit tests for dynakernel."""

import pytest
from dynakernel import __version__


def test_version():
    """Test version is set."""
    assert __version__ == "0.1.0"
