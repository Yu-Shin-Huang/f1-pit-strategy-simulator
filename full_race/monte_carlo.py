"""Matched-seed full races with retained evidence; no persistent export required."""
from dataclasses import dataclass, field, replace
from itertools import permutations
import math
from time import perf_counter

from full_race.controllers import (FixedPlanRaceController, PlanAwareReactiveController,
                                   MultiCarRaceRunner, ControlledRaceResult)
from full_race.game_team import GameTheoryTeamController
from full_race.game_team_examples import game_team_config
from full_race.models import FullRaceConfig, RaceControlMode, CarPerformanceParameters, SelectStartingTire
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment, MultiCarLapResult
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import recover_all_plans
from full_race.pit_windows import calculate_plan_pit_windows
from full_race.passing_report import verify_passing_replay
from full_race.seeding import derive_seed
from full_race.agent_contract import AgentConfig

CONTROLLERS = ('game', 'fixed', 'reactive')
MIXED_ASSIGNMENTS = tuple(permutations(('game', 'fixed', 'reactive')))


@dataclass(frozen=True)
class BatchExperiment:
    config: FullRaceConfig
    entries: tuple[CarEntry, ...]
    seeds: tuple[int, ...]
    assignments: tuple[tuple[str, ...], ...] = MIXED_ASSIGNMENTS
    verify_replay: bool = True
    reactive_start_tolerance: float = 2.0
    pi_settings: AgentConfig | None = None
    pi_backend: str = 'mock'
    pi_profiles: tuple[str, ...] = ('neutral','neutral','neutral')
    pi_faults: tuple = ()

    def __post_init__(self):
        from full_race.agent_planning import PROFILES
        if self.pi_backend not in ('mock','sdk_fake'):
            raise ValueError('only free fake Pi backends are supported')
        if len(self.pi_profiles) != 3 or any(profile not in PROFILES for profile in self.pi_profiles):
            raise ValueError('invalid Pi profile assignment')
        if not math.isfinite(self.reactive_start_tolerance) or self.reactive_start_tolerance < 0:
            raise ValueError('reactive start tolerance must be finite and nonnegative')
        object.__setattr__(self, 'entries', tuple(self.entries))
        object.__setattr__(self, 'seeds', tuple(self.seeds))
        object.__setattr__(self, 'assignments', tuple(tuple(item) for item in self.assignments))
        if len(self.entries) != 3 or len({entry.car_id for entry in self.entries}) != 3:
            raise ValueError('batch requires three unique car identities')
        if not self.seeds or len(set(self.seeds)) != len(self.seeds):
            raise ValueError('batch seeds must be nonempty and unique')
        for seed in self.seeds:
            derive_seed(seed, 'validation')
        if not self.assignments or len(set(self.assignments)) != len(self.assignments):
            raise ValueError('assignments must be nonempty and unique')
        if any(len(item) != 3 or any(kind not in CONTROLLERS + ('baseline','pi_fake') for kind in item) for item in self.assignments):
            raise ValueError('assignments need three supported controller kinds')
        if any(entry.performance != self.entries[0].performance or
               entry.retirement_risk != self.entries[0].retirement_risk for entry in self.entries):
            raise ValueError('comparison requires equal nominal performance and retirement risk')


@dataclass(frozen=True)
class BatchRace:
    seed: int
    assignment: tuple[str, ...]
    config: FullRaceConfig
    entries: tuple[CarEntry, ...]
    starting_tires: tuple[tuple[str, SelectStartingTire], ...]
    result: ControlledRaceResult | None
    lap_history: tuple[MultiCarLapResult, ...]
    decision_log: tuple
    payoff_histories: tuple
    replay_verified: bool
    error: str | None
    elapsed_seconds: float = field(compare=False)
    starting_analyses: tuple = ()
    adaptation_histories: tuple = ()
    agent_histories: tuple = ()
    sdk_histories: tuple = ()
    agent_runtime: tuple = field(default=(),compare=False)


@dataclass(frozen=True)
class ControllerSummary:
    controller: str
    starts: int
    wins: int
    dnfs: int
    legal_finishes: int
    illegal_finishes: int
    average_position: float | None
    average_finishing_time: float | None


@dataclass(frozen=True)
class BatchResult:
    experiment: BatchExperiment
    races: tuple[BatchRace, ...]

    @property
    def failures(self):
        return tuple(race for race in self.races if race.error is not None)

    @property
    def all_dnf_races(self):
        return sum(all(car.retired for _, car in race.result.environment_result.cars)
                   for race in self.races if race.error is None)

    def summarize(self):
        summaries = []
        kinds = CONTROLLERS + (('baseline',) if any('baseline' in race.assignment for race in self.races) else ())
        if any('pi_fake' in race.assignment for race in self.races): kinds += ('pi_fake',)
        for kind in kinds:
            positions, times = [], []
            wins = dnfs = legal = illegal = 0
            for race in self.races:
                # Failed runs stay in the batch and are reported separately;
                # partial classifications never enter successful-run metrics.
                if race.error is not None:
                    continue
                result = race.result.environment_result
                for entry, assigned in zip(race.entries, race.assignment):
                    if assigned != kind:
                        continue
                    car = result.for_car(entry.car_id)
                    position = result.final_classification.for_car(entry.car_id).position
                    positions.append(position)
                    dnfs += car.retired
                    legal += car.legal_finish
                    illegal += not car.retired and not car.legal_finish
                    wins += position == 1 and car.legal_finish and not car.retired
                    if not car.retired:
                        times.append(car.total_time)
            summaries.append(ControllerSummary(kind, len(positions), wins, dnfs, legal, illegal,
                math.fsum(positions) / len(positions) if positions else None,
                math.fsum(times) / len(times) if times else None))
        return tuple(summaries)


def default_experiment(seeds=tuple(range(10)), laps=8):
    base = game_team_config(laps)
    # Explicitly turn off the scripted VSC so public Markov probabilities drive
    # full-race event sampling. Master seeds are supplied separately per race.
    config = replace(base, race_control_mode=RaceControlMode.MARKOV,
                     race_control_events=(), race_control_seed=0,
                     passing=replace(base.passing, seed=0),
                     background_traffic=replace(base.background_traffic, seed=0))
    entries = tuple(CarEntry(str(index), f'Car {index}', CarPerformanceParameters(), offset)
                    for index, offset in ((1, 0), (2, .25), (3, .4)))
    return BatchExperiment(config, entries, tuple(seeds))


def run_batch(experiment, progress=None, lap_progress=None, pi_transport_factory=None,
              checkpoint_dir=None, resume=False):
    records = []
    # Immutable nominal plans/windows may be reused; mutable controllers and
    # environments are always fresh. Fixed uses the fastest nominal start;
    # game/reactive select their starts privately before runner reset.
    plans = recover_all_plans(FullRaceOptimizer(experiment.config, experiment.entries[0].performance)).plans
    plan = min(plans, key=lambda candidate: candidate.predicted_total_time)
    windows = (calculate_plan_pit_windows(experiment.config, plan)
               if any('reactive' in assignment for assignment in experiment.assignments) else None)
    for seed in experiment.seeds:
        config = replace(experiment.config, race_seed=seed, race_control_seed=0,
                         passing=replace(experiment.config.passing, seed=0),
                         background_traffic=replace(experiment.config.background_traffic, seed=0))
        for assignment in experiment.assignments:
            checkpoint = None
            if checkpoint_dir is not None:
                import hashlib
                import json
                from pathlib import Path
                from full_race.agent_checkpoint import RaceCheckpoint, canonical
                sources = sorted(Path(__file__).parent.glob('*.py')) + sorted((Path(__file__).parent.parent/'scripts').glob('*.mjs'))
                identity = hashlib.sha256(json.dumps(canonical((experiment, seed, assignment)),sort_keys=True).encode()
                    + b''.join(path.read_bytes() for path in sources)).hexdigest()
                checkpoint = RaceCheckpoint(Path(checkpoint_dir)/f'{seed}_{"_".join(assignment)}', identity, resume=resume)
            start = perf_counter()
            environment = MultiCarRaceEnvironment(config, experiment.entries)
            teams = []
            for index,(entry, kind) in enumerate(zip(experiment.entries, assignment)):
                if kind == 'game':
                    team = GameTheoryTeamController(entry.car_id, config, plan)
                elif kind == 'baseline':
                    from full_race.baseline_adaptive import BaselineAdaptiveController
                    team = BaselineAdaptiveController(entry.car_id, config, plan)
                elif kind == 'fixed':
                    team = FixedPlanRaceController(entry.car_id, plan, strict_wear=False)
                elif kind == 'pi_fake':
                    from full_race.agent_controller import OfflineAgentController
                    from full_race.agent_contract import MockTransport
                    from full_race.pi_transport import PiSdkTransport
                    settings = replace(experiment.pi_settings or AgentConfig(pre_race_planning=True,memory_enabled=True,timeout_seconds=3),
                                       profile=experiment.pi_profiles[index])
                    transport = (pi_transport_factory(entry.car_id,settings) if pi_transport_factory else
                        PiSdkTransport(faults=dict(experiment.pi_faults)) if experiment.pi_backend=='sdk_fake' else
                        MockTransport(dict(experiment.pi_faults)))
                    if checkpoint is not None:
                        if getattr(transport, 'paid', True):
                            from full_race.pi_live import AuthorizedPiTransport
                            if not isinstance(transport, AuthorizedPiTransport):
                                raise ValueError('checkpoint paid backend must use authorized adapter')
                            transport.recovery = checkpoint
                        else:
                            from full_race.agent_checkpoint import CheckpointTransport
                            transport = CheckpointTransport(transport, checkpoint, entry.car_id)
                    team = OfflineAgentController(entry.car_id,config,plan,transport,settings)
                else:
                    team = PlanAwareReactiveController(entry.car_id, config, windows,
                                                       experiment.reactive_start_tolerance)
                teams.append(team)
            runner = MultiCarRaceRunner(environment, tuple(teams))
            if checkpoint is not None:
                for team in teams:
                    if hasattr(team, 'transport'):
                        team.checkpoint_before_decision = lambda stage, lap, car=team.car_id: checkpoint.snapshot(
                            f'before_{car}_{stage}_{lap}', environment, runner.decision_log)
            result, error, verified = None, None, False
            starts = ()
            try:
                runner.start()
                if checkpoint is not None:
                    checkpoint.snapshot('started', environment, runner.decision_log)
                starts = tuple((record.car_id,record.action) for record in runner.decision_log if record.lap is None)
                while not environment.finished:
                    lap_result = runner.step()
                    if checkpoint is not None:
                        checkpoint.snapshot(f'lap_{len(environment.history)}', environment, runner.decision_log)
                    if lap_progress:
                        lap_progress(seed, assignment, lap_result)
                result = ControlledRaceResult(environment.result(), runner.decision_log)
                if any(not car.retired and not car.legal_finish for _, car in result.environment_result.cars):
                    raise ValueError('non-retired car finished with illegal tyre strategy')
                if experiment.verify_replay:
                    verified = verify_passing_replay(config, experiment.entries, dict(starts), environment.history).complete_race
                    if not verified:
                        raise ValueError('incomplete action replay')
                for team in teams:
                    car = result.environment_result.for_car(team.car_id)
                    if car.retired and any(record.car_id == team.car_id and record.lap is not None
                                          and record.lap > car.retirement_lap for record in runner.decision_log):
                        raise ValueError('decision requested after DNF')
                if checkpoint is not None:
                    checkpoint.finish()
            except Exception as exception:
                error = f'{type(exception).__name__}: {exception}'
            finally:
                for team in teams:
                    if hasattr(getattr(team,'transport',None),'close'): team.transport.close()
            record = BatchRace(seed, assignment, config, experiment.entries, starts, result,
                               environment.history, runner.decision_log,
                               tuple((team.car_id, getattr(team, 'payoff_history', ())) for team in teams),
                               verified, error, perf_counter() - start,
                               tuple((team.car_id, getattr(team, 'starting_analysis', None),
                                      getattr(team, 'starting_choice_metadata', None)) for team in teams),
                               tuple((team.car_id, tuple(getattr(team, 'adaptation_history', ()))) for team in teams),
                               tuple((team.car_id,tuple(getattr(team,'records',()))) for team in teams),
                               tuple((team.car_id,tuple(getattr(getattr(team,'transport',None),'records',()))) for team in teams),
                               tuple((team.car_id,dict(latencies_seconds=list(getattr(getattr(team,'transport',None),'latencies_seconds',())))) for team in teams))
            records.append(record)
            if progress:
                progress(record)
    return BatchResult(experiment, tuple(records))


def format_batch(batch):
    lines = [f'Races: {len(batch.races)}; failures: {len(batch.failures)}; all-DNF: {batch.all_dnf_races}',
             'Metrics below include successful runs only; starts are car starts, including DNFs.',
             'Controller | Starts | Wins | DNF rate | Avg position (incl DNF) | Avg finisher time (s)']
    for item in batch.summarize():
        rate = f'{item.dnfs/item.starts:.1%}' if item.starts else 'n/a'
        position = f'{item.average_position:.3f}' if item.average_position is not None else 'n/a'
        time = f'{item.average_finishing_time:.3f}' if item.average_finishing_time is not None else 'n/a'
        lines.append(f'{item.controller} | {item.starts} | {item.wins} | {rate} | {position} | {time}')
    lines.extend(f'FAILED seed={race.seed} assignment={race.assignment}: {race.error}' for race in batch.failures)
    lines.append('Matched seeds preserve exogenous streams; action-dependent passing/traffic draws can diverge.')
    lines.append('Demonstration only; no statistical superiority claim. Distribution/CI analysis is Phase 6.6.')
    return '\n'.join(lines)


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seeds', type=int, default=10, help='seeds 0 through N-1')
    parser.add_argument('--laps', type=int, default=8)
    args = parser.parse_args()
    batch = run_batch(default_experiment(range(args.seeds), args.laps),
                      progress=lambda race: print(f'seed={race.seed} {race.assignment}: '
                                                  f'{race.error or "OK"} {race.elapsed_seconds:.3f}s', flush=True))
    print(format_batch(batch))
    if batch.failures:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
