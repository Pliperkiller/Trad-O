"""
Optimizer registry for the CLI.

Static metadata for optimizers (docstrings in code are not suited for CLI display).
"""

from typing import Dict, Any, Optional

_OPTIMIZERS: Dict[str, Dict[str, Any]] = {
    "grid_search": {
        "name": "Grid Search",
        "description": "Busqueda exhaustiva sobre todas las combinaciones de parametros. Evalua cada punto del espacio de busqueda definido por min/max/step.",
        "complexity": "O(n^k) donde n=valores por parametro, k=num parametros",
        "parallel": False,
        "parameters": [
            {"name": "param_ranges", "description": "Rangos de parametros con min, max, step"},
        ],
    },
    "random_search": {
        "name": "Random Search",
        "description": "Muestreo aleatorio del espacio de parametros. Mas eficiente que Grid Search en espacios de alta dimension. Soporta ejecucion paralela con n_jobs.",
        "complexity": "O(n_iter) evaluaciones",
        "parallel": True,
        "parameters": [
            {"name": "n_iter", "description": "Numero de iteraciones (combinaciones aleatorias)"},
            {"name": "n_jobs", "description": "Workers paralelos (default: 1)"},
        ],
    },
    "bayesian": {
        "name": "Bayesian Optimization",
        "description": "Optimizacion bayesiana usando procesos gaussianos (GP) para modelar la funcion objetivo. Balancea exploracion vs explotacion. Soporta ejecucion paralela.",
        "complexity": "O(n_calls * n^3) por GP fitting",
        "parallel": True,
        "parameters": [
            {"name": "n_calls", "description": "Numero total de evaluaciones"},
            {"name": "n_initial_points", "description": "Puntos iniciales aleatorios antes de GP"},
            {"name": "n_jobs", "description": "Workers paralelos (default: 1)"},
        ],
    },
    "genetic": {
        "name": "Genetic Algorithm",
        "description": "Algoritmo genetico que evoluciona una poblacion de soluciones usando seleccion, cruce y mutacion. Bueno para espacios no convexos.",
        "complexity": "O(generations * population_size)",
        "parallel": False,
        "parameters": [
            {"name": "population_size", "description": "Tamano de la poblacion"},
            {"name": "generations", "description": "Numero de generaciones"},
            {"name": "mutation_rate", "description": "Tasa de mutacion (0-1)"},
            {"name": "crossover_rate", "description": "Tasa de cruce (0-1)"},
        ],
    },
    "walk_forward": {
        "name": "Walk-Forward Analysis",
        "description": "Validacion robusta que divide los datos en ventanas in-sample (entrenamiento) y out-of-sample (validacion). Detecta overfitting y mide consistencia temporal.",
        "complexity": "O(n_windows * optimizer_cost)",
        "parallel": False,
        "parameters": [
            {"name": "is_ratio", "description": "Proporcion de datos in-sample (0.5-0.8)"},
            {"name": "n_windows", "description": "Numero de ventanas walk-forward"},
            {"name": "inner_optimizer", "description": "Optimizador a usar dentro de cada ventana"},
        ],
    },
    "composite": {
        "name": "Composite Optimization",
        "description": "Optimizacion en dos fases: primero explora el espacio con Random/Bayesian, luego refina los mejores resultados con Grid Search local. Combina eficiencia global con precision local.",
        "complexity": "O(phase1_cost + phase2_cost)",
        "parallel": False,
        "parameters": [
            {"name": "phase1_method", "description": "Metodo para fase de exploracion (random/bayesian)"},
            {"name": "phase1_iter", "description": "Iteraciones de la fase 1"},
            {"name": "phase2_top_n", "description": "Top N resultados a refinar en fase 2"},
            {"name": "phase2_granularity", "description": "Granularidad del refinamiento"},
        ],
    },
}


def get_optimizers() -> Dict[str, Dict[str, Any]]:
    return _OPTIMIZERS


def get_optimizer(optimizer_id: str) -> Optional[Dict[str, Any]]:
    return _OPTIMIZERS.get(optimizer_id)
