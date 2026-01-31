"""
Composite Optimizer: Two-phase optimization combining exploration and refinement.

Based on BO-CMAES research, this optimizer uses:
- Phase 1 (Exploration): Random Search or Genetic Algorithm for broad exploration
- Phase 2 (Refinement): Bayesian Optimization initialized with top-K candidates from Phase 1

This approach leverages the strengths of both methods:
- Random/Genetic: Good at exploring large parameter spaces quickly
- Bayesian: Efficient at refining promising regions with limited evaluations
"""

import time
import numpy as np
import pandas as pd
import logging
from typing import Callable, Optional, List, Dict, Any

from .optimization_types import OptimizationResult, ParameterSpace
from .random_search import random_search, _generate_random_params
from .bayesian import bayesian_optimization
from .genetic import genetic_algorithm

logger = logging.getLogger(__name__)


def composite_optimization(
    self,
    n_total: int = 100,
    exploration_ratio: float = 0.6,
    exploration_method: str = 'random',
    top_k_seeds: int = 5,
    verbose: bool = True,
    progress_callback: Optional[Callable[[int, int], None]] = None,
    n_jobs: int = -1,
) -> OptimizationResult:
    """
    Composite Optimization: Two-phase approach combining exploration and refinement.

    Phase 1 (Exploration): Uses Random Search or Genetic Algorithm to broadly
    explore the parameter space and identify promising regions.

    Phase 2 (Refinement): Uses Bayesian Optimization, initialized with the
    top-K best candidates from Phase 1, to efficiently refine the search.

    Args:
        n_total: Total number of evaluations across both phases
        exploration_ratio: Fraction of evaluations for exploration phase (0.4-0.8)
        exploration_method: Method for Phase 1 ('random' or 'genetic')
        top_k_seeds: Number of best candidates from Phase 1 to seed Phase 2
        verbose: Show progress messages
        progress_callback: Callback for progress reporting (current, total)
        n_jobs: Number of parallel workers (-1 = auto)

    Returns:
        OptimizationResult with best parameters and all results from both phases

    Example:
        >>> result = optimizer.composite_optimization(
        ...     n_total=100,
        ...     exploration_ratio=0.6,  # 60 random, 40 bayesian
        ...     exploration_method='random',
        ...     top_k_seeds=5
        ... )
    """
    start_time = time.time()

    # Validate parameters
    exploration_ratio = max(0.3, min(0.8, exploration_ratio))
    top_k_seeds = max(1, min(top_k_seeds, 10))

    # Calculate iterations for each phase
    n_exploration = int(n_total * exploration_ratio)
    n_refinement = n_total - n_exploration

    # Ensure minimum iterations for each phase
    n_exploration = max(n_exploration, 10)
    n_refinement = max(n_refinement, 10)

    if verbose:
        print("\n" + "=" * 70)
        print("COMPOSITE OPTIMIZATION (TWO-PHASE)")
        print("=" * 70)
        print(f"Total evaluations: {n_total}")
        print(f"Phase 1 ({exploration_method}): {n_exploration} evaluations ({exploration_ratio*100:.0f}%)")
        print(f"Phase 2 (bayesian): {n_refinement} evaluations ({(1-exploration_ratio)*100:.0f}%)")
        print(f"Top-K seeds for Phase 2: {top_k_seeds}")
        print(f"Parallel workers: {n_jobs}")
        print("=" * 70)
        print()

    # Track overall progress
    total_completed = [0]

    def phase1_progress(current: int, total: int):
        total_completed[0] = current
        if progress_callback:
            progress_callback(current, n_total)

    def phase2_progress(current: int, total: int):
        overall = n_exploration + current
        total_completed[0] = overall
        if progress_callback:
            progress_callback(overall, n_total)

    # ============ PHASE 1: EXPLORATION ============
    if verbose:
        print(f"[PHASE 1] Starting {exploration_method.upper()} exploration...")
        print("-" * 50)

    if exploration_method == 'genetic':
        # For genetic: calculate population and generations
        population_size = max(10, min(20, n_exploration // 5))
        max_generations = max(2, n_exploration // population_size)

        phase1_result = genetic_algorithm(
            self,
            population_size=population_size,
            max_generations=max_generations,
            verbose=verbose,
            progress_callback=phase1_progress,
            n_jobs=n_jobs,
        )
    else:  # random (default)
        phase1_result = random_search(
            self,
            n_iter=n_exploration,
            verbose=verbose,
            progress_callback=phase1_progress,
            n_jobs=n_jobs,
        )

    # Extract top-K candidates from Phase 1
    all_results_df = phase1_result.all_results
    if isinstance(all_results_df, pd.DataFrame) and 'score' in all_results_df.columns:
        # Sort by score descending and get top-K
        sorted_results = all_results_df.sort_values('score', ascending=False)
        top_k_results = sorted_results.head(top_k_seeds)

        # Extract parameters (exclude 'score' column)
        param_names = [p.name for p in self.parameter_space]
        top_k_params = []
        for _, row in top_k_results.iterrows():
            params = {name: row[name] for name in param_names if name in row}
            top_k_params.append(params)

        if verbose:
            print(f"\n[PHASE 1 COMPLETE] Best score: {phase1_result.best_score:.4f}")
            print(f"Top {len(top_k_params)} candidates selected for Phase 2")
            print()
    else:
        top_k_params = []
        if verbose:
            print("[WARNING] Could not extract top-K candidates, Phase 2 will start cold")

    # ============ PHASE 2: REFINEMENT ============
    if verbose:
        print(f"[PHASE 2] Starting BAYESIAN refinement...")
        print("-" * 50)

    # Pre-seed the cache with top-K results to inform Bayesian
    for params in top_k_params:
        params_tuple = tuple(sorted(params.items()))
        if params_tuple not in self.results_cache:
            # Evaluate and cache
            try:
                score = self._evaluate_parameters(params)
                self.results_cache[params_tuple] = score
            except Exception:
                pass

    # Calculate initial points for Bayesian
    # Use fewer initial points since we're seeding with good candidates
    n_initial = max(3, min(5, n_refinement // 10))

    phase2_result = bayesian_optimization(
        self,
        n_calls=n_refinement,
        n_initial_points=n_initial,
        verbose=verbose,
        progress_callback=phase2_progress,
        n_jobs=n_jobs,
    )

    # ============ COMBINE RESULTS ============
    # Determine best overall result
    if phase2_result.best_score >= phase1_result.best_score:
        best_params = phase2_result.best_params
        best_score = phase2_result.best_score
    else:
        best_params = phase1_result.best_params
        best_score = phase1_result.best_score

    # Combine all results from both phases
    all_results_combined = []

    # Add Phase 1 results
    if isinstance(phase1_result.all_results, pd.DataFrame):
        phase1_df = phase1_result.all_results.copy()
        phase1_df['phase'] = 1
        all_results_combined.append(phase1_df)

    # Add Phase 2 results
    if isinstance(phase2_result.all_results, pd.DataFrame):
        phase2_df = phase2_result.all_results.copy()
        phase2_df['phase'] = 2
        all_results_combined.append(phase2_df)

    if all_results_combined:
        combined_df = pd.concat(all_results_combined, ignore_index=True)
    else:
        combined_df = pd.DataFrame()

    optimization_time = time.time() - start_time

    if verbose:
        print("\n" + "=" * 70)
        print("COMPOSITE OPTIMIZATION COMPLETE")
        print("=" * 70)
        print(f"Total time: {optimization_time:.2f}s")
        print(f"Phase 1 best: {phase1_result.best_score:.4f}")
        print(f"Phase 2 best: {phase2_result.best_score:.4f}")
        print(f"Overall best: {best_score:.4f}")
        print(f"Best parameters: {best_params}")
        print("=" * 70)

    return OptimizationResult(
        best_params=best_params,
        best_score=best_score,
        all_results=combined_df,
        optimization_time=optimization_time,
        method=f'Composite ({exploration_method.capitalize()} + Bayesian)',
        iterations=n_exploration + n_refinement,
    )
