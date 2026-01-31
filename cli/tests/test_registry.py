"""Tests for strategy and optimizer registries."""

from cli.registry.optimizer_registry import get_optimizers, get_optimizer


def test_optimizer_registry_has_six():
    optimizers = get_optimizers()
    assert len(optimizers) == 6


def test_optimizer_registry_keys():
    optimizers = get_optimizers()
    expected = {"grid_search", "random_search", "bayesian", "genetic", "walk_forward", "composite"}
    assert set(optimizers.keys()) == expected


def test_optimizer_registry_structure():
    optimizers = get_optimizers()
    for oid, info in optimizers.items():
        assert "name" in info, f"{oid} missing 'name'"
        assert "description" in info, f"{oid} missing 'description'"
        assert "complexity" in info, f"{oid} missing 'complexity'"
        assert "parallel" in info, f"{oid} missing 'parallel'"
        assert "parameters" in info, f"{oid} missing 'parameters'"
        assert isinstance(info["parameters"], list)


def test_optimizer_get_known():
    info = get_optimizer("bayesian")
    assert info is not None
    assert info["name"] == "Bayesian Optimization"


def test_optimizer_get_unknown():
    assert get_optimizer("no_existe") is None


def test_strategy_registry_loads():
    from cli.registry.strategy_registry import get_strategies
    strategies = get_strategies()
    assert len(strategies) == 12


def test_strategy_registry_structure():
    from cli.registry.strategy_registry import get_strategies
    strategies = get_strategies()
    for sid, info in strategies.items():
        assert "name" in info, f"{sid} missing 'name'"
        assert "description" in info, f"{sid} missing 'description'"
        assert "parameters" in info, f"{sid} missing 'parameters'"
        assert "class" in info, f"{sid} missing 'class'"
        assert isinstance(info["parameters"], list)


def test_strategy_get_known():
    from cli.registry.strategy_registry import get_strategy
    info = get_strategy("ma_crossover")
    assert info is not None
    assert info["name"] == "Moving Average Crossover"


def test_strategy_get_unknown():
    from cli.registry.strategy_registry import get_strategy
    assert get_strategy("no_existe") is None
