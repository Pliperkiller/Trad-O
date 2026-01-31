"""Tests for trad strategy commands."""

import pytest
from typer.testing import CliRunner

from cli.app import app

runner = CliRunner()


def test_strategy_list():
    result = runner.invoke(app, ["strategy", "list"])
    assert result.exit_code == 0
    assert "Estrategias Disponibles" in result.output


def test_strategy_list_desc():
    result = runner.invoke(app, ["strategy", "list", "--desc"])
    assert result.exit_code == 0
    assert "Descripcion" in result.output or "descripcion" in result.output.lower()


def test_strategy_detail_known():
    result = runner.invoke(app, ["strategy", "ma_crossover"])
    assert result.exit_code == 0
    assert "Moving Average Crossover" in result.output


def test_strategy_detail_desc():
    result = runner.invoke(app, ["strategy", "ma_crossover", "--desc"])
    assert result.exit_code == 0
    assert "Parametros" in result.output


def test_strategy_detail_unknown():
    result = runner.invoke(app, ["strategy", "no_existe"])
    assert result.exit_code == 1
    assert "no encontrada" in result.output
