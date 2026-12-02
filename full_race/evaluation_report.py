"""Audited observed coverage, seed-cluster statistics, and readable race evidence."""
from collections import Counter, defaultdict
from dataclasses import fields, is_dataclass
from enum import Enum
import gzip
import json
import math
from pathlib import Path
import random
import statistics

from full_race.models import Pit, RaceControlState, create_initial_state, legal_race_actions
from full_race.monte_carlo import CONTROLLERS
from full_race.passing import PassBranch
from full_race.passing_report import validate_passing_probabilities


def quantile(values, fraction):
    values = sorted(values)
    if not values:
        return None
    offset = (len(values)-1)*fraction
    left = int(offset)
    return values[left] + (values[min(left+1, len(values)-1)]-values[left])*(offset-left)


def distribution(values):
    values = tuple(values)
    if not values:
        return dict(n=0, mean=None, variance=None, p05=None, median=None, p95=None)
    if not all(math.isfinite(value) for value in values):
        raise ValueError('distribution requires finite values; exclude DNF gaps explicitly')
    return dict(n=len(values), mean=statistics.fmean(values),
                variance=statistics.variance(values) if len(values)>1 else None,
                p05=quantile(values, .05), median=quantile(values, .5), p95=quantile(values, .95))


def bootstrap_cluster_mean(values_by_seed, repetitions=2000, seed=771):
    """Percentile interval of seed means; assignment rotations stay together."""
    values = list(values_by_seed.values())
    if len(values) < 2:
        return None
    rng = random.Random(seed)
    estimates = [statistics.fmean(rng.choices(values, k=len(values))) for _ in range(repetitions)]
    return quantile(estimates, .025), quantile(estimates, .975)


def observed_coverage(batch):
    counts = Counter()
    timelines = {}
    for race in batch.races:
        if race.error:
            counts['failed_races'] += 1
            continue
        counts['completed_races'] += 1
        previous = RaceControlState.GREEN
        states = []
        for lap in race.lap_history:
            status = lap.car_results[0].record.race_control_state
            states.append(status.value)
            counts[f'{status.value}_laps'] += 1
            if status is not previous and status is not RaceControlState.GREEN:
                counts[f'{status.value}_starts'] += 1
            previous = status
            for selected in lap.passing_outcomes:
                counts['eligible_pass_attempts' if selected.assessment.eligible else 'excluded_pairs'] += 1
                if selected.applied_to_classification:
                    counts['successful_passes' if selected.branch is PassBranch.PASS else 'failed_passes'] += 1
            for car in lap.car_results:
                record = car.record
                counts['car_laps'] += 1
                counts['pit_stops'] += isinstance(record.action, Pit)
                counts[f'pace_{record.action.mode.value}'] += 1
                counts['dirty_air_car_laps'] += record.time_breakdown.dirty_air_loss > 0
                counts['clean_air_car_laps'] += record.time_breakdown.dirty_air_loss == 0 and status is RaceControlState.GREEN
                counts['warmup_car_laps'] += record.time_breakdown.warmup_loss > 0
                counts['traffic_encounters_resolved'] += record.time_breakdown.background_traffic_loss > 0
            counts['retirements'] += sum(draw.retired for draw in lap.retirement_draws)
        counts['GREEN_only_races'] += all(state == 'GREEN' for state in states)
        counts['races_with_VSC'] += 'VSC' in states
        counts['races_with_SAFETY_CAR'] += 'SAFETY_CAR' in states
        timelines.setdefault(race.seed, set()).add(tuple(states))
    return dict(counts= dict(sorted(counts.items())), distinct_seeds=len(timelines),
                unique_observed_seed_timelines=sum(len(values) for values in timelines.values()),
                note='Counts include assignment repetitions. Early all-DNF may truncate a seed timeline.')


def audit_race(race):
    """Independent recorded physics/protocol checks, including reduced fields."""
    if race.error or race.result is None:
        raise ValueError(f'cannot certify failed race: {race.error}')
    previous_times = {entry.car_id: entry.initial_time_offset for entry in race.entries}
    states = {car: create_initial_state(race.config,start) for car,start in race.starting_tires}
    performance = {entry.car_id: entry.performance for entry in race.entries}
    for sample in race.result.environment_result.physics_samples:
        performance[sample.car_id] = sample.apply(performance[sample.car_id])
    retired = set()
    for lap in race.lap_history:
        validate_passing_probabilities(race.config, lap)
        active = {entry.car_id for entry in race.entries} - retired
        if {car.car_id for car in lap.car_results} != active:
            raise ValueError('active car coverage mismatch')
        participants = Counter(car for selected in lap.passing_outcomes if selected.applied_to_classification
                               for car in (selected.attacker_id, selected.defender_id))
        if any(count > 1 for count in participants.values()):
            raise ValueError('multiple battles per car')
        for car in lap.car_results:
            record = car.record
            state,config = states[car.car_id],race.config
            if record.action not in legal_race_actions(config,state):
                raise ValueError('illegal action in saved execution')
            if state.effective_wear_units!=record.effective_wear_units_at_start or state.current_tire_age!=record.tire_age_at_start:
                raise ValueError('starting wear/age observation mismatch')
            model = config.compound_model(record.compound)
            actual = performance[car.car_id]
            wear = state.effective_wear_units/100
            degradation = (model.alpha*wear+model.beta*wear**2)*actual.degradation_multiplier
            warmup = (model.warmup_profile[state.warmup_step] if state.warmup_step<len(model.warmup_profile) else 0)*actual.warmup_multiplier
            if not math.isclose(record.time_breakdown.degradation_loss,degradation,abs_tol=1e-9):
                raise ValueError('degradation formula mismatch')
            if not math.isclose(record.time_breakdown.warmup_loss,warmup,abs_tol=1e-9):
                raise ValueError('warm-up formula mismatch')
            if not math.isclose(record.time_breakdown.car_pace_offset,actual.clean_air_pace_offset,abs_tol=1e-9):
                raise ValueError('sampled pace mismatch')
            controlled = record.race_control_state is not RaceControlState.GREEN
            parameters = config.vsc_parameters if record.race_control_state is RaceControlState.VSC else config.safety_car_parameters
            base_wear = max(1,round(100*parameters.tire_wear_multiplier)) if controlled else config.pace_mode_model(record.action.mode).wear_increment_units
            timing = next((item for item in lap.interaction_timings if item.car_id==car.car_id),None)
            if timing:
                fraction = config.track_interactions.primary_overtake_point_fraction
                exposure = fraction*timing.pre_following.strength+(1-fraction)*timing.post_following.strength
                expected_wear = round(base_wear*(1+exposure*config.track_interactions.maximum_dirty_air_wear_increase))
            else:
                expected_wear = base_wear+record.following_effect.added_wear_units
            if record.wear_increment_units!=expected_wear:
                raise ValueError('pace/control/dirty-air wear formula mismatch')
            expected_traffic = record.resolved_traffic.delay_on(record.race_control_state) if record.resolved_traffic else 0
            if not math.isclose(record.time_breakdown.background_traffic_loss,expected_traffic,abs_tol=1e-9):
                raise ValueError('background traffic loss mismatch')
            expected_time = record.time_breakdown.total_time + record.pit_loss-record.gap_compression_gain
            if not math.isclose(record.total_time, expected_time, abs_tol=1e-8):
                raise ValueError('timing components disagree')
            if not math.isclose(record.cumulative_time, previous_times[car.car_id]+record.total_time, abs_tol=1e-8):
                raise ValueError('elapsed timing disagrees')
            previous_times[car.car_id] = record.cumulative_time
            states[car.car_id] = record.resulting_state
            if not isinstance(record.action, Pit) and record.resulting_state.effective_wear_units != record.effective_wear_units_at_start+record.wear_increment_units:
                raise ValueError('wear accumulation disagrees')
            if record.race_control_state is not RaceControlState.GREEN and record.time_breakdown.dirty_air_loss:
                raise ValueError('dirty air applied during controlled lap')
        retired.update(event.car_id for event in lap.retirement_draws if event.retired)
        active_order = [car for car in lap.ending_classification.ordered_cars if not car.retired]
        for first, second in zip(active_order, active_order[1:]):
            if second.cumulative_elapsed_time < first.cumulative_elapsed_time-1e-8 or second.gap_to_car_ahead < 0:
                raise ValueError('invalid active classification')
    for entry in race.entries:
        car = race.result.environment_result.for_car(entry.car_id)
        decisions = [record for record in race.decision_log if record.car_id == entry.car_id and record.lap is not None]
        if len(decisions) != len(car.lap_history):
            raise ValueError('missing or post-DNF decision')
        if any(not decision.legal for decision in decisions):
            raise ValueError('illegal submitted action')
    for car_id, analyses in race.payoff_histories:
        for analysis in analyses:
            cost = lambda item: (round(item.outcome.position_for(car_id),12), round(item.outcome.time_for(car_id),9))
            baseline_car = dict(zip((entry.car_id for entry in race.entries), race.assignment))[car_id] == 'baseline'
            if not baseline_car and min(analysis.evaluations, key=cost).action != analysis.selected_action:
                raise ValueError('payoff choice is not a minimum')
            actual = race.lap_history[analysis.lap-1].for_car(car_id).record
            if dict(analysis.state_estimates)[car_id].effective_wear_units!=actual.effective_wear_units_at_start:
                raise ValueError('team own wear mismatch')
            for item in analysis.evaluations:
                branches=item.outcome.joint_branches
                if not math.isclose(math.fsum(branch.probability for branch in branches),1,abs_tol=1e-10):
                    raise ValueError('forecast probabilities do not sum to one')
                predicted=math.fsum(branch.probability*dict(branch.projected_times)[car_id] for branch in branches)
                if not math.isclose(predicted,item.outcome.time_for(car_id),abs_tol=1e-8):
                    raise ValueError('weighted payoff mismatch')
    for car_id, history in race.adaptation_histories:
        if history:
            expected_laps = len(race.result.environment_result.for_car(car_id).lap_history)
            if len(history) != 2*expected_laps or [row['stage'] for row in history] != ['PACE','PIT']*expected_laps:
                raise ValueError('missing or unordered baseline adaptation decisions')
        for item in history:
            if not item['follows_baseline']:
                dp = item['baseline_cost'][0]-item['selected_cost'][0]
                dt = item['baseline_cost'][1]-item['selected_cost'][1]
                if not (dp > item['position_threshold']+1e-12 or
                        abs(dp) <= 1e-12 and dt > item['time_threshold']+1e-9):
                    raise ValueError('baseline improvement gate violated')
            if item['stage'] == 'PIT':
                actual = race.lap_history[item['lap']-1].for_car(car_id).record.action
                if item['selected_action'] != repr(actual):
                    raise ValueError('adaptation log differs from executed action')
    return True


def batch_statistics(batch, repetitions=2000):
    coverage = observed_coverage(batch)
    # Drop whole incomplete seed groups for inference, while descriptive metrics
    # and failures remain visible. Never treat six permutations as six seeds.
    groups = defaultdict(list)
    for race in batch.races:
        groups[race.seed].append(race)
    complete = {seed: races for seed, races in groups.items()
                if len(races)==len(batch.experiment.assignments) and all(not race.error for race in races)}
    output = {}
    kinds = CONTROLLERS + (('baseline',) if any('baseline' in race.assignment for race in batch.races) else ())
    if any('pi_fake' in race.assignment for race in batch.races): kinds += ('pi_fake',)
    seed_positions = {kind: {} for kind in kinds}
    for kind in kinds:
        positions, times, gaps, wins, dnfs = [], [], [], [], []
        for race in batch.races:
            if race.error:
                continue
            for entry, assigned in zip(race.entries, race.assignment):
                if assigned != kind:
                    continue
                car = race.result.environment_result.for_car(entry.car_id)
                classified = race.result.environment_result.final_classification.for_car(entry.car_id)
                positions.append(classified.position)
                wins.append(int(classified.position==1 and car.legal_finish and not car.retired))
                dnfs.append(int(car.retired))
                if not car.retired and car.legal_finish:
                    times.append(car.total_time)
                    gaps.append(classified.gap_to_leader)
        win_by_seed = {}
        for seed, races in complete.items():
            values, victories = [], []
            for race in races:
                for entry, assigned in zip(race.entries, race.assignment):
                    if assigned == kind:
                        car = race.result.environment_result.for_car(entry.car_id)
                        position = race.result.environment_result.final_classification.for_car(entry.car_id).position
                        values.append(position)
                        victories.append(int(position==1 and car.legal_finish and not car.retired))
            if values:
                seed_positions[kind][seed] = statistics.fmean(values)
                win_by_seed[seed] = statistics.fmean(victories)
        output[kind] = dict(starts=len(positions), position_counts=dict(Counter(positions)),
                            position=distribution(positions), finisher_time=distribution(times),
                            finisher_gap=distribution(gaps), win_rate=statistics.fmean(wins) if wins else None,
                            dnf_rate=statistics.fmean(dnfs) if dnfs else None,
                            mean_position_95ci=bootstrap_cluster_mean(seed_positions[kind], repetitions),
                            win_rate_95ci=bootstrap_cluster_mean(win_by_seed, repetitions))
    paired = {}
    for other in ('fixed', 'reactive'):
        seeds = seed_positions['game'].keys() & seed_positions[other].keys()
        differences = {seed: seed_positions['game'][seed]-seed_positions[other][seed] for seed in seeds}
        paired[f'game_minus_{other}_mean_position'] = dict(
            seeds=len(differences), mean=statistics.fmean(differences.values()) if differences else None,
            ci95=bootstrap_cluster_mean(differences, repetitions))
    return dict(coverage=coverage, controllers=output, paired=paired,
                inference_seed_groups=len(complete), excluded_incomplete_seed_groups=len(groups)-len(complete),
                failures=len(batch.failures), all_dnf_races=batch.all_dnf_races,
                inference_note='Percentile seed-cluster bootstrap; small seed samples and degenerate intervals are not proof of equivalence.')


def format_detailed_race(race):
    lines = [f'# Sample race: seed {race.seed}, {race.config.race_laps} scheduled laps',
             f'Controllers: {dict(zip((entry.car_id for entry in race.entries), race.assignment))}',
             'Wear is in hundredths of a Normal-lap equivalent; DNF gaps are undefined.',
             'Each row gives actual executed action and timing, not forecast time.', '']
    for lap in race.lap_history:
        status = lap.car_results[0].record.race_control_state.value
        order = ' -> '.join(f'{car.car_id}(DNF)' if car.retired else f'{car.car_id}(+{car.gap_to_leader:.3f}s)'
                            for car in lap.ending_classification.ordered_cars)
        lines += [f'## Lap {lap.completed_lap}: {status}', f'Order: {order}', '',
                  '| Car | Tyre / age | Action | Wear start -> end | Lap s | Total s | Dirty s | Proximity gain s | Warm-up s | Pit s | Traffic s |',
                  '|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
        for car in lap.car_results:
            r = car.record
            action = f'PIT {r.action.set_id}' if isinstance(r.action,Pit) else 'Stay'
            lines.append(f'| {car.car_id} | {r.compound.value}/{r.tire_age_at_start} | {action} {r.action.mode.value} | '
                         f'{r.effective_wear_units_at_start} -> {r.resulting_state.effective_wear_units} | '
                         f'{r.total_time:.3f} | {r.cumulative_time:.3f} | {r.time_breakdown.dirty_air_loss:.3f} | '
                         f'{r.time_breakdown.close_range_time_gain:.3f} | {r.time_breakdown.warmup_loss:.3f} | '
                         f'{r.pit_loss:.3f} | {r.time_breakdown.background_traffic_loss:.3f} |')
        for selected in lap.passing_outcomes:
            if selected.assessment.eligible:
                draw = 'none' if selected.draw is None else f'{selected.draw:.6f}'
                lines.append(f'Battle {selected.attacker_id}->{selected.defender_id}: P={selected.assessment.probability:.3%}, '
                             f'draw={draw}, {selected.branch.value}, applied={selected.applied_to_classification}.')
        for event in lap.retirement_draws:
            if event.retired:
                lines.append(f'DNF {event.car_id}: p={event.probability:.6f}, draw={event.draw:.6f}; no further decisions.')
        lines.append('')
    return '\n'.join(lines)


def json_evidence(value):
    """Tagged data only, never pickle or executable deserialization."""
    if isinstance(value, Enum):
        return {'enum': type(value).__name__, 'value': value.value}
    if is_dataclass(value):
        return {'type': type(value).__module__+'.'+type(value).__name__,
                'fields': {item.name: json_evidence(getattr(value,item.name)) for item in fields(value)}}
    if isinstance(value, dict):
        return {str(key): json_evidence(item) for key,item in value.items()}
    if isinstance(value, (tuple,list,set,frozenset)):
        items = sorted(value, key=repr) if isinstance(value,(set,frozenset)) else value
        return [json_evidence(item) for item in items]
    if isinstance(value,float) and not math.isfinite(value):
        return {'nonfinite': repr(value)}
    return value


def save_batch_evidence(batch, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    with gzip.open(directory/'races.json.gz','wt',encoding='utf-8') as stream:
        json.dump({'schema':'f1-evaluation-evidence-v1','batch':json_evidence(batch)},stream,allow_nan=False)
    (directory/'statistics.json').write_text(json.dumps(batch_statistics(batch),indent=2,allow_nan=False)+'\n')
    for index,race in enumerate(batch.races):
        if race.error is None:
            (directory/f'race_{index:03d}_seed_{race.seed}.md').write_text(format_detailed_race(race))


def load_batch_evidence(path):
    """Reconstruct only a fixed registry of project dataclasses/enums; no pickle."""
    import importlib
    modules=('models','physics','interactions','background_traffic','passing','seeding','retirement',
             'uncertainty','environment','multi_car_environment','controllers','game_team','game_evaluation','monte_carlo','starting_game','agent_contract')
    registry={}
    enums={}
    for name in modules:
        module=importlib.import_module('full_race.'+name)
        for value in vars(module).values():
            if isinstance(value,type) and is_dataclass(value):
                registry[value.__module__+'.'+value.__name__]=value
            elif isinstance(value,type) and issubclass(value,Enum):
                enums[value.__name__]=value
    from models import TireCompound
    enums['TireCompound']=TireCompound
    def decode(value):
        if isinstance(value,list):
            return tuple(decode(item) for item in value)
        if isinstance(value,dict):
            if set(value)=={'nonfinite'}:
                return float(value['nonfinite'])
            if set(value)=={'enum','value'} and isinstance(value['enum'],str):
                return enums[value['enum']](value['value'])
            if set(value)=={'type','fields'} and isinstance(value['type'],str) and isinstance(value['fields'],dict):
                cls=registry[value['type']]
                kwargs={name:(tuple((car,tuple(records)) for car,records in item)
                              if cls.__name__=='BatchRace' and name in ('agent_histories','sdk_histories')
                              else decode(item)) for name,item in value['fields'].items()}
                # Set semantics matter for equality/hash and model validation.
                if 'compounds_used' in kwargs:
                    kwargs['compounds_used']=frozenset(kwargs['compounds_used'])
                return cls(**kwargs)
            return {key:decode(item) for key,item in value.items()}
        return value
    with gzip.open(path,'rt',encoding='utf-8') as stream:
        document=json.load(stream)
    if document.get('schema')!='f1-evaluation-evidence-v1':
        raise ValueError('unsupported evidence schema')
    return decode(document['batch'])
