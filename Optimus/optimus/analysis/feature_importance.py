"""
Análisis de importancia de features usando Random Forest.
"""

import pandas as pd
import numpy as np
from typing import List, Optional, Tuple
import warnings


def calculate_importance(
    df: pd.DataFrame,
    target_col: str = 'is_winner',
    feature_cols: Optional[List[str]] = None,
    n_estimators: int = 100,
    class_weight: str = 'balanced',
    random_state: int = 42
) -> pd.DataFrame:
    """
    Calcula importancia de features usando Random Forest.

    Args:
        df: DataFrame con features y target
        target_col: Columna objetivo (binaria)
        feature_cols: Columnas de features (None = auto-detectar)
        n_estimators: Número de árboles en el Random Forest
        class_weight: Peso de clases ('balanced' o None)
        random_state: Semilla para reproducibilidad

    Returns:
        DataFrame con columnas: feature, importance, rank
    """
    from sklearn.ensemble import RandomForestClassifier

    if target_col not in df.columns:
        raise ValueError(f"Columna target '{target_col}' no encontrada")

    # Auto-detectar features (solo indicadores técnicos)
    if feature_cols is None:
        # Excluir columnas de trades y datos base
        exclude_cols = {
            # OHLCV
            'open', 'high', 'low', 'close', 'volume', 'timestamp',
            # Target y PnL
            target_col, 'pnl', 'profit', 'return_pct', 'cumulative_pnl',
            # Tiempos
            'entry_time', 'exit_time', 'bars_open',
            # Precios
            'entry_price', 'exit_price', 'stop_loss_price', 'take_profit_price',
            # Posición
            'position_size', 'quantity', 'size', 'side', 'position_type',
            # Comisiones
            'commission', 'commission_total', 'commission_entry', 'commission_exit',
            'commission_entry_type', 'commission_exit_type',
            # Otros
            'reason', 'close_reason', 'entry_equity', 'exit_equity',
            'trade_id', 'symbol', 'timeframe'
        }
        feature_cols = [col for col in df.columns
                        if col not in exclude_cols
                        and df[col].dtype in ['float64', 'int64', 'float32', 'int32']]

    if not feature_cols:
        raise ValueError("No se encontraron columnas de features numéricas")

    # Preparar datos
    X = df[feature_cols].copy()
    y = df[target_col].copy()

    # Filtrar features con demasiados NaN (>50%)
    nan_ratio = X.isna().sum() / len(X)
    valid_features = nan_ratio[nan_ratio < 0.5].index.tolist()

    if len(valid_features) < 5:
        raise ValueError(f"Solo {len(valid_features)} features con <50% NaN. Verifica el mapeo de features.")

    X = X[valid_features]
    feature_cols = valid_features

    # Eliminar filas donde el target es NaN
    valid_mask = y.notna()
    X = X[valid_mask]
    y = y[valid_mask]

    # Imputar NaN restantes con la mediana
    X = X.fillna(X.median())

    if len(X) < 50:
        raise ValueError(f"Insuficientes datos válidos: {len(X)} (mínimo 50)")

    # Imputar valores restantes si los hay
    X = X.fillna(X.median())

    # Entrenar Random Forest
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        rf = RandomForestClassifier(
            n_estimators=n_estimators,
            class_weight=class_weight,
            random_state=random_state,
            n_jobs=-1,
            max_depth=10,
            min_samples_leaf=5
        )
        rf.fit(X, y)

    # Extraer importancias
    importances = rf.feature_importances_

    df_importance = pd.DataFrame({
        'feature': feature_cols,
        'importance': importances
    })

    df_importance = df_importance.sort_values('importance', ascending=False)
    df_importance['rank'] = range(1, len(df_importance) + 1)
    df_importance = df_importance.reset_index(drop=True)

    return df_importance


def calculate_permutation_importance(
    df: pd.DataFrame,
    target_col: str = 'is_winner',
    feature_cols: Optional[List[str]] = None,
    n_repeats: int = 10,
    random_state: int = 42
) -> pd.DataFrame:
    """
    Calcula importancia de features usando permutation importance.

    Más robusto que feature_importances_ pero más lento.

    Args:
        df: DataFrame con features y target
        target_col: Columna objetivo
        feature_cols: Columnas de features
        n_repeats: Número de repeticiones de permutación
        random_state: Semilla

    Returns:
        DataFrame con importancias y desviación estándar
    """
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.inspection import permutation_importance
    from sklearn.model_selection import train_test_split

    if feature_cols is None:
        exclude_cols = {
            'open', 'high', 'low', 'close', 'volume', 'timestamp',
            target_col, 'pnl', 'profit', 'return_pct', 'cumulative_pnl',
            'entry_time', 'exit_time', 'bars_open',
            'entry_price', 'exit_price', 'stop_loss_price', 'take_profit_price',
            'position_size', 'quantity', 'size', 'side', 'position_type',
            'commission', 'commission_total', 'commission_entry', 'commission_exit',
            'commission_entry_type', 'commission_exit_type',
            'reason', 'close_reason', 'entry_equity', 'exit_equity',
            'trade_id', 'symbol', 'timeframe'
        }
        feature_cols = [col for col in df.columns
                        if col not in exclude_cols
                        and df[col].dtype in ['float64', 'int64', 'float32', 'int32']]

    # Filtrar features con demasiados NaN
    nan_ratio = df[feature_cols].isna().sum() / len(df)
    valid_features = nan_ratio[nan_ratio < 0.5].index.tolist()
    feature_cols = valid_features

    # Preparar datos
    X = df[feature_cols].fillna(df[feature_cols].median())
    y = df[target_col]

    valid_mask = y.notna()
    X = X[valid_mask]
    y = y[valid_mask]

    # Split para validación
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.3, random_state=random_state
    )

    # Entrenar modelo
    rf = RandomForestClassifier(
        n_estimators=100,
        class_weight='balanced',
        random_state=random_state,
        n_jobs=-1
    )
    rf.fit(X_train, y_train)

    # Calcular permutation importance
    perm_imp = permutation_importance(
        rf, X_test, y_test,
        n_repeats=n_repeats,
        random_state=random_state,
        n_jobs=-1
    )

    df_importance = pd.DataFrame({
        'feature': feature_cols,
        'importance': perm_imp.importances_mean,
        'importance_std': perm_imp.importances_std
    })

    df_importance = df_importance.sort_values('importance', ascending=False)
    df_importance['rank'] = range(1, len(df_importance) + 1)
    df_importance = df_importance.reset_index(drop=True)

    return df_importance


def plot_importance(
    df_importance: pd.DataFrame,
    top_n: int = 20,
    figsize: Tuple[int, int] = (10, 8),
    title: str = 'Feature Importance'
) -> None:
    """
    Grafica importancia de features.

    Args:
        df_importance: DataFrame de importancias
        top_n: Número de features a mostrar
        figsize: Tamaño de la figura
        title: Título del gráfico
    """
    import matplotlib.pyplot as plt

    df_plot = df_importance.head(top_n).copy()
    df_plot = df_plot.sort_values('importance', ascending=True)

    fig, ax = plt.subplots(figsize=figsize)

    colors = plt.cm.viridis(np.linspace(0.3, 0.9, len(df_plot)))

    bars = ax.barh(df_plot['feature'], df_plot['importance'], color=colors)

    # Agregar valores
    for bar, val in zip(bars, df_plot['importance']):
        ax.text(val + 0.001, bar.get_y() + bar.get_height()/2,
                f'{val:.3f}', va='center', fontsize=9)

    ax.set_xlabel('Importance')
    ax.set_ylabel('Feature')
    ax.set_title(title)
    ax.grid(axis='x', alpha=0.3)

    plt.tight_layout()
    plt.show()


def get_top_features(
    df_importance: pd.DataFrame,
    n: int = 10
) -> List[str]:
    """
    Retorna lista de las N features más importantes.

    Args:
        df_importance: DataFrame de importancias
        n: Número de features

    Returns:
        Lista de nombres de features
    """
    return df_importance.head(n)['feature'].tolist()
