"""Audit paired 1/2-second evidence and report threshold effects."""
from dataclasses import fields
from pathlib import Path
import gc
import json

from full_race.evaluation_report import load_batch_evidence


def compact_evidence(root):
    batch = load_batch_evidence(root/'stochastic/races.json.gz')
    result = {}
    for race in batch.races:
        result[(race.seed, race.assignment)] = dict(
            config={field.name: getattr(race.config, field.name) for field in fields(race.config)},
            entries=race.entries, starts=race.starting_tires,
            control=tuple(lap.car_results[0].record.race_control_state for lap in race.lap_history),
            actions=tuple(tuple(sorted((car.car_id, car.record.action) for car in lap.car_results)) for lap in race.lap_history))
    return result


def main():
    cases = [('original-game', Path('reports/starting_strategy_seeds_0_11'), Path('reports/game_reaction_2s')),
             ('baseline-adaptive', Path('reports/baseline_adaptive_seeds_0_11'), Path('reports/baseline_adaptive_reaction_2s'))]
    lines = ['# Matched reaction-threshold comparison', '',
             'Seeds 0–11; all six rotations; 61 laps; stochastic SC/VSC only; '
             'original tyre parameters and starting policies. Each matchup contains '
             'fixed/reactive plus the named third strategy. Each grid cell has 24 '
             'observations from 12 seed groups. Matchups are separate experiments.', '',
             '| Matchup | Strategy | Threshold s | Start P1 | Start P2 | Start P3 | Overall |',
             '|---|---|---:|---:|---:|---:|---:|']
    audits = []
    for name, old_root, new_root in cases:
        old = compact_evidence(old_root)
        gc.collect()
        new = compact_evidence(new_root)
        assert set(old) == set(new) and len(old) == 72
        changes = 0
        for key, before in old.items():
            after = new[key]
            difference = {field for field in before['config'] if before['config'][field] != after['config'][field]}
            assert difference == {'pit_reaction_time_seconds'}, difference
            assert before['config']['pit_reaction_time_seconds'] == 1
            assert after['config']['pit_reaction_time_seconds'] == 2
            assert before['entries'] == after['entries']
            assert before['starts'] == after['starts']
            assert before['control'] == after['control']
            changes += sum(a != b for lap_a, lap_b in zip(before['actions'], after['actions'])
                           for a, b in zip(lap_a, lap_b))
        audits.append(dict(matchup=name, races=72, only_config_change='pit_reaction_time_seconds',
                           starts_matched=True, event_timelines_matched=True, changed_car_lap_actions=changes))
        for root, threshold in ((old_root, 1), (new_root, 2)):
            statistics = json.loads((root/'grid_statistics.json').read_text())
            strategies = ('game', 'fixed', 'reactive') if name == 'original-game' else ('baseline', 'fixed', 'reactive')
            for strategy in strategies:
                values = sorted((row for row in statistics if row['scenario'] == 'stochastic' and row['strategy'] == strategy),
                                key=lambda row: row['grid'])
                assert len(values) == 3 and all(row['count'] == 24 for row in values)
                means = [row['average_position'] for row in values]
                lines.append(f'| {name} | {strategy} | {threshold} | ' + ' | '.join(f'{mean:.3f}' for mean in means)
                             + f' | {sum(means)/3:.3f} |')
        del old, new
        gc.collect()
    root = Path('reports/reaction_comparison')
    root.mkdir(parents=True, exist_ok=True)
    (root/'summary.md').write_text('\n'.join(lines)+'\n')
    (root/'paired_audit.json').write_text(json.dumps(audits, indent=2)+'\n')
    print('\n'.join(lines))
    print(json.dumps(audits, indent=2))


if __name__ == '__main__':
    main()
