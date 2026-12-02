"""Bounded JSONL Python -> real Pi SDK bridge, fake-provider backend only."""
from pathlib import Path
import json
import os
import select
import subprocess
from threading import Lock
from time import monotonic

from full_race.agent_contract import validate_request, encode


class PiSdkTransport:
    paid = False  # Only the fake backend exists; selecting anything else is refused.

    def __init__(self, *, env_root=None, backend='fake', faults=None):
        if backend != 'fake':
            from full_race.agent_budget import require_live_approval
            require_live_approval()
        self.root = Path(__file__).resolve().parent.parent
        self.env_root = Path(env_root or Path.home()/'miniforge3/envs/pi_agent')
        self.faults = dict(faults or {})
        self.calls = 0
        self.records = []
        self.latencies_seconds = []
        self._process = None
        self._team = None
        self._lock = Lock()

    def close(self):
        process, self._process = self._process, None
        if process is not None:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=2)
            process.stdin.close()
            process.stdout.close()

    def _start_process(self):
        environment = {key:os.environ[key] for key in ('PATH','HOME','TMPDIR','LANG') if key in os.environ}
        environment['PI_ENV_ROOT'] = str(self.env_root)
        return subprocess.Popen([str(self.env_root/'bin/node'),str(self.root/'scripts/pi_agent_bridge.mjs')],
            cwd=self.root,env=environment,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)

    def _validate_metadata(self, metadata):
        if metadata['network_attempts'] != 0 or metadata['api_requests'] != 0 or metadata['active_tools']:
            raise RuntimeError('offline bridge violated capability boundary')

    def complete(self, request_json, *, timeout_seconds, max_output_tokens):
        request = validate_request(json.loads(request_json))
        if len(request_json.encode()) > 60000:
            raise ValueError('Pi bridge input exceeds protocol limit')
        deadline = monotonic()+timeout_seconds*.8
        if not self._lock.acquire(timeout=max(0,deadline-monotonic())):
            raise TimeoutError('Pi bridge busy beyond deadline')
        try:
            started = monotonic()
            if self._team not in (None, request['team_id']):
                raise ValueError('a transport cannot be shared by teams')
            self._team = request['team_id']
            self.calls += 1
            if self._process is None or self._process.poll() is not None:
                self.close()
                self._process = self._start_process()
            envelope = dict(id=self.calls, request=request, max_output_tokens=max_output_tokens,
                            fault=self.faults.get(self.calls))
            self._process.stdin.write((encode(envelope)+'\n').encode())
            self._process.stdin.flush()
            buffer = b''
            while b'\n' not in buffer:
                remaining = deadline-monotonic()
                if remaining <= 0 or not select.select([self._process.stdout], [], [], remaining)[0]:
                    raise TimeoutError('Pi subprocess deadline exceeded')
                chunk = os.read(self._process.stdout.fileno(), 4096)
                if not chunk:
                    raise RuntimeError('Pi subprocess exited without a response')
                buffer += chunk
                if len(buffer) > 200000:
                    raise ValueError('Pi protocol response too large')
            response = json.loads(buffer)
            if response.get('id') != self.calls or response.get('team_id') != self._team:
                raise ValueError('Pi response identity mismatch')
            if response.get('error'):
                from full_race.provider_diagnostics import ProviderFailure
                raise ProviderFailure(response['error'], response.get('diagnostics'))
            metadata = response['metadata']
            self._validate_metadata(metadata)
            self.records.append(response)
            return response['raw_response']
        except Exception:
            self.close()
            raise
        finally:
            if 'started' in locals(): self.latencies_seconds.append(monotonic()-started)
            self._lock.release()
