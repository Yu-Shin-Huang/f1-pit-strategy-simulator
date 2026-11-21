"""Reproducible nominal tyre sensitivity; never modifies production parameters."""
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path

from full_race.phase_six_evaluation import full_distance_experiment
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import recover_all_plans
from full_race.physics import tire_degradation


def main():
    base = full_distance_experiment().config
    # One-factor sweeps separate degradation, fresh-tyre pace and pit cost.
    cases = [('baseline', 1., 1., 1.)]
    cases += [(f'degradation_{x:g}', x, 1., 1.) for x in (.6, .8, 1.2, 1.5, 2.)]
    cases += [(f'pace_spread_{x:g}', 1., x, 1.) for x in (.5, 1.5, 2., 3.)]
    cases += [(f'pit_loss_{x:g}', 1., 1., x) for x in (.5, .75, 1.25)]
    cases += [('candidate', 1.2, 2., 1.)]
    cases += [('equal_warmup_diagnostic', 1., 1., 1.),
              ('candidate_equal_warmup_diagnostic', 1.2, 2., 1.)]
    rows = []
    for name, degradation, spread, pit in cases:
        config = replace(base, pit_loss=base.pit_loss * pit,
                         compound_models=tuple(replace(m, alpha=m.alpha * degradation,
                             beta=m.beta * degradation, pace_offset=m.pace_offset * spread)
                             for m in base.compound_models))
        if 'equal_warmup' in name:
            config = replace(config, compound_models=tuple(
                replace(m, warmup_profile=(.8, .3)) for m in config.compound_models))
        plans = recover_all_plans(FullRaceOptimizer(config)).plans
        best = min(p.predicted_total_time for p in plans)
        options = [dict(start=p.starting_compound.value, time=p.predicted_total_time,
                        deficit=p.predicted_total_time-best,
                        sequence=[c.value for c in p.compound_sequence],
                        pits=list(p.pit_laps),
                        pace=dict(Counter(lap.action.mode.value for lap in p.laps)))
                   for p in plans]
        rows.append(dict(case=name, degradation_multiplier=degradation,
                         pace_spread_multiplier=spread, pit_loss=config.pit_loss,
                         options=options,
                         tyre_pace={m.compound.value: {str(age): m.pace_offset+tire_degradation(m, age)
                             for age in (0, 10, 20, 30, 40)} for m in config.compound_models}))
        print(name, options, flush=True)
    directory = Path('reports/tyre_sensitivity')
    directory.mkdir(parents=True, exist_ok=True)
    (directory/'results.json').write_text(json.dumps(rows, indent=2)+'\n')
    lines = ['# Nominal tyre sensitivity', '',
             '61 laps; exact deterministic clean-air optimization with all pace modes. '
             'No SC/VSC, traffic, battles or sampled physics in these predictions. '
             'Each start is optimized separately. Production parameters are unchanged.', '',
             '| Case | Starting tyre | Gap to best (s) | Compound sequence | Pit laps |',
             '|---|---|---:|---|---|']
    for row in rows:
        for option in row['options']:
            lines.append(f"| {row['case']} | {option['start']} | {option['deficit']:.4f} | "
                         f"{' → '.join(option['sequence'])} | {option['pits']} |")
    (directory/'summary.md').write_text('\n'.join(lines)+'\n')


if __name__ == '__main__':
    main()
