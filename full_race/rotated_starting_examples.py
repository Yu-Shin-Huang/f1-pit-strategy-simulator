"""Matched-seed rotations and grid-position statistics for current starting policies."""
from collections import defaultdict
from dataclasses import replace
from pathlib import Path
import json
import argparse
import math

from full_race.monte_carlo import MIXED_ASSIGNMENTS, run_batch
from full_race.phase_six_evaluation import full_distance_experiment, scenario_experiments
from full_race.evaluation_report import audit_race, save_batch_evidence, load_batch_evidence
from full_race.passing_report import verify_passing_replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stochastic-only', action='store_true')
    parser.add_argument('--seeds', type=int, help='Use seeds 0 through N-1 instead of 42/43')
    parser.add_argument('--output', default='reports/rotated_starting_strategy')
    parser.add_argument('--baseline', action='store_true', help='Replace game with baseline-adaptive in each rotation')
    parser.add_argument('--reaction-time', type=float, help='Override pit commitment visibility threshold, in seconds')
    args = parser.parse_args()
    if args.seeds is not None and args.seeds < 1:
        parser.error('--seeds must be positive')
    if args.reaction_time is not None and (not math.isfinite(args.reaction_time) or args.reaction_time < 0):
        parser.error('--reaction-time must be finite and nonnegative')
    seeds = tuple(range(args.seeds)) if args.seeds is not None else (42, 43)
    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=True)
    groups = defaultdict(list)
    rows = []
    audit_count = 0
    assignments = (tuple(tuple('baseline' if kind == 'game' else kind for kind in assignment)
                         for assignment in MIXED_ASSIGNMENTS) if args.baseline else MIXED_ASSIGNMENTS)
    strategies = ('baseline', 'fixed', 'reactive') if args.baseline else ('game', 'fixed', 'reactive')
    deviations = []
    scenarios = [('stochastic', full_distance_experiment(seeds))]
    if not args.stochastic_only:
        scenarios.append(('multiple', replace(dict(scenario_experiments())['multiple'], seeds=seeds)))
    for name, experiment in scenarios:
        if args.reaction_time is not None:
            experiment = replace(experiment, config=replace(experiment.config,
                                pit_reaction_time_seconds=args.reaction_time))
        batch = run_batch(replace(experiment, assignments=assignments), progress=lambda race:
                          print(name, race.seed, '/'.join(race.assignment), race.error or 'complete', flush=True))
        if batch.failures:
            raise RuntimeError(str([race.error for race in batch.failures]))
        save_batch_evidence(batch, root/name)
        saved = load_batch_evidence(root/name/'races.json.gz')
        timelines = {}
        for race in saved.races:
            audit_race(race)
            assert verify_passing_replay(race.config, race.entries, dict(race.starting_tires),
                                         race.lap_history).complete_race
            timeline = tuple(lap.car_results[0].record.race_control_state for lap in race.lap_history)
            assert timeline == timelines.setdefault(race.seed, timeline), 'unmatched event timeline'
            audit_count += 1
            for car, history in race.adaptation_histories:
                if not history:
                    continue
                pit_rows = [row for row in history if row['stage'] == 'PIT']
                followed = sum(not row['deviated_from_reference'] for row in pit_rows)
                deviations.append(dict(scenario=name, seed=race.seed, assignment=race.assignment,
                    car=car, follows_reference_laps=followed,
                    deviates_reference_laps=len(pit_rows)-followed,
                    differs_original_fixed_laps=sum(not row['follows_original_fixed'] for row in pit_rows),
                    decisions=history))
                from full_race.baseline_adaptive import format_adaptation_trace
                detail = format_adaptation_trace(history,
                    f'Baseline decisions: {name}, seed {race.seed}, car {car}; grid {race.assignment}')
                (root/name/f"decisions_seed_{race.seed}_{'_'.join(race.assignment)}.md").write_text(detail)
            grid = sorted(enumerate(race.entries), key=lambda item: (item[1].initial_time_offset, item[0]))
            for position, (index, entry) in enumerate(grid, 1):
                finish = race.result.environment_result.final_classification.for_car(entry.car_id).position
                for scenario in (name, 'combined'):
                    groups[(scenario, race.assignment[index], position)].append(finish)
            cars = race.result.environment_result.final_classification.ordered_cars
            rows.append(dict(scenario=name, seed=race.seed, assignment=race.assignment,
                             starts={car: action.set_id for car, action in race.starting_tires},
                             finish=[car.car_id for car in cars]))
        for seed in experiment.seeds:
            assert {race.assignment for race in saved.races if race.seed == seed} == set(assignments)
    lines = ['# Average finishing position by strategy and starting grid', '',
             f'{len(seeds)*6*len(scenarios)} full 61-lap races: six strategy rotations × seeds {seeds} '
             f'× {len(scenarios)} scenario(s). '
             'Original tyre parameters and current starting policies; reactive tolerance 2 seconds. '
             f'Pit commitment visibility threshold: {experiment.config.pit_reaction_time_seconds:g} seconds. '
             'Each seed has the same race-control timeline across all six rotations. '
             'Passing/traffic opportunities depend on decisions and need not match. '
             f'Lower average position is better. Each scenario/grid/strategy cell contains '
             f'{len(seeds)*2} observations from {len(seeds)} seed groups. '
             'Rotations within a seed are dependent observations.', '',
             '| Scenario | Strategy | Start P1 | Start P2 | Start P3 | Overall |',
             '|---|---|---:|---:|---:|---:|']
    statistics = []
    for scenario in ('combined',) + tuple(name for name, _ in scenarios):
        for strategy in strategies:
            columns, all_positions = [], []
            for grid in (1, 2, 3):
                values = groups[(scenario, strategy, grid)]
                assert len(values) == len(seeds)*2*(len(scenarios) if scenario == 'combined' else 1)
                columns.append(f'{sum(values)/len(values):.3f} (n={len(values)})')
                all_positions.extend(values)
                statistics.append(dict(scenario=scenario, strategy=strategy, grid=grid,
                                       count=len(values), average_position=sum(values)/len(values),
                                       position_counts={str(p): values.count(p) for p in (1, 2, 3)}))
            lines.append(f'| {scenario} | {strategy} | ' + ' | '.join(columns)
                         + f' | {sum(all_positions)/len(all_positions):.3f} |')
    lines += ['', '## Executed assignments', '', '| Scenario | Seed | P1/P2/P3 strategies | Starts by car | Finish order |',
              '|---|---|---|---|---|']
    for row in rows:
        lines.append(f"| {row['scenario']} | {row['seed']} | {'/'.join(row['assignment'])} | "
                     f"{row['starts']} | {' → '.join(row['finish'])} |")
    if deviations:
        lines += ['', '## Baseline-adaptive decision counts', '',
                  'Reference is rebuilt from actual state after a deviation. Counts compare '
                  'executed pace and pit action against the reference in force on that lap. '
                  'Full stage-by-stage payoffs, visibility and original-fixed comparisons are '
                  'saved in adaptation_decisions.json. Position threshold 0.05; tied-position '
                  'time threshold 0.5 seconds.', '',
                  '| Seed | P1/P2/P3 | Baseline car | Follow reference laps | Deviate reference laps | Different from original fixed laps |',
                  '|---|---|---|---:|---:|---:|']
        for item in deviations:
            lines.append(f"| {item['seed']} | {'/'.join(item['assignment'])} | {item['car']} | "
                         f"{item['follows_reference_laps']} | {item['deviates_reference_laps']} | "
                         f"{item['differs_original_fixed_laps']} |")
        (root/'adaptation_decisions.json').write_text(json.dumps(deviations, indent=2)+'\n')
    (root/'summary.md').write_text('\n'.join(lines)+'\n')
    (root/'grid_statistics.json').write_text(json.dumps(statistics, indent=2)+'\n')
    (root/'saved_evidence_audit.json').write_text(json.dumps(dict(races=audit_count, passed=True,
        complete_rotations=True, matched_control_timelines=True), indent=2)+'\n')
    print('\n'.join(lines[:18]), flush=True)


if __name__ == '__main__':
    main()
