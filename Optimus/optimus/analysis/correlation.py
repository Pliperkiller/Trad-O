"""
Análisis de correlación entre features y resultados de trades.
"""

import pandas as pd
import numpy as np
from scipy import stats
from typing import List, Optional, Tuple


def calculate_correlations(
    df: pd.DataFrame,
    target_col: str = 'is_winner',
    feature_cols: Optional[List[str]] = None,
    method: str = 'auto'
) -> pd.DataFrame:
    """
    Calcula correlaciones entre features y variable objetivo.

    Args:
        df: DataFrame con features y target
        target_col: Columna objetivo (binaria o continua)
        feature_cols: Columnas de features (None = auto-detectar)
        method: Método de correlación:
            - 'auto': Usa point-biserial si target es binario, Pearson si continuo
            - 'pearson': Correlación de Pearson
            - 'spearman': Correlación de Spearman
            - 'point_biserial': Point-biserial (solo para target binario)

    Returns:
        DataFrame con columnas: feature, correlation, p_value, significant
    """
    if target_col not in df.columns:
        raise ValueError(f"Columna target '{target_col}' no encontrada")

    # Auto-detectar features
    if feature_cols is None:
        exclude_cols = {
            'open', 'high', 'low', 'close', 'volume',
            target_col, 'pnl', 'profit', 'entry_time', 'exit_time',
            'entry_price', 'exit_price', 'position_size', 'side'
        }
        feature_cols = [col for col in df.columns if col not in exclude_cols]

    # Auto-detectar método si es 'auto'
    if method == 'auto':
        unique_values = df[target_col].nunique()
        method = 'point_biserial' if unique_values == 2 else 'pearson'

    results = []

    for feature in feature_cols:
        if feature not in df.columns:
            continue

        # Eliminar NaN para este par
        valid_mask = df[[feature, target_col]].notna().all(axis=1)
        x = df.loc[valid_mask, feature].values
        y = df.loc[valid_mask, target_col].values

        if len(x) < 10:
            continue

        try:
            if method == 'point_biserial':
                corr, p_value = stats.pointbiserialr(y, x)
            elif method == 'spearman':
                corr, p_value = stats.spearmanr(x, y)
            else:  # pearson
                corr, p_value = stats.pearsonr(x, y)

            results.append({
                'feature': feature,
                'correlation': corr,
                'p_value': p_value,
                'abs_correlation': abs(corr),
                'significant': p_value < 0.05,
                'n_samples': len(x)
            })

        except Exception:
            continue

    df_corr = pd.DataFrame(results)

    if len(df_corr) > 0:
        df_corr = df_corr.sort_values('abs_correlation', ascending=False)
        df_corr = df_corr.reset_index(drop=True)

    return df_corr


def calculate_point_biserial(
    df: pd.DataFrame,
    feature_col: str,
    target_col: str = 'is_winner'
) -> Tuple[float, float]:
    """
    Calcula correlación point-biserial entre una feature y target binario.

    Args:
        df: DataFrame con los datos
        feature_col: Nombre de la columna de feature
        target_col: Nombre de la columna target (binaria)

    Returns:
        Tuple (correlación, p_value)
    """
    valid_mask = df[[feature_col, target_col]].notna().all(axis=1)
    x = df.loc[valid_mask, feature_col].values
    y = df.loc[valid_mask, target_col].values

    if len(x) < 10:
        return 0.0, 1.0

    return stats.pointbiserialr(y, x)


def get_significant_features(
    df_corr: pd.DataFrame,
    alpha: float = 0.05,
    min_correlation: float = 0.0
) -> pd.DataFrame:
    """
    Filtra features estadísticamente significativas.

    Args:
        df_corr: DataFrame de correlaciones (output de calculate_correlations)
        alpha: Nivel de significancia
        min_correlation: Correlación mínima absoluta

    Returns:
        DataFrame filtrado
    """
    mask = (
        (df_corr['p_value'] < alpha) &
        (df_corr['abs_correlation'] >= min_correlation)
    )
    return df_corr[mask].copy()


def correlation_matrix(
    df: pd.DataFrame,
    feature_cols: Optional[List[str]] = None,
    method: str = 'pearson'
) -> pd.DataFrame:
    """
    Calcula matriz de correlación entre features.

    Args:
        df: DataFrame con features
        feature_cols: Columnas a incluir (None = auto-detectar)
        method: Método de correlación ('pearson', 'spearman', 'kendall')

    Returns:
        DataFrame con matriz de correlación
    """
    if feature_cols is None:
        exclude_cols = {
            'open', 'high', 'low', 'close', 'volume',
            'pnl', 'profit', 'entry_time', 'exit_time',
            'entry_price', 'exit_price', 'is_winner'
        }
        feature_cols = [col for col in df.columns if col not in exclude_cols]

    return df[feature_cols].corr(method=method)


def find_redundant_features(
    df: pd.DataFrame,
    threshold: float = 0.9,
    feature_cols: Optional[List[str]] = None
) -> List[Tuple[str, str, float]]:
    """
    Encuentra pares de features altamente correlacionadas.

    Args:
        df: DataFrame con features
        threshold: Umbral de correlación para considerar redundante
        feature_cols: Columnas a analizar

    Returns:
        Lista de tuplas (feature1, feature2, correlación)
    """
    corr_matrix = correlation_matrix(df, feature_cols)

    redundant = []
    for i in range(len(corr_matrix.columns)):
        for j in range(i + 1, len(corr_matrix.columns)):
            corr = abs(corr_matrix.iloc[i, j])
            if corr >= threshold:
                redundant.append((
                    corr_matrix.columns[i],
                    corr_matrix.columns[j],
                    corr
                ))

    return sorted(redundant, key=lambda x: -x[2])
