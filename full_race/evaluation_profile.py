"""Profile one complete evaluation race; writes only project-local evidence."""
import cProfile
from dataclasses import replace
import json
from pathlib import Path
import pstats
import resource
import sys
from full_race.phase_six_evaluation import full_distance_experiment
from full_race.monte_carlo import run_batch


def main(directory='reports/phase6_6'):
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    experiment=replace(full_distance_experiment(),assignments=(('game','fixed','reactive'),))
    profiler=cProfile.Profile()
    batch=profiler.runcall(run_batch,experiment)
    statistics=pstats.Stats(profiler)
    totals={}
    for name in ('recover_all_plans','calculate_plan_pit_windows','choose_pace','choose_pit','verify_passing_replay'):
        totals[name]=sum(value[3] for key,value in statistics.stats.items() if key[2]==name)
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report=dict(profiled_total_seconds=statistics.total_tt,cumulative_seconds=totals,
                peak_process_rss_bytes=peak if sys.platform=='darwin' else peak*1024,
                failures=[race.error for race in batch.failures],
                note='Profiler overhead included; cumulative categories may overlap. RSS is peak for this dedicated process.')
    (directory/'runtime_profile.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
