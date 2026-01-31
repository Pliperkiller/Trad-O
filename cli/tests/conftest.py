"""Shared fixtures for CLI tests."""

import pytest
from typer.testing import CliRunner

from cli.app import app


@pytest.fixture
def runner():
    return CliRunner()


@pytest.fixture
def cli_app():
    return app
