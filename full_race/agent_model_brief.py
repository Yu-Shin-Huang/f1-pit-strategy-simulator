"""Public nominal physics and factual own-stop history; no hidden draws or rival state."""
import math
from full_race.agent_contract import primitive
from full_race.models import WEAR_UNITS_PER_NORMAL_LAP
from full_race.physics import tire_degradation

JUSTIFICATION_FIELDS=('why_now','why_this_tyre','benefit_vs_pit_loss','compound_rule_status')


def justification_schema():
    return dict(type='object',additionalProperties=False,required=list(JUSTIFICATION_FIELDS),
        properties={key:dict(type='string',minLength=1,maxLength=140) for key in JUSTIFICATION_FIELDS})


def validate_justification(value):
    if not isinstance(value,dict) or set(value)!=set(JUSTIFICATION_FIELDS):
        raise ValueError('pit justification requires four checkable fields')
    if any(not isinstance(value[key],str) or not value[key].strip() or len(value[key])>140 for key in JUSTIFICATION_FIELDS):
        raise ValueError('pit justification field exceeds 140 characters or is empty')
    if sum(len(value[key]) for key in JUSTIFICATION_FIELDS)>560:
        raise ValueError('pit justification exceeds total character limit')
    return value


def model_brief(config,performance):
    example=[]
    for model in config.compound_models:
        example.append(dict(compound=model.compound.value,wear_units=2000,normal_equivalent_age=20.,
            degradation_seconds=round(tire_degradation(model,20)*performance['degradation_multiplier'],6)))
    return dict(version='public-physics-v1',scope='Public nominal parameters only; sampled deviations, rival wear and future outcomes are unknown.',
        equations=dict(wear_age=f'w = effective_wear_units / {WEAR_UNITS_PER_NORMAL_LAP}',
            degradation='degradation_seconds = (alpha*w + beta*w*w) * own_nominal_car.degradation_multiplier',
            fuel='fuel_seconds = lap_1_fuel_time_loss * (race_laps - lap + 1) / race_laps',
            green_clean_lap='track_base_time + fuel + compound.pace_offset + own_nominal_car.clean_air_pace_offset + mode.lap_time_adjustment + degradation + warmup',
            warmup='warmup_profile[warmup_step] * own_nominal_car.warmup_multiplier; zero once the profile ends; grid tyres are prepared.',
            green_wear='next_wear_units = current_wear_units + mode.wear_increment_units + following_added_wear',
            controlled_wear=f'VSC/SC: base increment=max(1,round({WEAR_UNITS_PER_NORMAL_LAP}*tire_wear_multiplier)), independent of pace; then following added wear.',
            neutralized_lap='VSC/SC time before interactions = max(green_clean_lap, track_base_time + fuel + lap_time_delta).',
            pit='Add pit_loss * current_control.pit_loss_multiplier; GREEN multiplier=1. Pit lap uses OLD tyre; selected tyre starts NEXT lap.',
            reset=f'After pitting, wear_units=selected_set.initial_age*{WEAR_UNITS_PER_NORMAL_LAP}; warmup_step=0.',
            interactions='Dirty air, close-range gains, sampled background traffic and pass/battle timing can modify time and wear; clean-lap formulas are not a whole-race forecast.'),
        compound_models=primitive(config.compound_models),pace_modes=primitive(config.pace_mode_models),
        own_nominal_car=performance,track_base_time=config.track_base_time,
        lap_1_fuel_time_loss=config.lap_1_fuel_time_loss,pit_loss=config.pit_loss,
        vsc=primitive(config.vsc_parameters),sc=primitive(config.safety_car_parameters),
        rules=primitive(config.rules),examples=example,
        stop_rule='At least two distinct compounds does NOT mean two stops. One stop is allowed; maximum_stops is an upper bound. Do not use every set merely because it is available. Stay out after meeting the compound rule if that is better.')


def own_progress(request_observation,stage,lap,records,brief,private_plan):
    history=[]
    if stage!='START':
        for row in records:
            if row['stage']=='PIT' and row['lap']<lap and row['action']['destination_set_id'] is not None:
                history.append(dict(lap=row['lap'],from_set=row['request']['observation']['own']['current_tire_set_id'],
                    to_set=row['action']['destination_set_id']))
    completed=len(history); used=[] if stage=='START' else request_observation['own']['compounds_used']
    state='GREEN' if stage=='START' else request_observation['race_control']['state']
    multiplier=brief['vsc']['pit_loss_multiplier'] if state=='VSC' else brief['sc']['pit_loss_multiplier'] if state=='SC' else 1.
    # The enum serializes as SAFETY_CAR in some configurations.
    if state=='SAFETY_CAR': multiplier=brief['sc']['pit_loss_multiplier']
    return dict(stops_completed=completed,stops_remaining=max(0,brief['rules']['maximum_stops']-completed),
        compound_requirement_satisfied=len(set(used))>=brief['rules']['minimum_distinct_dry_compounds'],
        compounds_already_used=used,remaining_laps_including_current=request_observation['race_laps'] if stage=='START' else request_observation['race_laps']-lap+1,
        current_nominal_pit_loss_seconds=brief['pit_loss']*multiplier,pit_history=history,
        next_advisory_window=(private_plan['pit_windows'][completed] if private_plan and completed<len(private_plan['pit_windows']) else None))


def instruction(stage):
    common=(' Public_model contains the exact nominal equations and coefficients; retain them for this decision. '
        'Own_progress is factual executed pit history, not a recommendation. One stop is allowed; '
        'two distinct compounds do not mean two stops. Evaluate remaining-stint degradation and pit loss; plans are advisory.')
    if stage=='PIT':
        common+=(' If pitting, provide pit_justification with why_now, why_this_tyre, benefit_vs_pit_loss, '
            'compound_rule_status (each 1–140 characters; aim for 100–150 tokens total). '
            'Give a concise checkable decision justification, not private chain-of-thought. '
            'State uncertainty when benefit cannot be quantified; never invent a saving. '
            'If staying, omit pit_justification. Keep reason short; return exactly one JSON object.')
    else: common+=' Keep reason short and return exactly one JSON object.'
    return common


def validate_context(model,progress,observation=None,stage=None,lap=None):
    model_keys={'version','scope','equations','compound_models','pace_modes','own_nominal_car','track_base_time',
        'lap_1_fuel_time_loss','pit_loss','vsc','sc','rules','examples','stop_rule'}
    if not isinstance(model,dict) or set(model)!=model_keys or model['version']!='public-physics-v1':
        raise ValueError('invalid public model brief')
    objects=[(model['own_nominal_car'],{'clean_air_pace_offset','degradation_multiplier','warmup_multiplier'}),
             (model['rules'],{'minimum_distinct_dry_compounds','maximum_stops'}),
             (model['vsc'],{'lap_time_delta','tire_wear_multiplier','pit_loss_multiplier'}),
             (model['sc'],{'lap_time_delta','tire_wear_multiplier','pit_loss_multiplier','compression_remaining_fraction','queue_gap'})]
    objects += [(item,{'compound','pace_offset','alpha','beta','warmup_profile'}) for item in model['compound_models']]
    objects += [(item,{'mode','lap_time_adjustment','wear_increment_units'}) for item in model['pace_modes']]
    objects += [(item,{'compound','wear_units','normal_equivalent_age','degradation_seconds'}) for item in model['examples']]
    objects += [(model['equations'],{'wear_age','degradation','fuel','green_clean_lap','warmup','green_wear','controlled_wear','neutralized_lap','pit','reset','interactions'})]
    for value,keys in objects:
        if not isinstance(value,dict) or set(value)!=keys: raise ValueError('unexpected public model fields')
    expected={'stops_completed','stops_remaining','compound_requirement_satisfied','compounds_already_used',
              'remaining_laps_including_current','current_nominal_pit_loss_seconds','pit_history','next_advisory_window'}
    if not isinstance(progress,dict) or set(progress)!=expected: raise ValueError('invalid own progress fields')
    if type(progress['stops_completed']) is not int or progress['stops_completed']!=len(progress['pit_history']):
        raise ValueError('pit count/history mismatch')
    if not 0<=progress['stops_completed']<=model['rules']['maximum_stops'] or progress['stops_remaining']!=model['rules']['maximum_stops']-progress['stops_completed']:
        raise ValueError('invalid stop budget')
    if progress['compound_requirement_satisfied']!=(len(set(progress['compounds_already_used']))>=model['rules']['minimum_distinct_dry_compounds']):
        raise ValueError('compound status mismatch')
    if any(set(item)!={'lap','from_set','to_set'} for item in progress['pit_history']): raise ValueError('unexpected history fields')
    if progress['next_advisory_window'] is not None and set(progress['next_advisory_window'])!={'earliest_lap','latest_lap'}:
        raise ValueError('invalid plan progress')
    def number(value):
        return type(value) in (int,float) and math.isfinite(value)
    for key in ('track_base_time','lap_1_fuel_time_loss','pit_loss'):
        if not number(model[key]): raise ValueError('invalid public numeric parameter')
    for obj in (model['own_nominal_car'],model['vsc'],model['sc']):
        if not all(number(value) for value in obj.values()): raise ValueError('private/nonnumeric model parameter')
    if not all(type(value) is int and value>=0 for value in model['rules'].values()): raise ValueError('invalid rule count')
    if not all(isinstance(value,str) and len(value)<512 for value in model['equations'].values()): raise ValueError('invalid formula text')
    for obj in model['compound_models']:
        if obj['compound'] not in ('Soft','Medium','Hard') or not all(number(obj[key]) for key in ('pace_offset','alpha','beta')):
            raise ValueError('invalid compound parameters')
        if not isinstance(obj['warmup_profile'],list) or not all(number(value) for value in obj['warmup_profile']): raise ValueError('invalid warmup values')
    for obj in model['pace_modes']:
        if obj['mode'] not in ('Conserve','Normal','Push') or not number(obj['lap_time_adjustment']) or type(obj['wear_increment_units']) is not int:
            raise ValueError('invalid pace parameters')
    for obj in model['examples']:
        if obj['compound'] not in ('Soft','Medium','Hard') or not all(number(obj[key]) for key in ('wear_units','normal_equivalent_age','degradation_seconds')):
            raise ValueError('invalid numeric example')
    if type(progress['compound_requirement_satisfied']) is not bool or type(progress['remaining_laps_including_current']) is not int or progress['remaining_laps_including_current']<1:
        raise ValueError('invalid progress counters')
    if not number(progress['current_nominal_pit_loss_seconds']): raise ValueError('invalid pit cost')
    for item in progress['pit_history']:
        if type(item['lap']) is not int or item['lap']<1 or any(not isinstance(item[key],str) or not 1<=len(item[key])<=64 for key in ('from_set','to_set')):
            raise ValueError('invalid executed stop history')
    if observation is not None:
        if model['rules']!=observation['rules']: raise ValueError('public model rule mismatch')
        expected_remaining=observation['race_laps'] if stage=='START' else observation['race_laps']-lap+1
        if progress['remaining_laps_including_current']!=expected_remaining: raise ValueError('remaining distance mismatch')
        if stage=='START' and progress['pit_history']: raise ValueError('pre-race future stop leakage')
        if stage!='START':
            if progress['compounds_already_used']!=observation['own']['compounds_used']: raise ValueError('compound progress mismatch')
            laps=[item['lap'] for item in progress['pit_history']]
            if laps!=sorted(set(laps)) or any(item>=lap for item in laps): raise ValueError('future/current stop leakage')
    # Reject nested objects in scalar model fields; no route to private rival state.
    def scalars(value):
        if isinstance(value,dict):
            for item in value.values(): scalars(item)
        elif isinstance(value,list):
            for item in value: scalars(item)
        elif isinstance(value,float) and not math.isfinite(value): raise ValueError('nonfinite model value')
        elif not isinstance(value,(str,int,float,bool,type(None))): raise ValueError('invalid model scalar')
    scalars(model); scalars(progress)
