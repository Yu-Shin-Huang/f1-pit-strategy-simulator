"""Bounded, non-authoritative strategy notes; replacement updates, never patches."""
from copy import deepcopy
import json


def memory_schema():
    return dict(type='object',additionalProperties=False,
        required=['team_id','intention','uncertainties','lessons','reconsider_when'],
        properties=dict(team_id=dict(type='string',minLength=1,maxLength=64),
            intention=dict(type='string',maxLength=160),
            **{key:dict(type='array',maxItems=3,items=dict(type='string',maxLength=100))
               for key in ('uncertainties','lessons','reconsider_when')}))


def validate_memory(value, team_id, max_bytes=1536):
    if not isinstance(value,dict) or set(value) != {'team_id','intention','uncertainties','lessons','reconsider_when'}:
        raise ValueError('invalid memory fields; authoritative facts cannot be updated')
    if value['team_id'] != team_id or not isinstance(team_id,str) or not 1 <= len(team_id) <= 64:
        raise ValueError('memory owner mismatch')
    if not isinstance(value['intention'],str) or len(value['intention']) > 160:
        raise ValueError('memory intention too long or invalid')
    for key in ('uncertainties','lessons','reconsider_when'):
        if (not isinstance(value[key],list) or len(value[key]) > 3 or
                any(not isinstance(text,str) or len(text)>100 for text in value[key])):
            raise ValueError('invalid bounded memory list')
    if len(json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode()) > max_bytes:
        raise ValueError('total memory byte limit exceeded')
    return deepcopy(value)


def mock_memory(request):
    return dict(team_id=request['team_id'],intention=f"Review {request['stage']} decision for lap {request['lap'] if request['lap'] is not None else 'pre-race'}.",
                uncertainties=['Future race control is uncertain.'],lessons=[],
                reconsider_when=['Review new control status or tyre information.'])
