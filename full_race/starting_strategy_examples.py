"""Full-distance examples for mixed and all-game starting policies."""
from dataclasses import replace
from pathlib import Path
import json

from full_race.phase_six_evaluation import full_distance_experiment, scenario_experiments
from full_race.monte_carlo import run_batch
from full_race.evaluation_report import save_batch_evidence, audit_race, load_batch_evidence
from full_race.passing_report import verify_passing_replay


def main():
    root = Path('reports/starting_strategy')
    root.mkdir(parents=True, exist_ok=True)
    lines = ['# Starting strategy examples', '',
             'Original tyre parameters; 61 laps; reactive threshold 2 seconds. '
             'Starting-game beliefs model strategic nominal rivals, not their actual '
             'controller types or private draws. Opening pace Normal; one joint opening '
             'lap followed by existing continuation. No full future battle rollout.', '',
             '| Scenario | Seed | Controllers (cars 1/2/3) | Starts | Finish order | Winner margin s |',
             '|---|---|---|---|---|---:|']
    assignments = (('game', 'fixed', 'reactive'), ('game', 'game', 'game'))
    scenarios = [('stochastic', full_distance_experiment((42, 43))),
                 ('multiple', replace(dict(scenario_experiments())['multiple'], seeds=(42, 43)))]
    for name, experiment in scenarios:
        batch = run_batch(replace(experiment, assignments=assignments),
                          progress=lambda race: print(name, race.seed, race.assignment, race.error or 'complete', flush=True))
        if batch.failures:
            raise RuntimeError(str([race.error for race in batch.failures]))
        for race in batch.races:
            audit_race(race)
        save_batch_evidence(batch, root/name)
        saved = load_batch_evidence(root/name/'races.json.gz')
        for race in saved.races:
            audit_race(race)
            if not verify_passing_replay(race.config, race.entries, dict(race.starting_tires),
                                         race.lap_history).complete_race:
                raise RuntimeError('saved race did not replay to completion')
        for index, race in enumerate(batch.races):
            starts = ', '.join(f'{car}: {start.set_id}' for car, start in race.starting_tires)
            cars = race.result.environment_result.final_classification.ordered_cars
            lines.append(f'| {name} | {race.seed} | {"/".join(race.assignment)} | {starts} | '
                         f'{" → ".join(car.car_id for car in cars)} | {cars[1].gap_to_leader:.3f} |')
            for car, analysis, metadata in race.starting_analyses:
                if analysis is None:
                    continue
                text = [f'# Starting game: {name}, seed {race.seed}, car {car}', '',
                        f'Belief: {analysis.belief}', '', f'Method: {analysis.method}', '',
                        f'Order: {analysis.order}; selected joint profile: {analysis.selected}', '',
                        f'Pure equilibria: {analysis.equilibria}', '',
                        '| Joint starts | Costs in grid order (position, race seconds) |', '|---|---|']
                text += [f'| {row.starts} | {row.costs} |' for row in analysis.rows]
                (root/name/f'starting_game_{index:03d}_car_{car}.md').write_text('\n'.join(text)+'\n')
    (root/'summary.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines), flush=True)


if __name__ == '__main__':
    main()
