import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from full_race.pi_live import LiveBudget,AuthorizedPiTransport,RUN_ID,REVISION_RUN_ID,INPUT_BOUND
from full_race.agent_smoke import run_smoke
from full_race.agent_contract import encode


def usage(input=100,output=10,cache=0):
    return dict(input=input,output=output,cacheRead=cache,cacheWrite=0,totalTokens=input+output+cache)

class LiveBudgetTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir='.'); self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'budget.json'
    def budget(self,**kwargs): return LiveBudget(self.path,authorized_run=RUN_ID,**kwargs)
    def test_settles_actual_tokens_and_durable_metadata(self):
        budget=self.budget(); call=budget.reserve(768)
        self.assertGreater(budget.data['reserved_usd'],0)
        budget.settle(call,usage(cache=100))
        self.assertAlmostEqual(budget.data['charged_usd'],.000016)
        self.assertEqual(json.loads(self.path.read_text())['reserved_usd'],0)
        with self.assertRaises(ValueError): budget.settle(call,usage())
        with self.assertRaises(FileExistsError): self.budget()
    def test_prevents_overshoot_and_unresolved_dispatch(self):
        budget=self.budget(limit=.009)
        call=budget.reserve(768)
        with self.assertRaises(RuntimeError): budget.reserve(768)
        self.assertGreater(budget.data['reserved_usd'],0)
        self.assertEqual(budget.data['status'],'STOPPED_LIMIT')
    def test_reservation_that_would_exceed_limit_is_not_dispatched(self):
        budget=self.budget(limit=.001)
        with self.assertRaises(RuntimeError): budget.reserve(1024)
        self.assertEqual(budget.data['calls'],[])
    def test_missing_or_out_of_bounds_usage_keeps_reservation(self):
        budget=self.budget(); call=budget.reserve(768)
        for data in ({},usage(output=769),usage(input=INPUT_BOUND+1),usage(input=0,output=0)):
            with self.assertRaises(ValueError): budget.settle(call,data)
        budget.halt('unknown charge')
        with self.assertRaises(RuntimeError): budget.reserve(768)
        self.assertGreater(budget.data['reserved_usd'],0)
    def test_notification_and_maximum_call_count(self):
        budget=self.budget(max_calls=1); budget.data['charged_usd']=1.999999
        with patch('builtins.print') as notify:
            budget.settle(budget.reserve(768),usage())
        notify.assert_called_once(); self.assertTrue(budget.data['notify_reached'])
        with self.assertRaises(RuntimeError): budget.reserve(768)
    def test_transport_records_usage_without_network(self):
        budget=self.budget(); transport=AuthorizedPiTransport(budget)
        request=encode(run_smoke()[2][0].records[0]['request'])
        def complete(self,*args,**kwargs):
            self.records.append(dict(metadata=dict(usage=usage()),raw_response='{}')); return '{}'
        with patch('full_race.pi_transport.PiSdkTransport.complete',complete):
            self.assertEqual(transport.complete(request,timeout_seconds=3,max_output_tokens=768),'{}')
        self.assertEqual(len((self.path.parent/'requests.jsonl').read_text().splitlines()),1)
        self.assertAlmostEqual(transport.last_charge_usd,.000015)
    def test_rejects_scope_expansion(self):
        with self.assertRaises(ValueError): self.budget(limit=4.01)
        with self.assertRaises(ValueError): LiveBudget(self.path,authorized_run='other')

    def test_cache_write_rate_is_reserved_and_reconciled(self):
        budget=self.budget(); call=budget.reserve(768)
        data=usage(input=0,output=10); data.update(cacheWrite=INPUT_BOUND,totalTokens=INPUT_BOUND+10)
        self.assertGreaterEqual(budget.data['reserved_usd'],INPUT_BOUND*.125/1e6)
        budget.settle(call,data)
        self.assertAlmostEqual(budget.data['charged_usd'],(INPUT_BOUND*.125+10*.5)/1e6)

    def test_revised_run_uses_separate_one_dollar_authorization(self):
        budget=LiveBudget(self.path,authorized_run=REVISION_RUN_ID)
        self.assertEqual(budget.data['limit_usd'],1.)
        self.assertEqual(budget.data['notify_usd'],.8)
        self.assertEqual(budget.data['run_id'],REVISION_RUN_ID)
        with self.assertRaises(ValueError): LiveBudget(self.path.parent/'other.json',authorized_run=REVISION_RUN_ID,limit=1.01)

    def test_manual_retry_retains_unknown_cost_and_enforces_original_cap(self):
        from full_race.pi_live import PAYOFF_READ_RUN_ID
        budget=LiveBudget(self.path,authorized_run=PAYOFF_READ_RUN_ID,max_calls=246)
        first=budget.reserve(768);bound=budget.data['reserved_usd'];budget.halt('provider failure')
        resumed=LiveBudget.resume_after_user_retry(self.path,authorized_run=PAYOFF_READ_RUN_ID,user_instruction='try again')
        self.assertEqual(resumed.data['reserved_usd'],0)
        self.assertEqual(resumed.data['unresolved_prior_usd'],bound)
        self.assertEqual(resumed.data['calls'][first-1]['status'],'UNCERTAIN_RESERVED')
        second=resumed.reserve(768);resumed.settle(second,usage())
        self.assertEqual(resumed.data['unresolved_prior_usd'],bound)
        resumed.data['charged_usd']=.14
        with self.assertRaises(RuntimeError):resumed.reserve(768)
        self.assertEqual(resumed.data['status'],'STOPPED_LIMIT')

    def test_manual_resume_cannot_reopen_other_runs_or_run_automatically(self):
        from full_race.pi_live import PAYOFF_READ_RUN_ID
        budget=LiveBudget(self.path,authorized_run=PAYOFF_READ_RUN_ID,max_calls=246)
        budget.reserve(768);budget.halt('provider failure')
        with self.assertRaises(ValueError):LiveBudget.resume_after_user_retry(self.path,authorized_run=PAYOFF_READ_RUN_ID,user_instruction='automatic')
        with self.assertRaises(ValueError):LiveBudget.resume_after_user_retry(self.path,authorized_run=RUN_ID,user_instruction='try again')
        resumed=LiveBudget.resume_after_user_retry(self.path,authorized_run=PAYOFF_READ_RUN_ID,user_instruction='try again')
        with self.assertRaises(ValueError):LiveBudget.resume_after_user_retry(self.path,authorized_run=PAYOFF_READ_RUN_ID,user_instruction='try again')
