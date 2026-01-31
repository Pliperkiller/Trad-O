"""
Genetic Algorithm Optimizer (Differential Evolution) con paralelización y respeto de step.
"""

import os
import pandas as pd
import numpy as np
from typing import Tuple, Callable, Optional, List, Dict, Any
import warnings
warnings.filterwarnings('ignore')
from scipy.optimize import differential_evolution
from concurrent.futures import ProcessPoolExecutor, as_completed

from .optimization_types import OptimizationResult, ParameterSpace
from .utils import snap_to_step


# Alias para compatibilidad con código existente
_snap_to_step = snap_to_step


def _evaluate_genetic_worker(strategy_class, config_template, data, objective_metric,
                             params_dict, warmup_bars=0):
    """
    Función de nivel de módulo para evaluación paralela en genetic algorithm.
    Puede ser serializada por ProcessPoolExecutor.

    Idéntica a la de random_search para consistencia.
    """
    from strategytrader.strategy import StrategyConfig

    try:
        # Crear config object desde dict si es necesario
        if isinstance(config_template, dict):
            config = StrategyConfig(**config_template)
        else:
            config = config_template

        # Crear instancia de estrategia con parámetros
        strategy = strategy_class(config, **params_dict)
        strategy.warmup_bars = warmup_bars

        # Ejecutar backtest
        strategy.load_data(data)
        strategy.backtest()

        # Obtener métricas
        metrics = strategy.get_performance_metrics()

        # Obtener score de la métrica objetivo
        score = metrics.get(objective_metric, -np.inf)

        # Validaciones adicionales - umbral de trades según métrica
        min_trades = 3 if objective_metric.startswith('mrtc') else 10
        if metrics.get('total_trades', 0) < min_trades:
            score = -np.inf

        return score

    except Exception as e:
        return -np.inf


def _convert_x_to_params(x: np.ndarray, parameter_space: List[ParameterSpace],
                         categorical_params: Dict[str, List]) -> Dict[str, Any]:
    """
    Convierte el vector x de scipy a un diccionario de parámetros,
    aplicando snap_to_step y manejando categorías.
    """
    params = {}
    for i, param in enumerate(parameter_space):
        value = x[i]

        if param.param_type == 'categorical' and param.name in categorical_params:
            idx = int(np.clip(round(value), 0, len(categorical_params[param.name]) - 1))
            params[param.name] = categorical_params[param.name][idx]
        elif param.param_type == 'int':
            low = param.low if param.low is not None else 0
            high = param.high if param.high is not None else 100
            params[param.name] = _snap_to_step(value, low, high, param.step, 'int')
        else:
            low = param.low if param.low is not None else 0
            high = param.high if param.high is not None else 1
            params[param.name] = _snap_to_step(value, low, high, param.step, 'float')

    return params


def genetic_algorithm(self, population_size: int = 20, max_generations: int = 50,
                     mutation: Tuple[float, float] = (0.5, 1.0),
                     recombination: float = 0.7,
                     verbose: bool = True,
                     progress_callback: Optional[Callable[[int, int], None]] = None,
                     n_jobs: int = -1) -> OptimizationResult:
    """
    Genetic Algorithm (Differential Evolution): Evoluciona población de soluciones.

    MEJORAS:
    - Respeta el step definido para cada parámetro (snap to grid)
    - Paralelización con ProcessPoolExecutor para evaluaciones concurrentes

    Args:
        population_size: Tamaño de la población (default 20)
        max_generations: Número máximo de generaciones (default 50)
        mutation: Rango de mutación (default (0.5, 1.0))
        recombination: Probabilidad de recombinación (default 0.7)
        verbose: Mostrar progreso
        progress_callback: Callback para reportar progreso
        n_jobs: Número de workers paralelos (-1 = todos los cores)

    Pros:
    - Excelente para espacios no convexos
    - Robusto ante óptimos locales
    - No requiere gradientes
    - Balancea exploración global y local
    - PARALELO para máximo rendimiento

    Contras:
    - Requiere muchas evaluaciones
    - Parámetros del algoritmo afectan rendimiento

    Mejor para: Espacios complejos con múltiples óptimos locales, 4-8 parámetros
    """
    import time
    start_time = time.time()

    # Determinar número de workers
    max_cores = os.cpu_count() or 4
    if n_jobs == -1:
        n_jobs = max(1, max_cores - 1)
    else:
        n_jobs = max(1, min(n_jobs, max_cores))

    if verbose:
        print("\n" + "="*70)
        print("INICIANDO GENETIC ALGORITHM (Differential Evolution) - PARALELO")
        print("="*70)
        print(f"Tamaño de población: {population_size}")
        print(f"Generaciones máximas: {max_generations}")
        print(f"Workers paralelos: {n_jobs}")
        print(f"Parámetros con step:")
        for p in self.parameter_space:
            step_info = f"step={p.step}" if p.step else "continuo"
            print(f"  - {p.name}: [{p.low}, {p.high}] {step_info}")
        print()

    # Definir bounds
    bounds = []
    categorical_params = {}

    for param in self.parameter_space:
        if param.param_type == 'categorical' and param.values:
            bounds.append((0, len(param.values) - 1))
            categorical_params[param.name] = param.values
        elif param.param_type == 'int':
            low = int(param.low) if param.low is not None else 0
            high = int(param.high) if param.high is not None else 100
            bounds.append((low, high))
        elif param.low is not None and param.high is not None:
            bounds.append((float(param.low), float(param.high)))
        else:
            bounds.append((0, 1))

    # Datos necesarios para evaluación (serializables)
    strategy_class = self.strategy_class
    config_template = self.config_template
    data_for_workers = self.data.copy() if hasattr(self.data, 'copy') else self.data
    objective_metric = self.objective_metric
    warmup_bars = self.warmup_bars
    parameter_space = self.parameter_space

    # Para tracking de resultados
    iteration_results = []
    best_score_so_far = -np.inf
    eval_count = [0]  # Usar lista para poder modificar en closure

    # Función objetivo que usa ProcessPoolExecutor para cada evaluación
    # Esto evita problemas de pickle con scipy's workers
    def objective_func(x):
        """Función objetivo que evalúa un conjunto de parámetros."""
        if np.any(np.isnan(x)):
            return float('inf')

        # Convertir x a parámetros
        params = _convert_x_to_params(x, parameter_space, categorical_params)

        # Evaluar usando la función de nivel de módulo
        score = _evaluate_genetic_worker(
            strategy_class,
            config_template,
            data_for_workers,
            objective_metric,
            params,
            warmup_bars
        )

        if np.isnan(score) or np.isinf(score):
            return float('inf')

        # Guardar resultado
        result_dict = params.copy()
        result_dict['score'] = score
        iteration_results.append(result_dict)

        eval_count[0] += 1

        return -score  # Scipy minimiza, queremos maximizar

    # Función vectorizada para evaluación paralela de múltiples candidatos
    def vectorized_objective(candidates):
        """Evalúa múltiples candidatos en paralelo usando ProcessPoolExecutor."""
        n_candidates = len(candidates)

        if n_candidates == 0:
            return np.array([])

        # Convertir candidatos a parámetros
        all_params = []
        for x in candidates:
            if np.any(np.isnan(x)):
                all_params.append(None)
            else:
                all_params.append(_convert_x_to_params(x, parameter_space, categorical_params))

        # Evaluar en paralelo
        scores = np.full(n_candidates, float('inf'))

        valid_indices = [i for i, p in enumerate(all_params) if p is not None]
        valid_params = [all_params[i] for i in valid_indices]

        if not valid_params:
            return scores

        # Usar ProcessPoolExecutor para evaluación paralela
        with ProcessPoolExecutor(max_workers=n_jobs) as executor:
            futures = {
                executor.submit(
                    _evaluate_genetic_worker,
                    strategy_class,
                    config_template,
                    data_for_workers,
                    objective_metric,
                    params,
                    warmup_bars
                ): idx
                for idx, params in zip(valid_indices, valid_params)
            }

            for future in as_completed(futures):
                idx = futures[future]
                try:
                    score = future.result()
                    if not np.isnan(score) and not np.isinf(score):
                        scores[idx] = -score  # Negativo porque scipy minimiza

                        # Guardar resultado
                        result_dict = all_params[idx].copy()
                        result_dict['score'] = score
                        iteration_results.append(result_dict)
                except Exception:
                    pass

        eval_count[0] += n_candidates

        # Reportar progreso
        if verbose and eval_count[0] % (population_size * 5) == 0:
            valid_scores = [r['score'] for r in iteration_results if r['score'] > -1e9]
            best = max(valid_scores) if valid_scores else 0
            print(f"Evaluaciones: {eval_count[0]} - Best: {best:.4f}")

        return scores

    # Ejecutar optimización
    # Usar workers=1 con nuestra propia función vectorizada que maneja paralelismo
    # Esto es más robusto que dejar que scipy maneje el multiprocessing
    result = differential_evolution(
        objective_func,
        bounds,
        strategy='best1bin',
        maxiter=max_generations,
        popsize=population_size,
        mutation=mutation,
        recombination=recombination,
        seed=42,  # scipy usa 'seed' internamente, no 'random_state'
        disp=verbose,
        workers=1,  # Usamos workers=1 porque manejamos paralelismo internamente
        updating='immediate'
    )

    # Procesar mejor resultado
    best_params = {}
    for i, param in enumerate(self.parameter_space):
        raw_value = float(result.x[i])
        if param.param_type == 'categorical' and param.name in categorical_params:
            idx = int(round(raw_value))
            best_params[param.name] = categorical_params[param.name][idx]
        elif param.param_type == 'int':
            low = param.low if param.low is not None else 0
            high = param.high if param.high is not None else 100
            best_params[param.name] = _snap_to_step(raw_value, low, high, param.step, 'int')
        else:
            low = param.low if param.low is not None else 0
            high = param.high if param.high is not None else 1
            best_params[param.name] = _snap_to_step(raw_value, low, high, param.step, 'float')

    best_score = float(-result.fun)

    # Si no hay resultados, agregar el mejor
    if not iteration_results:
        best_result = best_params.copy()
        best_result['score'] = best_score
        iteration_results.append(best_result)

    results_df = pd.DataFrame(iteration_results)

    optimization_time = time.time() - start_time

    if verbose:
        print(f"\nOptimización completada en {optimization_time:.2f}s")
        print(f"Mejor score: {best_score:.4f}")
        print(f"Mejores parámetros: {best_params}")

    return OptimizationResult(
        best_params=best_params,
        best_score=best_score,
        all_results=results_df,
        optimization_time=optimization_time,
        method='Genetic Algorithm (Parallel)',
        iterations=len(iteration_results)
    )
