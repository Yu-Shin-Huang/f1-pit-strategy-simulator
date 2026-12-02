from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from full_race.agent_contract import AgentConfig,MockTransport
from full_race.agent_smoke import run_smoke
from full_race.agent_payoff_guidance import payoff_instruction
from full_race.pi_live import LiveBudget,AuthorizedPiTransport,PAYOFF_READ_RUN_ID,REVISION_RUN_ID


class PayoffGuidanceTests(unittest.TestCase):
    def settings(self,**changes):
        return replace(AgentConfig(pre_race_planning=True,memory_enabled=True,informed_context=True,
            payoff_assistance=True,payoff_guidance=True,response_recovery=True,timeout_seconds=1,
            max_request_bytes=32000,payoff_max_bytes=24000),**changes)
    def test_explicit_instruction_only_accompanies_delivered_table(self):
        _,_,teams,_=run_smoke(agent_config=self.settings())
        for team in teams:
            for row in team.records:
                text=row['request']['instruction']; table=row['request']['context']['payoff_forecasts']
                if table is None:self.assertNotIn('Before choosing, READ',text)
                else:
                    self.assertIn(payoff_instruction(),text)
                    self.assertIn('SAME rival action tuple',text)
                    self.assertIn('expected finishing position first',text)
                    self.assertIn('your team_id in cars',text)
                    self.assertIn('explicitly say why',text)
    def test_budget_omission_removes_read_missing_table_instruction(self):
        _,_,teams,_=run_smoke(agent_config=self.settings(payoff_max_bytes=1))
        for team in teams:
            for row in team.records[1:]:
                self.assertIsNone(row['request']['context']['payoff_forecasts'])
                self.assertNotIn('Before choosing, READ',row['request']['instruction'])
                self.assertIn('Numerical forecasts omitted',row['request']['instruction'])
    def test_default_and_invalid_feature_configuration(self):
        self.assertFalse(AgentConfig().payoff_guidance)
        with self.assertRaises(ValueError):AgentConfig(payoff_guidance=True)
        with self.assertRaises(ValueError):self.settings(payoff_guidance=1)
    def test_new_single_race_scope_is_bounded_and_old_scopes_remain_closed(self):
        with tempfile.TemporaryDirectory(dir='.') as folder:
            root=Path(folder)
            budget=LiveBudget(root/'new.json',authorized_run=PAYOFF_READ_RUN_ID,max_calls=246)
            self.assertEqual(budget.data['limit_usd'],.15)
            transport=AuthorizedPiTransport(budget);self.assertTrue(transport.correction_calls_authorized)
            transport.close() # no process was started
            old=LiveBudget(root/'old.json',authorized_run=REVISION_RUN_ID)
            legacy=AuthorizedPiTransport(old);self.assertFalse(legacy.correction_calls_authorized);legacy.close()
            with self.assertRaises(ValueError):LiveBudget(root/'bad.json',authorized_run=PAYOFF_READ_RUN_ID,max_calls=247)
            with self.assertRaises(ValueError):LiveBudget(root/'bad.json',authorized_run=PAYOFF_READ_RUN_ID,max_calls=246,limit=.151)
    def test_single_race_runner_with_python_mock_only(self):
        from full_race.agent_payoff_first_rotation import prepare,execute
        class BudgetedMock(MockTransport):
            verified_token_usage=True
            def __init__(self,budget):super().__init__();self.budget=budget
            def complete(self,*args,**kwargs):
                call=self.budget.reserve(kwargs['max_output_tokens'])
                result=super().complete(*args,**kwargs)
                self.budget.settle(call,dict(input=100,output=10,cacheRead=0,cacheWrite=0,totalTokens=110))
                return result
        with tempfile.TemporaryDirectory(dir='.') as folder:
            experiment,proposal=prepare(folder)
            experiment=replace(experiment,config=replace(experiment.config,race_laps=6))
            with patch('full_race.agent_payoff_first_rotation.AuthorizedPiTransport',BudgetedMock),patch('builtins.print'):
                result=execute(experiment,proposal,folder)
            self.assertEqual(result['status'],'COMPLETE');self.assertEqual(result['completed_laps'],6)
            self.assertEqual(result['fallbacks'],0);self.assertEqual(result['api_attempts'],13)
            self.assertTrue(result['response_replay'])
