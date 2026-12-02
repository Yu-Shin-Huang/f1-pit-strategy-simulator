"""Run-specific live Pi transport with durable, conservative dollar reservations."""
import json
import math
import os
from pathlib import Path
import subprocess
from threading import Lock
from time import sleep, monotonic
from full_race.pi_transport import PiSdkTransport

RUN_ID = 'phase7_6_authorized_2026_11_29'
REVISION_RUN_ID = 'phase7_7_v5_seed0_authorized_2026_12_01'
PAYOFF_READ_RUN_ID = 'payoff_reading_assisted_rotation1_seed0_2026_12_01'
INPUT_BOUND = 65536  # byte-level token upper bound, including protocol overhead

class LiveBudget:
    @classmethod
    def open_for_recovery(cls,path):
        """Read the existing ledger without authorizing dispatch or clearing a stop."""
        instance=cls.__new__(cls);instance.path=Path(path);instance.lock=Lock()
        instance.data=json.loads(instance.path.read_text())
        if instance.data['run_id'] not in (RUN_ID,REVISION_RUN_ID,PAYOFF_READ_RUN_ID):
            raise ValueError('unknown ledger scope')
        expected=sum(row['reserved_usd'] for row in instance.data['calls'] if row['status']=='UNCERTAIN_RESERVED')
        if abs(expected-instance.data.get('unresolved_prior_usd',0.))>1e-12:
            raise ValueError('unresolved ledger mismatch')
        return instance

    @classmethod
    def resume_approved(cls,path,*,authorized_run,user_instruction):
        """Only call AFTER fresh conversational approval; this is not a CLI grant.

        Preserve all limits, settled charges and unknown bounds, including the
        case where cached receipt recovery has already settled the last call.
        """
        if not isinstance(user_instruction,str) or not user_instruction.strip():
            raise PermissionError('explicit new paid-resume authorization required')
        instance=cls.open_for_recovery(path)
        data=instance.data
        if data['run_id']!=authorized_run or data['status'] not in ('STOPPED_UNCERTAIN','RUNNING'):
            raise ValueError('resume scope/status mismatch')
        if data['charged_usd']+data['unresolved_prior_usd']+data['reserved_usd']>=data['limit_usd'] or len(data['calls'])>=data['max_calls']:
            raise ValueError('no existing approved budget/call allowance remains')
        if data['reserved_usd']:
            instance.retain_pending()
        data['status']='READY'
        data.setdefault('recovery_authorizations',[]).append(dict(instruction=user_instruction))
        instance.save()
        return instance

    def __init__(self, path, *, authorized_run, limit=None, notify=None, max_calls=1476):
        if authorized_run not in (RUN_ID,REVISION_RUN_ID,PAYOFF_READ_RUN_ID): raise ValueError('unknown authorized run')
        ceiling=.15 if authorized_run==PAYOFF_READ_RUN_ID else 1. if authorized_run==REVISION_RUN_ID else 4.
        threshold=.12 if authorized_run==PAYOFF_READ_RUN_ID else .8 if authorized_run==REVISION_RUN_ID else 2.
        limit=ceiling if limit is None else limit
        notify=threshold if notify is None else notify
        if (not math.isfinite(limit) or limit > ceiling or limit <= 0
                or notify != threshold or type(max_calls) is not int or not 0 < max_calls <= (246 if authorized_run==PAYOFF_READ_RUN_ID else 1476)):
            raise ValueError('outside the conversationally authorized run')
        self.path=Path(path); self.lock=Lock()
        self.data=dict(run_id=authorized_run,status='READY',limit_usd=limit,notify_usd=notify,
            max_calls=max_calls,charged_usd=0.,reserved_usd=0.,unresolved_prior_usd=0.,notify_reached=False,calls=[],
            pricing=dict(input_per_million=.10,output_per_million=.50,cache_read_per_million=.01,cache_write_per_million=.125),
            authorization=('Single payoff-reading rotation requires fresh user approval of the presented estimate and $0.15 cap; code/CLI flags alone are not permission.'
                if authorized_run==PAYOFF_READ_RUN_ID else 'User approved the revised v5 seed-0 12-race experiment after a $0.49–$0.71 estimate and proposed $1 budget.'
                if authorized_run==REVISION_RUN_ID else 'User requested Phase 7.6 live Pi, notify over $2, stop over $4.'),
            note='Provider token charges; unresolved requests retain their entire reservation.')
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.path.open('x') as out: json.dump(self.data,out,indent=2)
    @classmethod
    def resume_after_user_retry(cls,path,*,authorized_run,user_instruction):
        """One explicit manual continuation; retain unknown charges at their upper bounds."""
        if authorized_run!=PAYOFF_READ_RUN_ID or user_instruction!='try again':
            raise ValueError('explicit run-specific manual retry authorization required')
        path=Path(path);data=json.loads(path.read_text())
        if data['run_id']!=authorized_run or data['status']!='STOPPED_UNCERTAIN':
            raise ValueError('only the stopped approved race may be resumed')
        if data['limit_usd']!=.15 or data['max_calls']>246:
            raise ValueError('retry must preserve the approved dollar/call limits')
        pending=[row for row in data['calls'] if row['status']=='RESERVED']
        if len(pending)!=1 or abs(pending[0]['reserved_usd']-data['reserved_usd'])>1e-12:
            raise ValueError('unknown reservation state')
        prior=sum(row['reserved_usd'] for row in data['calls'] if row['status']=='UNCERTAIN_RESERVED')
        if abs(prior-data.get('unresolved_prior_usd',0.))>1e-12:
            raise ValueError('unresolved charge ledger mismatch')
        retained=prior+data['reserved_usd']
        if data['charged_usd']+retained>=data['limit_usd']:
            raise ValueError('no approved budget remains')
        pending[0]['status']='UNCERTAIN_RESERVED'
        data['unresolved_prior_usd']=retained;data['reserved_usd']=0.;data['status']='READY'
        data.setdefault('manual_retry_authorizations',[]).append(dict(user_instruction=user_instruction,
            failed_call_id=pending[0]['id'],retained_maximum_usd=pending[0]['reserved_usd']))
        instance=cls.__new__(cls);instance.path=path;instance.lock=Lock();instance.data=data
        instance.save();return instance

    def save(self):
        temp=self.path.with_suffix('.pending')
        with temp.open('w') as out:
            json.dump(self.data,out,indent=2); out.flush(); os.fsync(out.fileno())
        temp.replace(self.path)
    def reserve(self,cap):
        with self.lock:
            if self.data['status'] not in ('READY','RUNNING'): raise RuntimeError('Live budget stopped')
            if not isinstance(cap,int) or isinstance(cap,bool) or not 0<cap<=1024: raise ValueError('bad output cap')
            bound=(INPUT_BOUND*.125+cap*.50)/1e6
            if (len(self.data['calls'])>=self.data['max_calls'] or self.data['reserved_usd'] or
                self.data['charged_usd']+self.data.get('unresolved_prior_usd',0.)+bound>self.data['limit_usd']):
                self.data['status']='STOPPED_LIMIT'; self.save(); raise RuntimeError('Budget prevents next request')
            row=dict(id=len(self.data['calls'])+1,status='RESERVED',reserved_usd=bound,output_cap=cap)
            self.data['calls'].append(row); self.data['reserved_usd']=bound
            self.data['status']='RUNNING'; self.save(); return row['id']
    def settle(self,call_id,usage):
        with self.lock:
            row=self.data['calls'][call_id-1]
            if row['status']!='RESERVED': raise ValueError('reservation already settled')
            names=('input','output','cacheRead','cacheWrite')
            if any(type(usage.get(key)) is not int or usage[key]<0 for key in names): raise ValueError('untrusted usage')
            if type(usage.get('totalTokens')) is not int or usage['totalTokens']<=0 or usage['totalTokens']!=sum(usage[key] for key in names):
                raise ValueError('missing/inconsistent usage totals')
            if usage['input']+usage['cacheRead']+usage['cacheWrite']>INPUT_BOUND or usage['output']>row['output_cap']:
                raise ValueError('usage exceeds reserved limits')
            charge=(usage['input']*.10+usage['cacheRead']*.01+usage['cacheWrite']*.125+usage['output']*.50)/1e6
            row.update(status='SETTLED',usage=usage,charged_usd=charge)
            self.data['charged_usd']+=charge; self.data['reserved_usd']=0.
            if self.data['charged_usd']>=self.data['notify_usd'] and not self.data['notify_reached']:
                self.data['notify_reached']=True
                print(f"BUDGET_NOTICE: spending reached ${self.data['charged_usd']:.6f}",flush=True)
            self.save()
    def halt(self,reason):
        with self.lock:
            self.data['status']='STOPPED_UNCERTAIN'; self.data['stop_reason']=str(reason)[:200]; self.save()

    def retain_pending(self):
        """Conserve the full possible charge before a separately permitted retry."""
        with self.lock:
            pending = [row for row in self.data['calls'] if row['status']=='RESERVED']
            if len(pending)!=1 or pending[0]['reserved_usd']!=self.data['reserved_usd']:
                raise ValueError('ambiguous pending reservation')
            pending[0]['status']='UNCERTAIN_RESERVED'
            self.data['unresolved_prior_usd']+=self.data['reserved_usd']
            self.data['reserved_usd']=0.; self.data['status']='READY'; self.save()

class AuthorizedPiTransport(PiSdkTransport):
    paid=True
    verified_token_usage=True
    @property
    def correction_calls_authorized(self):
        # Only the separately scoped, approval-required single-race manifest includes corrections.
        return getattr(self,'budget',None) is not None and self.budget.data['run_id']==PAYOFF_READ_RUN_ID
    def __init__(self,budget,*,max_transient_retries=0,retry_authorization=None):
        if not isinstance(budget,LiveBudget): raise TypeError('live budget required')
        if type(max_transient_retries) is not int or not 0<=max_transient_retries<=2:
            raise ValueError('at most two transient retries')
        if max_transient_retries and not retry_authorization:
            raise PermissionError('future paid retries require explicit user authorization')
        super().__init__(); self.budget=budget
        self.recovery=None
        self.max_transient_retries=max_transient_retries
        if max_transient_retries:
            self.budget.data.setdefault('retry_authorizations',[]).append(dict(
                instruction=retry_authorization,max_transient_retries=max_transient_retries))
            self.budget.save()
    def _start_process(self):
        environment={key:os.environ[key] for key in ('PATH','HOME','TMPDIR','LANG') if key in os.environ}
        environment['PI_ENV_ROOT']=str(self.env_root)
        return subprocess.Popen([str(self.env_root/'bin/node'),str(self.root/'scripts/pi_live_bridge.mjs')],
            cwd=self.root,env=environment,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    def _validate_metadata(self,metadata):
        if (metadata['backend']!='live' or metadata['model']!='gpt-6-luna' or metadata['api_requests']!=1
                or metadata['active_tools'] or metadata['network_attempts']!=1):
            raise ValueError('live bridge capability violation')
    def complete(self,request_json,*,timeout_seconds,max_output_tokens):
        self.last_charge_usd=0.; self.last_api_requests=0
        options=dict(timeout_seconds=timeout_seconds,max_output_tokens=max_output_tokens)
        dispatch=lambda:self._complete_with_retries(request_json,**options)
        if self.recovery is not None:
            return self.recovery.invoke(json.loads(request_json)['team_id'],request_json,options,dispatch)
        return dispatch()

    def _complete_with_retries(self,request_json,**options):
        from full_race.provider_diagnostics import retry_delay
        deadline=monotonic()+options['timeout_seconds']*.9
        for attempt in range(self.max_transient_retries+1):
            try:
                return self._complete_once(request_json,**dict(options,
                    timeout_seconds=max(.01,deadline-monotonic())))
            except Exception as error:
                delay=retry_delay(error,attempt)
                if delay is None or attempt>=self.max_transient_retries or monotonic()+delay+1>=deadline:
                    raise
                self.budget.retain_pending()
                sleep(delay)

    def _complete_once(self,request_json,*,timeout_seconds,max_output_tokens):
        self.last_charge_usd=0.; self.last_api_requests=0
        receipts=self.budget.path.parent/'requests.jsonl'
        if self.recovery is not None and self.recovery.resume and receipts.exists():
            for line in receipts.read_text().splitlines():
                row=json.loads(line)
                if row['request']==json.loads(request_json):
                    # Recover a crash between receipt persistence and settlement
                    # or checkpoint commit, without another provider dispatch.
                    call=row['call'];saved=self.budget.data['calls'][call-1]
                    if saved['output_cap']!=max_output_tokens:
                        raise ValueError('saved receipt output cap mismatch')
                    if saved['status']=='RESERVED':
                        self.budget.settle(call,row['response']['metadata']['usage'])
                    return row['response']['raw_response']
        call=self.budget.reserve(max_output_tokens)
        try:
            raw=super().complete(request_json,timeout_seconds=timeout_seconds,max_output_tokens=max_output_tokens)
            self.last_api_requests=1
            with receipts.open('a') as out:
                out.write(json.dumps(dict(call=call,request=json.loads(request_json),response=self.records[-1]))+'\n'); out.flush(); os.fsync(out.fileno())
            self.budget.settle(call,self.records[-1]['metadata']['usage'])
            self.last_charge_usd=self.budget.data['calls'][call-1]['charged_usd']
            return raw
        except Exception as error:
            from full_race.provider_diagnostics import sanitized
            diagnostic=dict(call=call,team_id=json.loads(request_json)['team_id'],
                request=json.loads(request_json),error=sanitized(error),
                diagnostics=getattr(error,'diagnostics',{}))
            # Every failure is durable even when the SDK produced no raw response.
            from full_race.agent_checkpoint import atomic_json
            atomic_json(self.budget.path.parent/f'failure_{call}.json',diagnostic)
            self.budget.halt(f'{type(error).__name__}: {error}'); raise
