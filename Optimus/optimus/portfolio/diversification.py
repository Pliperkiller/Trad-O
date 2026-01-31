"""
Análisis de diversificación y correlación entre activos.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional


def analyze_correlation_oos(
    returns_dict: Dict[str, pd.Series],
    method: str = 'pearson'
) -> pd.DataFrame:
    """
    Analiza correlación entre retornos de múltiples activos.

    Args:
        returns_dict: Diccionario {nombre_activo: Serie de retornos}
        method: Método de correlación ('pearson', 'spearman', 'kendall')

    Returns:
        DataFrame con matriz de correlación
    """
    # Crear DataFrame con todos los retornos
    df_returns = pd.DataFrame(returns_dict)

    # Alinear por fecha
    df_returns = df_returns.dropna()

    # Calcular matriz de correlación
    corr_matrix = df_returns.corr(method=method)

    return corr_matrix


def calculate_portfolio_metrics(
    weights: Dict[str, float],
    returns_dict: Dict[str, pd.Series],
    risk_free_rate: float = 0.02
) -> Dict[str, float]:
    """
    Calcula métricas de portfolio ponderado.

    Args:
        weights: Diccionario {activo: peso} (deben sumar 1)
        returns_dict: Diccionario {activo: Serie de retornos}
        risk_free_rate: Tasa libre de riesgo anualizada

    Returns:
        Dict con métricas del portfolio
    """
    # Validar pesos
    total_weight = sum(weights.values())
    if abs(total_weight - 1.0) > 0.001:
        # Normalizar pesos
        weights = {k: v / total_weight for k, v in weights.items()}

    # Crear DataFrame
    df_returns = pd.DataFrame(returns_dict)
    df_returns = df_returns.dropna()

    # Filtrar solo activos con peso
    assets = [a for a in weights.keys() if a in df_returns.columns]
    df_returns = df_returns[assets]
    weights_array = np.array([weights[a] for a in assets])

    # Retornos del portfolio
    portfolio_returns = (df_returns * weights_array).sum(axis=1)

    # Métricas
    mean_return = portfolio_returns.mean()
    std_return = portfolio_returns.std()

    # Anualizar (asumiendo retornos diarios)
    annual_return = mean_return * 252
    annual_vol = std_return * np.sqrt(252)

    # Sharpe Ratio
    sharpe = (annual_return - risk_free_rate) / annual_vol if annual_vol > 0 else 0

    # Max Drawdown
    cumulative = (1 + portfolio_returns).cumprod()
    rolling_max = cumulative.cummax()
    drawdown = (cumulative - rolling_max) / rolling_max
    max_drawdown = abs(drawdown.min()) * 100

    # Sortino Ratio
    downside_returns = portfolio_returns[portfolio_returns < 0]
    downside_std = downside_returns.std() * np.sqrt(252) if len(downside_returns) > 0 else 0
    sortino = (annual_return - risk_free_rate) / downside_std if downside_std > 0 else 0

    return {
        'annual_return': annual_return * 100,
        'annual_volatility': annual_vol * 100,
        'sharpe_ratio': sharpe,
        'sortino_ratio': sortino,
        'max_drawdown': max_drawdown,
        'total_return': (cumulative.iloc[-1] - 1) * 100 if len(cumulative) > 0 else 0,
        'n_periods': len(portfolio_returns),
    }


def optimize_weights(
    returns_dict: Dict[str, pd.Series],
    objective: str = 'sharpe',
    constraints: Optional[Dict] = None
) -> Tuple[Dict[str, float], Dict[str, float]]:
    """
    Optimiza pesos del portfolio.

    Args:
        returns_dict: Diccionario de retornos
        objective: 'sharpe', 'min_vol', 'max_return'
        constraints: Dict con restricciones (min_weight, max_weight)

    Returns:
        Tuple (pesos_óptimos, métricas)
    """
    from scipy.optimize import minimize

    df_returns = pd.DataFrame(returns_dict).dropna()
    assets = list(df_returns.columns)
    n_assets = len(assets)

    if n_assets < 2:
        weights = {assets[0]: 1.0}
        return weights, calculate_portfolio_metrics(weights, returns_dict)

    # Constraints por defecto
    if constraints is None:
        constraints = {'min_weight': 0.05, 'max_weight': 0.5}

    mean_returns = df_returns.mean().values
    cov_matrix = df_returns.cov().values

    def portfolio_performance(weights):
        ret = np.dot(weights, mean_returns) * 252
        vol = np.sqrt(np.dot(weights.T, np.dot(cov_matrix * 252, weights)))
        return ret, vol

    def neg_sharpe(weights):
        ret, vol = portfolio_performance(weights)
        return -ret / vol if vol > 0 else 0

    def min_volatility(weights):
        return portfolio_performance(weights)[1]

    def neg_return(weights):
        return -portfolio_performance(weights)[0]

    # Seleccionar función objetivo
    if objective == 'sharpe':
        obj_func = neg_sharpe
    elif objective == 'min_vol':
        obj_func = min_volatility
    else:
        obj_func = neg_return

    # Restricciones
    bounds = [(constraints['min_weight'], constraints['max_weight'])] * n_assets
    constraint = {'type': 'eq', 'fun': lambda w: np.sum(w) - 1}

    # Optimizar
    initial = np.array([1/n_assets] * n_assets)
    result = minimize(
        obj_func,
        initial,
        method='SLSQP',
        bounds=bounds,
        constraints=constraint
    )

    optimal_weights = {assets[i]: result.x[i] for i in range(n_assets)}
    metrics = calculate_portfolio_metrics(optimal_weights, returns_dict)

    return optimal_weights, metrics


def plot_correlation_matrix(
    corr_matrix: pd.DataFrame,
    figsize: Tuple[int, int] = (10, 8),
    cmap: str = 'RdYlGn_r',
    title: str = 'Correlation Matrix'
) -> None:
    """
    Visualiza matriz de correlación.

    Args:
        corr_matrix: Matriz de correlación
        figsize: Tamaño de figura
        cmap: Colormap
        title: Título
    """
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=figsize)

    im = ax.imshow(corr_matrix.values, cmap=cmap, vmin=-1, vmax=1)

    # Labels
    ax.set_xticks(range(len(corr_matrix.columns)))
    ax.set_xticklabels(corr_matrix.columns, rotation=45, ha='right')
    ax.set_yticks(range(len(corr_matrix.index)))
    ax.set_yticklabels(corr_matrix.index)

    # Valores en celdas
    for i in range(len(corr_matrix.index)):
        for j in range(len(corr_matrix.columns)):
            val = corr_matrix.iloc[i, j]
            color = 'white' if abs(val) > 0.5 else 'black'
            ax.text(j, i, f'{val:.2f}', ha='center', va='center', color=color, fontsize=9)

    plt.colorbar(im, ax=ax, label='Correlation')
    ax.set_title(title)

    plt.tight_layout()
    plt.show()


def find_diversification_opportunities(
    corr_matrix: pd.DataFrame,
    threshold: float = 0.3
) -> List[Tuple[str, str, float]]:
    """
    Encuentra pares de activos con baja correlación.

    Args:
        corr_matrix: Matriz de correlación
        threshold: Umbral máximo de correlación

    Returns:
        Lista de tuplas (activo1, activo2, correlación)
    """
    opportunities = []

    for i in range(len(corr_matrix.columns)):
        for j in range(i + 1, len(corr_matrix.columns)):
            corr = corr_matrix.iloc[i, j]
            if abs(corr) <= threshold:
                opportunities.append((
                    corr_matrix.columns[i],
                    corr_matrix.columns[j],
                    corr
                ))

    return sorted(opportunities, key=lambda x: abs(x[2]))
