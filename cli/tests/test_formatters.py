"""Tests for Rich formatters."""

from rich.table import Table
from rich.panel import Panel

from cli.formatters.tables import strategy_list_table, optimizer_list_table, parameter_table
from cli.formatters.panels import strategy_detail_panel, optimizer_detail_panel


def _sample_strategies():
    return {
        "test_strat": {
            "name": "Test Strategy",
            "description": "A test strategy.",
            "parameters": [
                {"name": "period", "type": "int", "default": 14, "min_value": 5, "max_value": 50, "step": 1, "description": "Period"},
            ],
            "class": None,
        }
    }


def _sample_optimizers():
    return {
        "test_opt": {
            "name": "Test Optimizer",
            "description": "A test optimizer.",
            "complexity": "O(n)",
            "parallel": True,
            "parameters": [
                {"name": "n_iter", "description": "Number of iterations"},
            ],
        }
    }


def test_strategy_list_table_basic():
    table = strategy_list_table(_sample_strategies(), show_desc=False)
    assert isinstance(table, Table)


def test_strategy_list_table_with_desc():
    table = strategy_list_table(_sample_strategies(), show_desc=True)
    assert isinstance(table, Table)


def test_optimizer_list_table_basic():
    table = optimizer_list_table(_sample_optimizers(), show_desc=False)
    assert isinstance(table, Table)


def test_optimizer_list_table_with_desc():
    table = optimizer_list_table(_sample_optimizers(), show_desc=True)
    assert isinstance(table, Table)


def test_parameter_table():
    params = [
        {"name": "period", "type": "int", "default": 14, "min_value": 5, "max_value": 50, "step": 1, "description": "Period"},
        {"name": "enabled", "type": "bool", "default": True, "description": "Enable feature"},
    ]
    table = parameter_table(params)
    assert isinstance(table, Table)


def test_strategy_detail_panel():
    strats = _sample_strategies()
    panel = strategy_detail_panel("test_strat", strats["test_strat"])
    assert isinstance(panel, Panel)


def test_optimizer_detail_panel():
    opts = _sample_optimizers()
    panel = optimizer_detail_panel("test_opt", opts["test_opt"])
    assert isinstance(panel, Panel)
