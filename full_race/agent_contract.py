"""Versioned offline Pi decision envelopes; no API or credential access."""
from dataclasses import dataclass, fields, is_dataclass
from enum import Enum
import json
import math


@dataclass(frozen=True)
class AgentConfig:
    provider: str = 'openai'
    model: str = 'gpt-6-luna'
    timeout_seconds: float = .1
    max_output_tokens: int = 256
    max_response_bytes: int = 4096
    max_request_bytes: int = 16000
    max_calls: int = 256
    recent_decisions: int = 2
    pre_race_planning: bool = False
    profile: str = 'neutral'
    start_max_output_tokens: int = 1024
    memory_enabled: bool = False
    memory_max_bytes: int = 1536
    memory_max_output_tokens: int = 768
    payoff_assistance: bool = False
    payoff_max_bytes: int = 12000
    informed_context: bool = False
    response_recovery: bool = False
    payoff_guidance: bool = False
    max_correction_attempts: int = 1
    response_recovery_instruction: bool = True

    def __post_init__(self):
        if not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0:
            raise ValueError('timeout must be positive and finite')
        for name in ('max_output_tokens','max_response_bytes','max_request_bytes','max_calls','start_max_output_tokens',
                     'memory_max_bytes','memory_max_output_tokens','payoff_max_bytes'):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f'{name} must be a positive integer')
        if isinstance(self.recent_decisions, bool) or not isinstance(self.recent_decisions, int) or self.recent_decisions < 0:
            raise ValueError('recent_decisions must be nonnegative')
        from full_race.agent_planning import PROFILES
        if type(self.pre_race_planning) is not bool or not isinstance(self.profile,str) or self.profile not in PROFILES:
            raise ValueError('invalid planning/profile configuration')
        if type(self.memory_enabled) is not bool or self.memory_enabled and not self.pre_race_planning:
            raise ValueError('compact memory requires pre-race planning')
        if self.memory_max_bytes > 1536:
            raise ValueError('memory byte cap exceeds protocol maximum')
        if type(self.payoff_assistance) is not bool or self.payoff_assistance and not self.memory_enabled:
            raise ValueError('payoff assistance requires planning and memory')

        if type(self.payoff_guidance) is not bool or self.payoff_guidance and not self.payoff_assistance:
            raise ValueError('payoff guidance requires payoff assistance')

        if type(self.response_recovery) is not bool or type(self.max_correction_attempts) is not int or self.max_correction_attempts not in (0,1):
            raise ValueError('response recovery permits zero or one correction')
        if type(self.response_recovery_instruction) is not bool:
            raise ValueError('response recovery instruction flag must be boolean')

        if type(self.informed_context) is not bool or self.informed_context and not self.memory_enabled:
            raise ValueError('informed context requires planning and memory')


ACTION_KEYS = {'START':'set_id', 'PACE':'mode', 'PIT':'destination_set_id'}
PUBLIC_RIVAL_FIELDS = ('car_id','display_name','current_compound','tire_stint_laps',
    'stops_completed','finished','position','gap_to_leader','gap_to_car_ahead',
    'gap_to_car_behind','last_lap_time','last_lap_was_pit','pending_traffic_forecast','retired')
OWN_FIELDS = ('elapsed_time','current_tire_set_id','physical_tire_age','effective_wear_units',
              'remaining_tire_sets','compounds_used','pending_traffic_forecast','last_background_traffic_loss')
CLASSIFIED_FIELDS = {'position','car_id','display_name','completed_laps','cumulative_elapsed_time',
                     'gap_to_leader','gap_to_car_ahead','gap_to_car_behind','position_change','retired'}
OBSERVATION_KEYS = {
    'START': {'race_name','race_laps','configured_grid_position','public_grid','available_tire_sets',
              'compound_models','car_performance','rules','race_parameters'},
    'PACE': {'lap','race_laps','race_control','classification','pit_traffic_forecast','own','competitors',
             'rules','pit_reaction_time_seconds'},
}
OBSERVATION_KEYS['PIT'] = OBSERVATION_KEYS['PACE'] | {'committed_own_pace','visible_commitments'}


def response_schema(stage, planning=False, memory=False, informed=False):
    key = ACTION_KEYS[stage]
    value = ({'type':'string', 'enum':['Conserve','Normal','Push']} if stage == 'PACE' else
             {'type':['string','null']} if stage == 'PIT' else {'type':'string', 'minLength':1})
    result = dict(type='object', additionalProperties=False, required=[key,'reason'],
                  properties={key:value, 'reason':dict(type='string', maxLength=240)})
    if planning and stage == 'START':
        from full_race.agent_planning import plan_schema
        result['required'].append('private_plan')
        result['properties']['private_plan'] = plan_schema()
    if memory:
        from full_race.agent_memory import memory_schema
        result['properties']['memory_update'] = {'anyOf':[{'type':'null'},memory_schema()]}
    if informed and stage == 'PIT':
        from full_race.agent_model_brief import justification_schema
        result['properties']['pit_justification'] = justification_schema()
        result['allOf'] = [dict(**{'if':{'properties':{'destination_set_id':{'type':'string'}}},
            'then':{'required':['pit_justification']},
            'else':{'not':{'required':['pit_justification']}}})]
    return result


def observation_schema(stage):
    def record(keys):
        return dict(type='object',additionalProperties=False,required=sorted(keys),
                    properties={key:{} for key in sorted(keys)})
    result = record(OBSERVATION_KEYS[stage])
    if stage != 'START':
        result['properties']['own'] = record(OWN_FIELDS)
        result['properties']['competitors'] = dict(type='array',items=record(PUBLIC_RIVAL_FIELDS))
        classification = record({'completed_lap','ordered_cars'})
        classification['properties']['ordered_cars'] = dict(type='array',items=record(CLASSIFIED_FIELDS))
        result['properties']['classification'] = classification
        result['properties']['pit_reaction_time_seconds'] = dict(type='number',minimum=0)
    if stage == 'PIT':
        result['properties']['visible_commitments'] = dict(type='array',items=record(
            {'car_id','position','pits','destination_compound'}))
        result['properties']['committed_own_pace'] = dict(type='string',enum=['Conserve','Normal','Push'])
    return result


def request_schema(planning=False, memory=False, payoffs=False, informed=False):
    if memory and not planning:
        raise ValueError('memory schema requires planning')
    if payoffs and not memory:
        raise ValueError('payoff schema requires memory')
    if informed and not memory: raise ValueError('informed schema requires memory')
    properties = dict(version={'const':'pi-agent-v5' if informed else 'pi-agent-v4' if payoffs else 'pi-agent-v3' if memory else 'pi-agent-v2' if planning else 'pi-agent-v1'},team_id={'type':'string','minLength':1},
        provider={'const':'openai'},model={'const':'gpt-6-luna'},stage={'enum':list(ACTION_KEYS)},
        lap={'type':['integer','null']},instruction={'type':'string'},observation={'type':'object'},
        legal_actions={'type':'array','minItems':1,'uniqueItems':True},recent_decisions={'type':'array'},
        context={'type':'object','additionalProperties':False,
                 'required':['team_identity','personality','private_plan','memory_summary','payoff_forecasts'],
                 'properties':{'team_identity':{'type':'object','required':['id','name'],
                                               'additionalProperties':False,'properties':{'id':{'type':'string'},'name':{'type':'string'}}},
                               **{key:{'type':'null'} for key in ('personality','private_plan','memory_summary','payoff_forecasts')}}},
        response_schema={'type':'object'})
    if planning:
        from full_race.agent_planning import PROFILES, profile_context, plan_schema
        properties['context']['properties']['personality'] = {'enum':[profile_context(profile) for profile in PROFILES]}
        properties['context']['properties']['private_plan'] = {'anyOf':[{'type':'null'},plan_schema()]}
    if memory:
        from full_race.agent_memory import memory_schema
        properties['context']['properties']['memory_summary'] = {'anyOf':[{'type':'null'},memory_schema()]}
    if payoffs or informed:
        from full_race.agent_payoffs import table_schema
        properties['context']['properties']['payoff_forecasts'] = {'anyOf':[{'type':'null'},table_schema()]}
    if informed:
        properties['context']['required'] += ['public_model','own_progress']
        properties['context']['properties'].update(public_model={'type':'object'},own_progress={'type':'object'})
    variants = []
    for stage, key in ACTION_KEYS.items():
        variants.append(dict(properties=dict(stage={'const':stage},
            lap={'type':'null'} if stage == 'START' else {'type':'integer','minimum':1},
            observation=observation_schema(stage),
            response_schema={'const':response_schema(stage,planning,memory,informed)},
            legal_actions={'items':{'type':'object','additionalProperties':False,'required':[key],
                                   'properties':{key:response_schema(stage,planning,memory,informed)['properties'][key]}}})))
        if planning:
            variants[-1]['properties']['context'] = {'properties':{'private_plan':
                {'type':'null'} if stage == 'START' else plan_schema()}}
    return {'$schema':'https://json-schema.org/draft/2020-12/schema', 'type':'object',
            'additionalProperties':False,'required':list(properties),'properties':properties,'oneOf':variants}


def validate_request(request):
    expected = {'version','team_id','provider','model','stage','lap','instruction','observation',
                'legal_actions','recent_decisions','context','response_schema'}
    if not isinstance(request, dict) or set(request) != expected or request['version'] not in ('pi-agent-v1','pi-agent-v2','pi-agent-v3','pi-agent-v4','pi-agent-v5'):
        raise ValueError('invalid request envelope')
    informed = request['version'] == 'pi-agent-v5'
    payoffs = request['version'] in ('pi-agent-v4','pi-agent-v5')
    memory = request['version'] in ('pi-agent-v3','pi-agent-v4','pi-agent-v5')
    planning = request['version'] in ('pi-agent-v2','pi-agent-v3','pi-agent-v4','pi-agent-v5')
    stage = request['stage']
    if stage not in ACTION_KEYS or not isinstance(request['team_id'], str) or not request['team_id']:
        raise ValueError('invalid stage/team')
    lap = request['lap']
    if (stage == 'START' and lap is not None or stage != 'START' and
            (isinstance(lap,bool) or not isinstance(lap,int) or lap < 1)):
        raise ValueError('invalid stage lap')
    if request['provider'] != 'openai' or request['model'] != 'gpt-6-luna':
        raise ValueError('unapproved project provider/model')
    if not isinstance(request['observation'], dict) or not isinstance(request['instruction'], str):
        raise ValueError('invalid observation/instruction')
    context = request['context']
    context_keys = {'team_identity','personality','private_plan','memory_summary','payoff_forecasts'}
    if informed: context_keys |= {'public_model','own_progress'}
    if not isinstance(context,dict) or set(context) != context_keys:
        raise ValueError('invalid private context envelope')
    if informed:
        from full_race.agent_model_brief import validate_context
        validate_context(context['public_model'],context['own_progress'],request['observation'],stage,lap)
    identity = context['team_identity']
    if not isinstance(identity,dict) or set(identity) != {'id','name'} or identity['id'] != request['team_id'] or not isinstance(identity['name'],str):
        raise ValueError('context identity mismatch')
    if any(context[key] is not None for key in (() if payoffs else ('payoff_forecasts',) if memory else ('memory_summary','payoff_forecasts') if planning else
                                               ('personality','private_plan','memory_summary','payoff_forecasts'))):
        raise ValueError('future context feature is not yet enabled')
    if planning:
        from full_race.agent_planning import PROFILES, profile_context, validate_plan_shape
        if context['personality'] not in [profile_context(profile) for profile in PROFILES]:
            raise ValueError('unknown or modified team profile')
        if stage == 'START' and context['private_plan'] is not None:
            raise ValueError('starting request must not include a solved private plan')
        if stage != 'START':
            validate_plan_shape(context['private_plan'],request['team_id'])
    if memory and context['memory_summary'] is not None:
        from full_race.agent_memory import validate_memory
        validate_memory(context['memory_summary'],request['team_id'])
    if payoffs and context['payoff_forecasts'] is not None:
        from full_race.agent_payoffs import validate_table
        if stage == 'START': raise ValueError('starting request must not contain a solved forecast')
        validate_table(context['payoff_forecasts'],request)
    if request['response_schema'] != response_schema(stage,planning,memory,informed):
        raise ValueError('response schema mismatch')
    legal = request['legal_actions']
    if not isinstance(legal,list) or not legal or len({encode(action) for action in legal}) != len(legal):
        raise ValueError('invalid legal action set')
    for action in legal:
        key = ACTION_KEYS[stage]
        if not isinstance(action,dict) or set(action) != {key}:
            raise ValueError('invalid legal action shape')
        value = action[key]
        if not (stage == 'PIT' and value is None) and (not isinstance(value,str) or not value or len(value)>64):
            raise ValueError('invalid legal action value')
        if stage == 'PACE' and value not in ('Conserve','Normal','Push'):
            raise ValueError('invalid pace')
    recent = request['recent_decisions']
    if not isinstance(recent,list) or any(not isinstance(row,dict) or set(row) != {'stage','lap','action'} for row in recent):
        raise ValueError('invalid recent history')
    observation = request['observation']
    if set(observation) != OBSERVATION_KEYS[stage]:
        raise ValueError('unexpected or missing observation fields')
    if stage != 'START' and (observation['lap'] != lap or not isinstance(observation['own'],dict)
                            or not isinstance(observation['competitors'],list)):
        raise ValueError('invalid lap observation')
    if stage != 'START':
        if set(observation['own']) != set(OWN_FIELDS) or any(not isinstance(rival,dict) or set(rival) != set(PUBLIC_RIVAL_FIELDS)
                                                          for rival in observation['competitors']):
            raise ValueError('private/public view field violation')
        classification = observation['classification']
        if not isinstance(classification,dict) or set(classification) != {'completed_lap','ordered_cars'}:
            raise ValueError('invalid public classification')
        if any(not isinstance(car,dict) or set(car) != CLASSIFIED_FIELDS for car in classification['ordered_cars']):
            raise ValueError('private field in classification')
        threshold = observation['pit_reaction_time_seconds']
        if isinstance(threshold,bool) or not isinstance(threshold,(float,int)) or not math.isfinite(threshold) or threshold < 0:
            raise ValueError('invalid visibility threshold')
    if stage == 'PACE' and ('visible_commitments' in observation or 'committed_own_pace' in observation):
        raise ValueError('pace stage cannot contain pit commitments')
    if stage == 'PIT' and (observation.get('committed_own_pace') not in ('Conserve','Normal','Push')
                           or not isinstance(observation.get('visible_commitments'),list)):
        raise ValueError('pit stage requires own pace and permitted commitments')
    if stage == 'PIT':
        cars = {car['car_id']:car for car in classification['ordered_cars']}
        own = cars[request['team_id']]
        seen = set()
        for commitment in observation['visible_commitments']:
            if not isinstance(commitment,dict) or set(commitment) != {'car_id','position','pits','destination_compound'}:
                raise ValueError('invalid public commitment fields')
            earlier = cars[commitment['car_id']]
            if (earlier['retired'] or earlier['position'] >= own['position'] or
                    commitment['position'] != earlier['position'] or commitment['car_id'] in seen or
                    own['gap_to_leader']-earlier['gap_to_leader']+1e-9 < threshold):
                raise ValueError('hidden or invalid pit commitment')
            seen.add(commitment['car_id'])
            if type(commitment['pits']) is not bool or (commitment['pits'] and commitment['destination_compound'] not in ('Soft','Medium','Hard')) or (not commitment['pits'] and commitment['destination_compound'] is not None):
                raise ValueError('invalid pit commitment value')
    return request


def primitive(value):
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return {field.name: primitive(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, dict):
        return {str(key): primitive(item) for key, item in value.items()}
    if isinstance(value, (tuple, list, set, frozenset)):
        values = sorted(value, key=str) if isinstance(value, (set, frozenset)) else value
        return [primitive(item) for item in values]
    if isinstance(value, float) and not math.isfinite(value):
        return None  # Public DNF gaps have no finite numerical meaning.
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f'unsupported observation type: {type(value).__name__}')


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def decode_action(raw, stage, legal, config, *, with_memory=False):
    if not isinstance(raw, str) or len(raw.encode()) > config.max_response_bytes:
        raise ValueError('response type or size invalid')
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('duplicate JSON key')
            result[key] = value
        return result
    value = json.loads(raw, object_pairs_hook=unique,
                       parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite JSON')))
    key = ACTION_KEYS[stage]
    planning = config.pre_race_planning and stage == 'START'
    required = {key,'reason','private_plan'} if planning else {key,'reason'}
    allowed = required | ({'memory_update'} if config.memory_enabled else set())
    if config.informed_context and stage=='PIT':
        allowed |= {'pit_justification'}
        if isinstance(value,dict) and value.get(key) is not None: required |= {'pit_justification'}
    if not isinstance(value,dict) or not required <= set(value) or not set(value) <= allowed:
        raise ValueError('unexpected response fields')
    if not isinstance(value['reason'], str) or len(value['reason']) > 240:
        raise ValueError('reason must be a short string')
    action = {key: value[key]}
    if not any(action == candidate for candidate in legal):
        raise ValueError('illegal action')
    if config.informed_context and stage=='PIT':
        if action[key] is None and 'pit_justification' in value:
            raise ValueError('stay-out action must not contain a pit justification')
        if action[key] is not None:
            from full_race.agent_model_brief import validate_justification
            validate_justification(value['pit_justification'])
    if planning:
        from full_race.agent_planning import validate_plan_shape
        plan = value['private_plan']
        action['private_plan'] = validate_plan_shape(plan,plan.get('team_id') if isinstance(plan,dict) else None)
    return (action,value['reason'],value.get('memory_update')) if with_memory else (action,value['reason'])


class MockTransport:
    """No I/O. Choose a legal option without a recommendation or payoff solver."""
    paid = False

    def __init__(self, faults=None):
        self.faults = dict(faults or {})
        self.calls = 0

    def complete(self, request_json, *, timeout_seconds, max_output_tokens):
        self.calls += 1
        fault = self.faults.get(self.calls)
        if fault == 'timeout':
            import time
            time.sleep(timeout_seconds*3)
        if fault == 'malformed':
            return '{bad json'
        request = json.loads(request_json)
        action = dict(request['legal_actions'][0])
        if request['version'] in ('pi-agent-v2','pi-agent-v3','pi-agent-v4','pi-agent-v5') and request['stage'] == 'START':
            from full_race.agent_planning import mock_private_plan
            action['private_plan'] = mock_private_plan(request)
            if fault == 'invalid_plan':
                action['private_plan']['tire_sequence'][0] = 'UNKNOWN'
        if fault == 'illegal':
            action[next(iter(action))] = 'NOT_A_LEGAL_ACTION'
        response = {**action,'reason':'Offline mock: first legal option'}
        if request['version']=='pi-agent-v5' and request['stage']=='PIT' and action.get('destination_set_id') is not None:
            response['pit_justification'] = dict(why_now='Offline fixture decision.',why_this_tyre='Legal available set.',
                benefit_vs_pit_loss='Uncertain; this fixture does not optimize.',
                compound_rule_status=str(request['context']['own_progress']['compound_requirement_satisfied']))
        if request['version'] in ('pi-agent-v3','pi-agent-v4','pi-agent-v5'):
            from full_race.agent_memory import mock_memory
            response['memory_update'] = mock_memory(request)
            if fault == 'invalid_memory': response['memory_update']['tyre_wear'] = 0
            if fault == 'foreign_memory': response['memory_update']['team_id'] = 'OTHER'
        return encode(response)
