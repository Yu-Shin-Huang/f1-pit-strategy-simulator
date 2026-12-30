"""Durable event-sourced recovery. No network or authorization is supplied here.

Resume reconstructs the runner from its original configuration and replays saved
responses, checking requests and validated decisions before any new dispatch.
Pickled snapshots are evidence for local trusted runs, never an import format.
"""
import base64
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import pickle
import random
from enum import Enum
from dataclasses import fields, is_dataclass


def canonical(value):
    """Stable across process hash seeds; pickle byte order is not canonical."""
    if isinstance(value, Enum):
        return [type(value).__qualname__, canonical(value.value)]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, random.Random):
        return ['Random', canonical(value.getstate())]
    if isinstance(value, dict):
        rows=[[canonical(key),canonical(item)] for key,item in value.items()]
        return ['dict', sorted(rows,key=lambda row:json.dumps(row[0],sort_keys=True))]
    if isinstance(value, (set, frozenset)):
        return ['set',sorted((canonical(item) for item in value),key=lambda item:json.dumps(item,sort_keys=True))]
    if isinstance(value, (tuple,list)):
        return [type(value).__name__,[canonical(item) for item in value]]
    if is_dataclass(value):
        state={field.name:getattr(value,field.name) for field in fields(value)}
    else:
        state=vars(value)
    return [f'{type(value).__module__}.{type(value).__qualname__}',canonical(state)]


def checkpoint_identity(experiment, seed, assignment):
    root=Path(__file__).resolve().parent
    sources=sorted(root.glob('*.py'))+sorted((root.parent/'scripts').glob('*.mjs'))
    return hashlib.sha256(json.dumps(canonical((experiment,seed,assignment)),sort_keys=True).encode()
                          + b''.join(path.read_bytes() for path in sources)).hexdigest()


class RecoveryPaused(RuntimeError):
    """Stop before applying a fallback or advancing the physical lap."""


def atomic_json(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + '.pending')
    with temporary.open('w') as out:
        json.dump(value, out, allow_nan=False)
        out.flush()
        os.fsync(out.fileno())
    temporary.replace(path)
    directory = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


class RaceCheckpoint:
    def __init__(self, directory, identity, *, resume=False):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / 'checkpoint.json'
        self.positions = {}
        self.decision_positions = {}
        self.resume = resume
        if self.path.exists():
            if not resume:
                raise ValueError('checkpoint exists; explicit resume required')
            self.data = json.loads(self.path.read_text())
            if self.data['version'] != 1 or self.data['identity'] != identity:
                raise ValueError('checkpoint configuration/code identity mismatch')
        else:
            if resume:
                raise ValueError('missing checkpoint')
            self.data = dict(version=1, identity=identity, calls={}, decisions={}, snapshots={})
            self.save()

    def save(self):
        atomic_json(self.path, self.data)

    def invoke(self, team, request_json, options, dispatch):
        rows = self.data['calls'].setdefault(team, [])
        position = self.positions.get(team, 0)
        descriptor = dict(request_json=request_json, options=options)
        if position < len(rows):
            row = rows[position]
            if any(row[key] != value for key, value in descriptor.items()):
                raise RecoveryPaused('saved request/output limit mismatch; no dispatch')
            if row['status'] == 'COMPLETE':
                self.positions[team] = position + 1
                return row['raw_response']
            if not self.resume:
                raise RecoveryPaused('unfinished dispatch requires explicit recovery')
            # Keep every historical failure; the external cumulative ledger must
            # independently authorize and reserve any subsequent paid attempt.
            row.setdefault('previous_failures', []).append(row.get('error', 'interrupted dispatch'))
        else:
            row = dict(**descriptor, status='PENDING')
            rows.append(row)
        row['status'] = 'PENDING'
        self.save()  # Exact request is durable BEFORE entering a transport.
        try:
            raw = dispatch()
        except Exception as error:
            row.update(status='FAILED', error=f'{type(error).__name__}: {str(error)[:500]}')
            self.save()
            raise RecoveryPaused('dispatch failed; checkpoint retained; no fallback applied') from error
        row.update(status='COMPLETE', raw_response=raw)
        self.save()  # A crash after this write cannot cause this call to be bought again.
        self.positions[team] = position + 1
        return raw

    def validated(self, team, record):
        rows = self.data['decisions'].setdefault(team, [])
        position = self.decision_positions.get(team, 0)
        # Historical spending is in the cumulative ledger, not recharged replay.
        value = {key: deepcopy(record[key]) for key in
                 ('stage', 'lap', 'request', 'action', 'used_fallback', 'memory_after', 'memory_revision')}
        if position < len(rows):
            if rows[position] != value:
                raise RecoveryPaused('validated action/memory replay mismatch')
        else:
            rows.append(value)
            self.save()
        self.decision_positions[team] = position + 1

    def snapshot(self, label, environment, decision_log):
        # Includes every environment-owned random.Random state and director,
        # classification, tyre state, retirement state, and executed action log.
        raw = pickle.dumps((environment, decision_log), protocol=5)
        digest=hashlib.sha256(json.dumps(canonical((environment,decision_log)),sort_keys=True,allow_nan=False).encode()).hexdigest()
        value = dict(sha256=digest,
                     trusted_local_pickle_b64=base64.b64encode(raw).decode())
        old = self.data['snapshots'].get(label)
        if old is not None and old['sha256'] != digest:
            raise RecoveryPaused('environment/RNG replay mismatch')
        if old is None:
            self.data['snapshots'][label] = value
            self.save()

    def finish(self):
        if any(self.positions.get(team, 0)!=len(rows) for team, rows in self.data['calls'].items()):
            raise RecoveryPaused('race ended before all saved requests were replayed')
        if any(self.decision_positions.get(team, 0)!=len(rows) for team, rows in self.data['decisions'].items()):
            raise RecoveryPaused('race ended before all saved decisions were verified')
        self.data['status']='COMPLETE'
        self.save()


class CheckpointTransport:
    """Offline transport wrapper; paid backends integrate at AuthorizedPiTransport."""
    paid = False
    def __init__(self, transport, checkpoint, team):
        if getattr(transport, 'paid', True):
            raise ValueError('use the authorized live adapter for paid calls')
        self.transport, self.recovery, self.team = transport, checkpoint, team

    def __getattr__(self, name):
        return getattr(self.transport, name)

    def complete(self, request_json, **options):
        return self.recovery.invoke(self.team, request_json, options,
                                    lambda: self.transport.complete(request_json, **options))

    def close(self):
        if hasattr(self.transport, 'close'):
            self.transport.close()


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser(description='Inspect a checkpoint offline. Does not resume or call Pi.')
    parser.add_argument('checkpoint', type=Path)
    args=parser.parse_args()
    data=json.loads(args.checkpoint.read_text())
    print(json.dumps(dict(version=data['version'],identity=data['identity'],
        calls={team:dict(total=len(rows),complete=sum(row['status']=='COMPLETE' for row in rows),
                        unfinished=sum(row['status']!='COMPLETE' for row in rows))
               for team,rows in data['calls'].items()},
        validated_decisions={team:len(rows) for team,rows in data['decisions'].items()},
        snapshots=len(data['snapshots']),paid_calls_executed=0),indent=2))
