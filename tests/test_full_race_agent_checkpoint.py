from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from full_race.agent_checkpoint import RaceCheckpoint, RecoveryPaused
from full_race.agent_contract import AgentConfig, MockTransport
from full_race.monte_carlo import default_experiment, run_batch
from full_race.pi_live import LiveBudget, AuthorizedPiTransport, RUN_ID
from full_race.provider_diagnostics import ProviderFailure, retry_delay


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir='.')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_interrupted_midlap_matches_uninterrupted_with_no_repeat_calls(self):
        settings = AgentConfig(timeout_seconds=2, max_calls=13,
            pre_race_planning=True, memory_enabled=True, response_recovery=True)
        experiment = replace(default_experiment((0,),6), assignments=(('pi_fake',)*3,), pi_settings=settings)
        calls=[]
        class Interrupt(MockTransport):
            def complete(inner, request, **options):
                calls.append(json.loads(request))
                if len(calls)==20:
                    raise RuntimeError('synthetic interruption')
                return super().complete(request, **options)
        with patch('socket.socket.connect', side_effect=AssertionError('network forbidden')), \
             patch('subprocess.Popen', side_effect=AssertionError('SDK forbidden')):
            reference=run_batch(experiment)
            stopped=run_batch(experiment,checkpoint_dir=self.root,
                pi_transport_factory=lambda *_:Interrupt())
            self.assertEqual(len(stopped.failures),1)
            self.assertEqual(len(stopped.races[0].lap_history),2)  # Third lap's pits incomplete: no fallback lap.
            resumed=run_batch(experiment,checkpoint_dir=self.root,resume=True,
                pi_transport_factory=lambda *_:Interrupt())
        self.assertFalse(resumed.failures)
        self.assertEqual(resumed.races[0].lap_history,reference.races[0].lap_history)
        self.assertEqual(resumed.races[0].decision_log,reference.races[0].decision_log)
        self.assertEqual(len(calls),40)  # 39 decisions + one interrupted dispatch.
        self.assertEqual(calls[19],calls[20])
        saved=json.loads(next(self.root.glob('*/checkpoint.json')).read_text())
        self.assertEqual(sum(len(v) for v in saved['decisions'].values()),39)
        self.assertIn('lap_6',saved['snapshots'])

    def test_completed_response_survives_crash_before_validation(self):
        cp=RaceCheckpoint(self.root,'identity')
        cp.invoke('1','{}',{},lambda:'response')
        resumed=RaceCheckpoint(self.root,'identity',resume=True)
        self.assertEqual(resumed.invoke('1','{}',{},lambda:self.fail('repurchased')), 'response')
        with self.assertRaises(ValueError): RaceCheckpoint(self.root,'different',resume=True)
        mismatch=RaceCheckpoint(self.root,'identity',resume=True)
        with self.assertRaises(RecoveryPaused):
            mismatch.invoke('1','{"changed":true}',{},lambda:self.fail('dispatched mismatch'))

    def test_retry_classification_stops_policy_auth_invalid_and_unknown(self):
        for status in (429,500,502,503,504):
            self.assertIsNotNone(retry_delay(ProviderFailure('temporary',dict(http_status=status)),0))
        for status in (None,200,400,401,403,422):
            self.assertIsNone(retry_delay(ProviderFailure('error',dict(http_status=status)),0))
        for text in ('policy flagged','insufficient_quota','invalid_api_key'):
            self.assertIsNone(retry_delay(ProviderFailure(text,dict(http_status=429)),0))
        self.assertIsNone(retry_delay(ProviderFailure('busy',dict(http_status=429,retry_after_seconds=60)),0))

    def test_transient_retry_retains_unknown_cost_and_failure_details(self):
        budget=LiveBudget(self.root/'budget.json',authorized_run=RUN_ID)
        transport=AuthorizedPiTransport(budget,max_transient_retries=1,retry_authorization='offline test fixture only')
        usage=dict(input=100,output=10,cacheRead=0,cacheWrite=0,totalTokens=110)
        attempts=[]
        def complete(inner,*_,**options):
            attempts.append(1)
            if len(attempts)==1:
                raise ProviderFailure('temporary',dict(http_status=503,request_id='fixture-id'))
            inner.records.append(dict(metadata=dict(usage=usage),raw_response='{}'))
            return '{}'
        with patch('full_race.pi_transport.PiSdkTransport.complete',complete),patch('full_race.pi_live.sleep'):
            self.assertEqual(transport.complete('{"team_id":"1"}',timeout_seconds=20,max_output_tokens=768),'{}')
        self.assertEqual(len(attempts),2)
        self.assertGreater(budget.data['unresolved_prior_usd'],0)
        self.assertGreater(budget.data['charged_usd'],0)
        self.assertEqual(json.loads((self.root/'failure_1.json').read_text())['diagnostics']['request_id'],'fixture-id')
        reopened=LiveBudget.open_for_recovery(budget.path)
        self.assertEqual(reopened.data,budget.data)

    def test_policy_failure_is_not_retried_even_with_retry_allowance(self):
        budget=LiveBudget(self.root/'budget.json',authorized_run=RUN_ID)
        transport=AuthorizedPiTransport(budget,max_transient_retries=2,retry_authorization='offline test fixture only')
        with patch('full_race.pi_transport.PiSdkTransport.complete',side_effect=ProviderFailure('policy flagged',dict(http_status=503))) as mock:
            with self.assertRaises(ProviderFailure):
                transport.complete('{"team_id":"1"}',timeout_seconds=20,max_output_tokens=768)
        self.assertEqual(mock.call_count,1)
        self.assertEqual(budget.data['status'],'STOPPED_UNCERTAIN')
        self.assertGreater(budget.data['reserved_usd'],0)

    def test_durable_receipt_recovers_crash_before_budget_settlement(self):
        budget=LiveBudget(self.root/'budget.json',authorized_run=RUN_ID)
        checkpoint=RaceCheckpoint(self.root/'checkpoint','test')
        transport=AuthorizedPiTransport(budget);transport.recovery=checkpoint
        usage=dict(input=100,output=10,cacheRead=0,cacheWrite=0,totalTokens=110)
        def provider(inner,*args,**options):
            inner.records.append(dict(metadata=dict(usage=usage),raw_response='saved reply'))
            return 'saved reply'
        with patch('full_race.pi_transport.PiSdkTransport.complete',provider), \
             patch.object(budget,'settle',side_effect=RuntimeError('synthetic crash')):
            with self.assertRaises(RecoveryPaused):
                transport.complete('{"team_id":"1"}',timeout_seconds=20,max_output_tokens=768)
        recovered=LiveBudget.open_for_recovery(budget.path)
        next_transport=AuthorizedPiTransport(recovered)
        next_transport.recovery=RaceCheckpoint(self.root/'checkpoint','test',resume=True)
        with patch('full_race.pi_transport.PiSdkTransport.complete',side_effect=AssertionError('must not buy again')):
            self.assertEqual(next_transport.complete('{"team_id":"1"}',timeout_seconds=20,max_output_tokens=768),'saved reply')
        self.assertEqual(len(recovered.data['calls']),1)
        self.assertGreater(recovered.data['charged_usd'],0)
        self.assertEqual(recovered.data['reserved_usd'],0)
        self.assertEqual(recovered.data['status'],'STOPPED_UNCERTAIN')  # No new dispatch authorized.
        approved=LiveBudget.resume_approved(budget.path,authorized_run=RUN_ID,
            user_instruction='offline fixture approval; do not dispatch')
        self.assertEqual(approved.data['status'],'READY')
        self.assertEqual(approved.data['charged_usd'],recovered.data['charged_usd'])
        self.assertEqual(len(approved.data['calls']),1)


if __name__=='__main__': unittest.main()
