"""Prepare cost manifests only; this phase never authorizes or dispatches live work."""
from dataclasses import asdict, dataclass
import hashlib
import json
import math


@dataclass(frozen=True)
class SpendingManifest:
    run_id: str
    provider: str
    model: str
    teams: int
    laps: int
    max_calls: int
    expected_input_tokens_per_call: int
    expected_output_tokens_per_call: int
    max_input_tokens_per_call: int
    max_output_tokens_per_call: int
    max_cost_usd: float
    input_usd_per_million: float = .10
    output_usd_per_million: float = .50
    pricing_snapshot: str = '2026-11-25; verify current rates before any paid approval'
    timeout_seconds: float = 20.
    automatic_retries: int = 0
    compaction: bool = False

    def __post_init__(self):
        if self.provider != 'openai' or self.model != 'gpt-6-luna' or not self.run_id:
            raise ValueError('invalid project model/run')
        for field in ('teams','laps','max_calls','expected_input_tokens_per_call','expected_output_tokens_per_call',
                      'max_input_tokens_per_call','max_output_tokens_per_call'):
            value = getattr(self,field)
            if isinstance(value,bool) or not isinstance(value,int) or value <= 0:
                raise ValueError(f'invalid {field}')
        if self.max_calls != self.teams*(1+2*self.laps):
            raise ValueError('manifest must count all three decision stages')
        if (isinstance(self.max_cost_usd,bool) or not math.isfinite(self.max_cost_usd) or self.max_cost_usd <= 0 or
                isinstance(self.timeout_seconds,bool) or not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0):
            raise ValueError('invalid spending/deadline limit')
        if self.automatic_retries != 0 or self.compaction:
            raise ValueError('automatic paid continuation is disabled')
        if (self.expected_input_tokens_per_call > self.max_input_tokens_per_call or
                self.expected_output_tokens_per_call > self.max_output_tokens_per_call):
            raise ValueError('expected use exceeds limits')
        if any(not math.isfinite(rate) or rate < 0 for rate in (self.input_usd_per_million,self.output_usd_per_million)):
            raise ValueError('invalid pricing')
        if self.maximum_token_cost > self.max_cost_usd+1e-12:
            raise ValueError('token limits exceed spending cap; lower limits or revise manifest')

    def cost(self, input_tokens, output_tokens):
        return self.max_calls*(input_tokens*self.input_usd_per_million+
                              output_tokens*self.output_usd_per_million)/1_000_000

    @property
    def maximum_token_cost(self):
        return self.cost(self.max_input_tokens_per_call,self.max_output_tokens_per_call)

    def preview(self):
        data = asdict(self)
        digest = hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        return dict(manifest=data, manifest_sha256=digest,
                    expected_cost_usd=self.cost(self.expected_input_tokens_per_call,self.expected_output_tokens_per_call),
                    maximum_token_cost_usd=self.maximum_token_cost,
                    approval_status='AWAITING_EXPLICIT_USER_PERMISSION', live_dispatch_enabled=False,
                    caveat='Planning estimate, not invoice or permission; no cached/long-context/tool rates included.')


def require_live_approval(*args, **kwargs):
    # No file, model output, env var, or CLI switch grants conversational permission.
    raise PermissionError('Live dispatch is disabled. Present a run-specific manifest and obtain fresh user permission before implementing/enabling a paid run.')
