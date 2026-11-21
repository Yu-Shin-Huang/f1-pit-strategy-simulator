"""Re-audit saved full-race evidence with current code and replay every race."""
import json
from pathlib import Path
from full_race.evaluation_report import load_batch_evidence,audit_race,batch_statistics
from full_race.passing_report import verify_passing_replay


def main(directory='reports/phase6_6'):
    directory=Path(directory)
    evidence=[]
    for path in sorted(directory.glob('*/races.json.gz')):
        batch=load_batch_evidence(path)
        errors=[]
        for race in batch.races:
            try:
                audit_race(race)
                replay=verify_passing_replay(race.config,race.entries,dict(race.starting_tires),race.lap_history)
                if not replay.complete_race:
                    raise ValueError('incomplete replay')
            except Exception as error:
                errors.append(f'{race.seed}/{race.assignment}: {error}')
        statistics=batch_statistics(batch)
        saved=json.loads((path.parent/'statistics.json').read_text())
        # JSON converts tuples and integer keys; compare the canonical JSON form.
        if json.loads(json.dumps(statistics))!=saved:
            errors.append('saved statistics do not recompute')
        evidence.append(dict(scenario=path.parent.name,races=len(batch.races),errors=errors))
        print(f'{path.parent.name}: {len(batch.races)} races, {len(errors)} errors',flush=True)
    (directory/'saved_evidence_audit.json').write_text(json.dumps(evidence,indent=2)+'\n')
    if any(item['errors'] for item in evidence):
        raise SystemExit(1)
    return evidence


if __name__=='__main__':
    main()
