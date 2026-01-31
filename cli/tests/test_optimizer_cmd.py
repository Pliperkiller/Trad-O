"""Tests for trad optimizer commands."""

import pytest
from typer.testing import CliRunner

from cli.app import app

runner = CliRunner()


def test_optimizer_list():
    result = runner.invoke(app, ["optimizer", "list"])
    assert result.exit_code == 0
    assert "Optimizadores Disponibles" in result.output


def test_optimizer_list_desc():
    result = runner.invoke(app, ["optimizer", "list", "--desc"])
    assert result.exit_code == 0
    assert "Descripcion" in result.output or "descripcion" in result.output.lower()


def test_optimizer_detail_known():
    result = runner.invoke(app, ["optimizer", "bayesian"])
    assert result.exit_code == 0
    assert "Bayesian Optimization" in result.output


def test_optimizer_detail_desc():
    result = runner.invoke(app, ["optimizer", "bayesian", "--desc"])
    assert result.exit_code == 0
    assert "Parametros" in result.output


def test_optimizer_detail_unknown():
    result = runner.invoke(app, ["optimizer", "no_existe"])
    assert result.exit_code == 1
    assert "no encontrado" in result.output
