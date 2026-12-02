from copy import deepcopy
from dataclasses import replace
import json
import time
import unittest
from full_race.agent_contract import AgentConfig,encode,decode_action
from full_race.agent_controller import OfflineAgentController
from full_race.agent_response_recovery import repair_response,single_object
from full_race.agent_smoke import run_smoke
from full_race.agent_model_brief import model_brief
from full_race.agent_comparison import RecordedResponseTransport
from full_race.pi_live import AuthorizedPiTransport


class Script:
    paid=False
    verified_token_usage=True
    def __init__(self,responses):self.responses=list(responses);self.requests=[]
    def complete(self,request_json,**kwargs):
        self.requests.append(json.loads(request_json))
        reply=self.responses[len(self.requests)-1]
        if isinstance(reply,Exception):raise reply
        return reply


class ResponseRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config,_,cls.previous,_=run_smoke()
        cls.observation=deepcopy(cls.previous[0].records[1]['request']['observation'])
    def team(self,responses,**changes):
        settings=replace(AgentConfig(response_recovery=True,timeout_seconds=.1),**changes)
        transport=responses if hasattr(responses,'complete') else Script(responses)
        return OfflineAgentController('1',self.config,self.previous[0].plan,transport,settings)
    def choose(self,team):
        return team._request('PACE',1,deepcopy(self.observation),
            [dict(mode='Push'),dict(mode='Conserve'),dict(mode='Normal')],dict(mode='Conserve'))
    def test_legal_action_survives_long_reason_without_second_call(self):
        raw=encode(dict(mode='Push',reason='x'*300));team=self.team([raw])
        action,reason=self.choose(team)
        self.assertEqual(action,dict(mode='Push'));self.assertEqual(len(reason),240)
        record=team.records[-1];self.assertFalse(record['used_fallback'])
        self.assertEqual(record['raw_response'],raw);self.assertIn('reason_truncated',record['format_warnings'])
        self.assertEqual(len(team.transport.requests),1)
    def test_unicode_truncation_does_not_expand_normalized_byte_budget(self):
        raw=json.dumps(dict(mode='Push',reason='🚗'*300),ensure_ascii=False)
        team=self.team([raw]);action,reason=self.choose(team)
        self.assertEqual(action,dict(mode='Push'));self.assertEqual(len(reason),240)
        self.assertLess(len(team.records[-1]['normalized_response'].encode()),4096)
    def test_each_correction_attempt_is_included_in_usage_totals(self):
        class Accounting(Script):
            last_api_requests=1
            last_charge_usd=.001
        team=self.team(Accounting(['{"mode":"BAD","reason":"Bad"}',encode(dict(mode='Push',reason='Fine'))]))
        self.choose(team);self.assertEqual(team.records[-1]['api_requests'],2)
        self.assertAlmostEqual(team.records[-1]['api_cost_usd'],.002)
        self.assertEqual(team._calls,2)
    def test_one_object_in_prose_or_markdown_is_recovered(self):
        for prefix,suffix in [('Here is the response: ',' Done.'),('```json\n','\n```')]:
            team=self.team([prefix+encode(dict(mode='Push',reason='Keep {braces} as text.'))+suffix])
            self.assertEqual(self.choose(team)[0],dict(mode='Push'))
            self.assertEqual(len(team.transport.requests),1)
            self.assertIn('json_recovered_from_prose',team.records[-1]['format_warnings'])
    def test_multiple_objects_or_nested_object_in_broken_outer_are_not_salvaged(self):
        for raw in ('{"mode":"Push","reason":"A"} {"mode":"Normal","reason":"B"}',
                    '{"outer":{"mode":"Push","reason":"A"}',
                    '[{"mode":"Push","reason":"A"}]',
                    '{"mode":"Push","reason":"A"} {'):
            with self.assertRaises(ValueError):repair_response(raw,AgentConfig(),'PACE')
    def test_duplicate_keys_and_nonfinite_values_remain_errors(self):
        for raw in ('{"mode":"Push","mode":"Normal","reason":"A"}',
                    '{"mode":"Push","reason":"A","bad":NaN}'):
            with self.assertRaises(ValueError):repair_response(raw,AgentConfig(),'PACE')
    def test_one_correction_freezes_observation_legal_actions_and_context(self):
        team=self.team([encode(dict(mode='INVALID',reason='Bad')),encode(dict(mode='Push',reason='Corrected'))])
        action,_=self.choose(team);self.assertEqual(action,dict(mode='Push'))
        first,second=team.transport.requests
        self.assertEqual({k:v for k,v in first.items() if k!='instruction'},
                         {k:v for k,v in second.items() if k!='instruction'})
        self.assertIn('illegal action',second['instruction'])
        record=team.records[-1];self.assertTrue(record['correction_succeeded'])
        self.assertFalse(record['used_fallback']);self.assertEqual(len(record['attempts']),2)
        self.assertIn('INVALID',record['attempts'][0]['raw_response'])
    def test_second_invalid_response_falls_back_without_third_call(self):
        team=self.team(['{"reason":"Missing action"}','{"mode":"BAD","reason":"Again"}'])
        self.assertEqual(self.choose(team)[0],dict(mode='Conserve'))
        self.assertEqual(len(team.transport.requests),2);self.assertTrue(team.records[-1]['used_fallback'])
    def test_transport_error_or_timeout_never_resends(self):
        for error in (TimeoutError('deadline'),RuntimeError('provider error')):
            team=self.team([error]);self.choose(team)
            self.assertEqual(len(team.transport.requests),1)
            self.assertTrue(team.records[-1]['used_fallback'])
        class Slow(Script):
            def complete(self,*args,**kwargs):time.sleep(.04);return super().complete(*args,**kwargs)
        team=self.team(Slow([encode(dict(mode='Push',reason='Late'))]),timeout_seconds=.005)
        self.choose(team);self.assertFalse(team.records[-1]['correction_attempted'])
    def test_call_budget_and_disabled_correction_prevent_extra_attempt(self):
        for changes in (dict(max_calls=1),dict(max_correction_attempts=0)):
            team=self.team(['{"mode":"BAD","reason":"Bad"}'],**changes)
            self.choose(team);self.assertEqual(len(team.transport.requests),1)
            self.assertTrue(team.records[-1]['used_fallback'])
    def test_paid_correction_is_not_enabled_by_offline_policy(self):
        class PaidStub(AuthorizedPiTransport):
            # Pure scripted transport; no parent constructor, Node, auth or network.
            def __init__(self):self.requests=[]
            def complete(self,request_json,**kwargs):
                self.requests.append(json.loads(request_json));return '{"mode":"BAD","reason":"Bad"}'
        team=self.team(PaidStub());self.choose(team)
        self.assertEqual(len(team.transport.requests),1)
        self.assertEqual(team.records[-1]['correction_skipped_reason'],'paid_correction_not_authorized')
    def test_correction_budget_does_not_remove_forecasts_or_other_inputs(self):
        team=self.team(['{"mode":"BAD","reason":"Bad"}'])
        # Fit original exactly, leaving no room for correction feedback.
        probe=self.team([encode(dict(mode='Push',reason='Valid'))]);self.choose(probe)
        initial_bytes=len(encode(probe.records[-1]['request']).encode())
        team.agent_config=replace(team.agent_config,max_request_bytes=initial_bytes)
        self.choose(team);self.assertEqual(len(team.transport.requests),1)
        self.assertEqual(team.records[-1]['correction_skipped_reason'],'correction_request_exceeds_budget')
    def test_hard_response_size_limit_is_not_softened_or_resent(self):
        team=self.team([encode(dict(mode='Push',reason='x'*5000))]);self.choose(team)
        self.assertTrue(team.records[-1]['used_fallback']);self.assertEqual(len(team.transport.requests),1)
    def test_old_policy_stays_strict_for_historical_replays(self):
        team=self.team([encode(dict(mode='Push',reason='x'*300))],response_recovery=False)
        self.assertEqual(self.choose(team)[0],dict(mode='Conserve'))
        self.assertNotIn('attempts',team.records[-1])
    def test_attempts_replay_without_any_agent(self):
        team=self.team(['{"mode":"BAD","reason":"Bad"}',encode(dict(mode='Push',reason='Fine'))])
        expected=self.choose(team)[0]
        transport=RecordedResponseTransport(team.records);replayed=self.team(transport)
        self.assertEqual(self.choose(replayed)[0],expected)
        self.assertEqual(transport.index,2);self.assertIsNone(transport.error)
    def test_replay_does_not_invent_correction_if_source_had_none(self):
        team=self.team(['{"mode":"BAD","reason":"Bad"}'],max_correction_attempts=0)
        self.choose(team);transport=RecordedResponseTransport(team.records)
        replayed=self.team(transport) # one correction configured, but source granted none
        self.choose(replayed)
        self.assertEqual(transport.index,1);self.assertIsNone(transport.error)
        self.assertTrue(replayed.records[-1]['used_fallback'])
    def test_saved_full_fixture_replays_both_attempts_without_pi(self):
        from full_race.agent_contract import MockTransport
        from full_race.monte_carlo import run_batch
        from full_race.phase_six_evaluation import full_distance_experiment
        from full_race.evaluation_report import save_batch_evidence,load_batch_evidence
        from full_race.agent_comparison import replay_responses
        from pathlib import Path
        import tempfile
        class OneBadReply(MockTransport):
            def __init__(self):super().__init__();self.bad_sent=False
            def complete(self,request_json,**kwargs):
                request=json.loads(request_json)
                if request['stage']=='PACE' and not self.bad_sent:
                    self.bad_sent=True
                    return encode(dict(mode='INVALID',reason='Correction fixture.'))
                return super().complete(request_json,**kwargs)
        base=full_distance_experiment((0,))
        experiment=replace(base,config=replace(base.config,race_laps=6),
            assignments=(('pi_fake','fixed','fixed'),),
            pi_settings=AgentConfig(pre_race_planning=True,memory_enabled=True,informed_context=True,
                response_recovery=True,timeout_seconds=1,max_calls=26))
        batch=run_batch(experiment,pi_transport_factory=lambda car,settings:OneBadReply())
        self.assertFalse(batch.failures)
        with tempfile.TemporaryDirectory(dir='.') as directory:
            save_batch_evidence(batch,Path(directory))
            saved=load_batch_evidence(Path(directory)/'races.json.gz')
            rows=dict(saved.races[0].agent_histories)['1']
            self.assertEqual(len(rows),13)
            self.assertEqual(sum(len(row['attempts']) for row in rows),14)
            self.assertFalse(any(row['used_fallback'] for row in rows))
            self.assertTrue(replay_responses(saved.experiment,saved.races[0]))
    def test_invalid_recovery_configuration_is_rejected(self):
        for changes in (dict(max_correction_attempts=2),dict(max_correction_attempts=True),dict(response_recovery=1)):
            with self.assertRaises(ValueError):AgentConfig(**changes)


class PitJustificationRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config,_,cls.teams,_=run_smoke(agent_config=AgentConfig(pre_race_planning=True,memory_enabled=True))
        cls.obs=deepcopy(next(row for row in cls.teams[0].records if row['stage']=='PIT')['request']['observation'])
        cls.stage_lap=cls.obs['lap'];cls.destination=cls.obs['own']['remaining_tire_sets'][0]['set_id']
    def make(self,responses):
        team=OfflineAgentController('1',self.config,self.teams[0].plan,Script(responses),
            AgentConfig(pre_race_planning=True,memory_enabled=True,informed_context=True,response_recovery=True,timeout_seconds=.1))
        team._private_plan=self.teams[0].private_plan
        team._public_model=model_brief(self.config,dict(clean_air_pace_offset=0.,degradation_multiplier=1.,warmup_multiplier=1.))
        return team
    def choose(self,team):
        return team._request('PIT',self.stage_lap,deepcopy(self.obs),
            [dict(destination_set_id=None),dict(destination_set_id=self.destination)],dict(destination_set_id=None))
    def justification(self):
        return dict(why_now='Consider current wear.',why_this_tyre='Suitable remaining stint.',
            benefit_vs_pit_loss='Uncertain; no precise saving asserted.',compound_rule_status='Reassess required compounds.')
    def test_long_justification_keeps_legal_pit_action(self):
        justification=self.justification();justification['why_now']='x'*200
        team=self.make([encode(dict(destination_set_id=self.destination,reason='Pit',pit_justification=justification))])
        self.assertEqual(self.choose(team)[0],dict(destination_set_id=self.destination))
        self.assertEqual(len(team.records[-1]['pit_justification']['why_now']),140)
        self.assertEqual(len(team.transport.requests),1)
    def test_missing_required_justification_gets_one_correction(self):
        team=self.make([encode(dict(destination_set_id=self.destination,reason='Pit')),
            encode(dict(destination_set_id=self.destination,reason='Pit',pit_justification=self.justification()))])
        self.assertEqual(self.choose(team)[0],dict(destination_set_id=self.destination))
        self.assertTrue(team.records[-1]['correction_succeeded'])
    def test_optional_invalid_memory_does_not_retry_or_reject_action(self):
        team=self.make([encode(dict(destination_set_id=None,reason='Stay',memory_update={'other_team':'wrong'}))])
        self.assertEqual(self.choose(team)[0],dict(destination_set_id=None))
        self.assertEqual(team.records[-1]['memory_status'],'rejected')
        self.assertFalse(team.records[-1]['used_fallback']);self.assertEqual(len(team.transport.requests),1)
