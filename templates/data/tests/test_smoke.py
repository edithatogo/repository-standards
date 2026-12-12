"""Validate that a source export installs with coherent VCS package metadata."""

from importlib.metadata import version

from replace_me_data import _version


def test_installed_package_version_matches_generated_vcs_metadata() -> None:
    assert version("replace-me-data") == _version.__version__
