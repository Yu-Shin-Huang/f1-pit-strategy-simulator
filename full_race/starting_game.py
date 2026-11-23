"""Simultaneous starting-tyre game with explicit, inspectable public beliefs."""
from dataclasses import dataclass
from itertools import product
from functools import lru_cache
import math
import random

from full_race.game_evaluation import JointActionEvaluator
from full_race.models import (CarPerformanceParameters, DriverPaceMode,
                              SelectStartingTire, StayOut, create_initial_state)
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import recover_all_plans
from full_race.seeding import derive_seed


@lru_cache(maxsize=16)
def starting_plans(config, performance):
    return recover_all_plans(FullRaceOptimizer(config, performance)).plans


def reactive_start(plans, seed, car_id, tolerance=2.0):
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError('starting time tolerance must be finite and nonnegative')
    best = min(plan.predicted_total_time for plan in plans)
    eligible = tuple(plan for plan in plans if plan.predicted_total_time <= best+tolerance+1e-9)
    stream = derive_seed(seed, f'controller/reactive_start/{car_id}')
    return random.Random(stream).choice(eligible), eligible, stream


@dataclass(frozen=True)
class StartingGameRow:
    starts: tuple[str, ...]
    costs: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class StartingGameAnalysis:
    order: tuple[str, ...]
    rows: tuple[StartingGameRow, ...]
    equilibria: tuple[tuple[str, ...], ...]
    selected: tuple[str, ...]
    method: str
    belief: str = ('All rivals are modeled as strategic nominal cars, opening pace Normal; '
                   'one joint opening lap then existing continuation. Actual starts remain hidden.')


@lru_cache(maxsize=8)
def solve_starting_game(config, grid, performance=None):
    """Public grid only; no opponent selections, controller identities or RNG draws."""
    order = tuple(car for car, _ in grid)
    elapsed = dict(grid)
    nominal = performance or CarPerformanceParameters()
    plans = starting_plans(config, nominal)
    options = tuple(plan.starting_tire_set_id for plan in plans)
    evaluator = JointActionEvaluator(config, {car: nominal for car in order})
    rows = []
    for starts in product(options, repeat=len(order)):
        states = {car: create_initial_state(config, SelectStartingTire(tire))
                  for car, tire in zip(order, starts)}
        payoff = evaluator.evaluate(order, states, elapsed,
                                    {car: StayOut(DriverPaceMode.NORMAL) for car in order})
        positions, times = dict(payoff.expected_positions), dict(payoff.expected_times)
        rows.append(StartingGameRow(starts, tuple((round(positions[car], 12), round(times[car], 9))
                                                 for car in order)))
    return resolve_starting_rows(order, tuple(rows))


def resolve_starting_rows(order, rows):
    lookup = {row.starts: row for row in rows}
    regrets = {}
    equilibria = []
    for row in rows:
        gains = []
        for index in range(len(order)):
            alternatives = [candidate.costs[index] for candidate in rows
                            if all(a == b for j, (a, b) in enumerate(zip(candidate.starts, row.starts))
                                   if j != index)]
            best = min(alternatives)
            # Lexicographic costs: time matters only when positions tie.
            gains.append((max(0., row.costs[index][0]-best[0]),
                          max(0., row.costs[index][1]-best[1]) if row.costs[index][0] == best[0] else 0.))
        regrets[row.starts] = max(gains)
        if not any(gain > (0., 0.) for gain in gains):
            equilibria.append(row.starts)
    # Public grid-order convention selects among equilibria without seeing starts.
    selected = min(equilibria) if equilibria else min(lookup, key=lambda s: (regrets[s], s))
    return StartingGameAnalysis(tuple(order), tuple(rows), tuple(equilibria), selected,
                                'pure Nash; public lexicographic tie convention' if equilibria else
                                'minimum maximum unilateral regret fallback; NOT Nash or a mixed equilibrium')
