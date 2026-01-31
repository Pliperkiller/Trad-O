"""
Generación de reportes y tablas resumen.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional


def generate_optimization_report(
    strategy_name: str,
    baseline_metrics: Dict,
    optimized_metrics: Dict,
    filters_applied: List[str],
    walk_forward_results: Optional[Dict] = None
) -> str:
    """
    Genera reporte de optimización en formato texto.

    Args:
        strategy_name: Nombre de la estrategia
        baseline_metrics: Métricas antes de optimización
        optimized_metrics: Métricas después de optimización
        filters_applied: Lista de filtros aplicados
        walk_forward_results: Resultados de walk-forward (opcional)

    Returns:
        String con el reporte formateado
    """
    lines = []

    lines.append("=" * 60)
    lines.append(f"REPORTE DE OPTIMIZACIÓN: {strategy_name}")
    lines.append("=" * 60)
    lines.append("")

    # Comparación antes/después
    lines.append("COMPARACIÓN BASELINE vs OPTIMIZADO")
    lines.append("-" * 40)

    metrics_to_compare = [
        ('win_rate', 'Win Rate', '%'),
        ('total_pnl', 'PnL Total', ''),
        ('profit_factor', 'Profit Factor', ''),
        ('max_drawdown', 'Max Drawdown', '%'),
        ('sharpe_ratio', 'Sharpe Ratio', ''),
        ('total_trades', 'Total Trades', ''),
    ]

    for key, label, suffix in metrics_to_compare:
        base_val = baseline_metrics.get(key, 'N/A')
        opt_val = optimized_metrics.get(key, 'N/A')

        if isinstance(base_val, (int, float)) and isinstance(opt_val, (int, float)):
            change = opt_val - base_val
            change_str = f"({change:+.2f}{suffix})"
        else:
            change_str = ""

        lines.append(f"  {label:20s}: {str(base_val):>10s} → {str(opt_val):>10s} {change_str}")

    lines.append("")

    # Filtros aplicados
    lines.append("FILTROS APLICADOS")
    lines.append("-" * 40)
    for i, f in enumerate(filters_applied, 1):
        lines.append(f"  {i}. {f}")

    lines.append("")

    # Walk-Forward
    if walk_forward_results:
        lines.append("VALIDACIÓN WALK-FORWARD")
        lines.append("-" * 40)
        lines.append(f"  Períodos: {walk_forward_results.get('n_periods', 'N/A')}")
        lines.append(f"  Consistencia: {walk_forward_results.get('consistency', 'N/A'):.1f}%")
        lines.append(f"  PnL Total OOS: {walk_forward_results.get('total_pnl', 'N/A'):.2f}")
        lines.append(f"  Win Rate Prom: {walk_forward_results.get('avg_win_rate', 'N/A'):.1f}%")

    lines.append("")
    lines.append("=" * 60)

    return "\n".join(lines)


def print_summary_table(
    df: pd.DataFrame,
    columns: Optional[List[str]] = None,
    title: str = "Resumen",
    max_rows: int = 20
) -> None:
    """
    Imprime tabla resumen formateada.

    Args:
        df: DataFrame a mostrar
        columns: Columnas a incluir (None = todas)
        title: Título de la tabla
        max_rows: Máximo de filas a mostrar
    """
    if columns:
        df_show = df[columns].head(max_rows)
    else:
        df_show = df.head(max_rows)

    print(f"\n{title}")
    print("-" * len(title))

    # Formatear números
    formatters = {}
    for col in df_show.columns:
        if df_show[col].dtype in ['float64', 'float32']:
            if df_show[col].abs().max() < 1:
                formatters[col] = lambda x: f'{x:.4f}' if pd.notna(x) else 'N/A'
            else:
                formatters[col] = lambda x: f'{x:.2f}' if pd.notna(x) else 'N/A'

    print(df_show.to_string(formatters=formatters))

    if len(df) > max_rows:
        print(f"\n... y {len(df) - max_rows} filas más")


def metrics_comparison_table(
    results_dict: Dict[str, Dict],
    metrics: Optional[List[str]] = None
) -> pd.DataFrame:
    """
    Crea tabla comparativa de métricas entre múltiples configuraciones.

    Args:
        results_dict: Diccionario {nombre: {métrica: valor}}
        metrics: Lista de métricas a incluir

    Returns:
        DataFrame con comparación
    """
    if metrics is None:
        # Auto-detectar métricas
        all_metrics = set()
        for results in results_dict.values():
            all_metrics.update(results.keys())
        metrics = sorted(list(all_metrics))

    rows = []
    for name, results in results_dict.items():
        row = {'Configuration': name}
        for metric in metrics:
            row[metric] = results.get(metric, None)
        rows.append(row)

    return pd.DataFrame(rows)


def format_filter_summary(filter_results: List) -> str:
    """
    Formatea resumen de filtros probados.

    Args:
        filter_results: Lista de FilterResult

    Returns:
        String formateado
    """
    lines = []
    lines.append("RESUMEN DE FILTROS PROBADOS")
    lines.append("-" * 50)

    for result in sorted(filter_results, key=lambda x: x.win_rate_change, reverse=True):
        status = "+" if result.win_rate_change > 0 else "-"
        lines.append(
            f"  [{status}] {result.name[:30]:30s} "
            f"WR: {result.win_rate_change:+.1f}% "
            f"PnL: {result.pnl_change:+.2f} "
            f"Trades: -{result.filter_pct:.0f}%"
        )

    return "\n".join(lines)


def create_latex_table(
    df: pd.DataFrame,
    caption: str = "Results",
    label: str = "tab:results"
) -> str:
    """
    Crea tabla en formato LaTeX.

    Args:
        df: DataFrame
        caption: Caption de la tabla
        label: Label para referencias

    Returns:
        String con tabla LaTeX
    """
    lines = []
    lines.append("\\begin{table}[htbp]")
    lines.append("\\centering")
    lines.append(f"\\caption{{{caption}}}")
    lines.append(f"\\label{{{label}}}")

    # Columnas
    n_cols = len(df.columns)
    col_format = "l" + "r" * (n_cols - 1)
    lines.append(f"\\begin{{tabular}}{{{col_format}}}")
    lines.append("\\toprule")

    # Header
    header = " & ".join(df.columns)
    lines.append(f"{header} \\\\")
    lines.append("\\midrule")

    # Data
    for _, row in df.iterrows():
        values = []
        for val in row:
            if isinstance(val, float):
                values.append(f"{val:.2f}")
            else:
                values.append(str(val))
        lines.append(" & ".join(values) + " \\\\")

    lines.append("\\bottomrule")
    lines.append("\\end{tabular}")
    lines.append("\\end{table}")

    return "\n".join(lines)
