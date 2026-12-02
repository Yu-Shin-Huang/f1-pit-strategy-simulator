"""Fictional competent team profiles and advisory private pre-race plans."""
from copy import deepcopy


PROFILES = {
    'neutral': dict(id='neutral',name='Neutral',description='Evaluate evidence without a prescribed risk preference.'),
    'redbull': dict(id='redbull',name='Red Bull',description='Assertive and opportunity-seeking; accept calculated risk for position gains.'),
    'mercedes': dict(id='mercedes',name='Mercedes',description='Measured and tyre-conscious; prefer robust decisions and avoid unnecessary risk.'),
    'ferrari': dict(id='ferrari',name='Ferrari',description='Flexible and tactically creative; seek alternative pit windows and tyre offsets.'),
}
COMMON_OBJECTIVE = ('Fictional experimental profile, not a historical claim. Minimize expected finishing position, '
                    'then race time. Follow identical rules and information limits. Do not force risky or bad actions; '
                    'identical decisions across profiles are valid. The private plan is advisory, not an execution command.')


def profile_context(profile):
    return {**PROFILES[profile], 'objective':COMMON_OBJECTIVE}


def plan_schema():
    window = dict(type='object',additionalProperties=False,required=['earliest_lap','latest_lap'],
                  properties={key:dict(type='integer',minimum=1) for key in ('earliest_lap','latest_lap')})
    return dict(type='object',additionalProperties=False,
        required=['team_id','tire_sequence','pit_windows','pace_approach','contingencies'],
        properties=dict(team_id=dict(type='string',minLength=1),
            tire_sequence=dict(type='array',minItems=1,maxItems=3,uniqueItems=True,items=dict(type='string',minLength=1,maxLength=64)),
            pit_windows=dict(type='array',maxItems=2,items=window),
            pace_approach=dict(type='string',enum=['Conserve','Normal','Push']),
            contingencies=dict(type='object',additionalProperties=False,required=['sc','vsc','traffic'],
                               properties={key:dict(type='string',minLength=1,maxLength=160) for key in ('sc','vsc','traffic')})))


def validate_plan_shape(plan, team_id):
    if not isinstance(plan,dict) or set(plan) != {'team_id','tire_sequence','pit_windows','pace_approach','contingencies'}:
        raise ValueError('invalid private plan fields')
    if plan['team_id'] != team_id:
        raise ValueError('private plan owner mismatch')
    sequence, windows = plan['tire_sequence'], plan['pit_windows']
    if (not isinstance(sequence,list) or not 1 <= len(sequence) <= 3 or
            any(not isinstance(tire,str) or not tire or len(tire)>64 for tire in sequence) or
            len(set(sequence)) != len(sequence)):
        raise ValueError('invalid or reused plan inventory')
    if not isinstance(windows,list) or len(windows) != len(sequence)-1:
        raise ValueError('plan windows must match stop count')
    previous = 0
    for window in windows:
        if not isinstance(window,dict) or set(window) != {'earliest_lap','latest_lap'}:
            raise ValueError('invalid pit window fields')
        first, last = window['earliest_lap'], window['latest_lap']
        if any(type(lap) is not int for lap in (first,last)) or not previous < first <= last:
            raise ValueError('unordered or overlapping pit windows')
        previous = last
    if plan['pace_approach'] not in ('Conserve','Normal','Push'):
        raise ValueError('invalid plan pace')
    if (not isinstance(plan['contingencies'],dict) or set(plan['contingencies']) != {'sc','vsc','traffic'} or
            any(not isinstance(text,str) or not 1 <= len(text) <= 160 for text in plan['contingencies'].values())):
        raise ValueError('invalid bounded contingencies')
    return deepcopy(plan)


def validate_private_plan(plan, team_id, starting_set, config):
    from full_race.models import SelectStartingTire, StayOut, Pit, DriverPaceMode, create_initial_state, legal_race_actions
    from full_race.transitions import transition
    from full_race.terminal import terminal_future_cost
    import math
    plan = validate_plan_shape(plan,team_id)
    inventory = {tire.set_id:tire for tire in config.available_inventory.sets}
    sequence, windows = plan['tire_sequence'], plan['pit_windows']
    if sequence[0] != starting_set or any(tire not in inventory for tire in sequence):
        raise ValueError('plan does not match starting tyre or available inventory')
    compounds = [inventory[tire].compound for tire in sequence]
    if (len(windows) > config.rules.maximum_stops or
            len(set(compounds)) < config.rules.minimum_distinct_dry_compounds or
            any(a == b for a,b in zip(compounds,compounds[1:]))):
        raise ValueError('plan violates stop/compound rules')
    if any(window['latest_lap'] >= config.race_laps for window in windows):
        raise ValueError('pit window must precede final lap')
    mode = DriverPaceMode(plan['pace_approach'])
    if mode not in {model.mode for model in config.pace_mode_models}:
        raise ValueError('plan pace is disabled')
    # Existence of a legal execution, not a payoff or optimality calculation.
    schedule = {window['earliest_lap']:tire for window,tire in zip(windows,sequence[1:])}
    state = create_initial_state(config,SelectStartingTire(starting_set))
    for lap in range(1,config.race_laps+1):
        action = Pit(schedule[lap],mode) if lap in schedule else StayOut(mode)
        if action not in legal_race_actions(config,state):
            raise ValueError('plan has no legal execution')
        state = transition(config,state,action).next_state
    if not math.isfinite(terminal_future_cost(config,state)):
        raise ValueError('plan cannot finish legally')
    return plan


def fallback_private_plan(team_id, plan, config):
    pace = 'Normal' if any(model.mode.value == 'Normal' for model in config.pace_mode_models) else plan.laps[0].action.mode.value
    result = dict(team_id=team_id,tire_sequence=[stint.tire_set_id for stint in plan.stints],
        pit_windows=[dict(earliest_lap=lap,latest_lap=lap) for lap in plan.pit_laps],pace_approach=pace,
        contingencies=dict(sc='Re-evaluate legal pit opportunities under Safety Car.',
                           vsc='Compare reduced pit loss against tyre life and position.',
                           traffic='Consider observed traffic and tyre condition; revise if useful.'))
    return validate_private_plan(result,team_id,plan.starting_tire_set_id,config)


def mock_private_plan(request):
    observation = request['observation']
    count = observation['rules']['minimum_distinct_dry_compounds']
    available = observation['available_tire_sets']
    sequence, compounds = [], set()
    for tire in available:
        if tire['compound'] not in compounds:
            sequence.append(tire['set_id']); compounds.add(tire['compound'])
        if len(sequence) >= count:
            break
    laps = observation['race_laps']
    return dict(team_id=request['team_id'],tire_sequence=sequence,
        pit_windows=[dict(earliest_lap=max(1,laps*i//len(sequence)),latest_lap=max(1,laps*i//len(sequence)))
                     for i in range(1,len(sequence))], pace_approach='Normal',
        contingencies=dict(sc='Reassess a legal discounted stop.',vsc='Compare pit savings with track position.',
                           traffic='Review observed traffic before choosing a stop.'))
