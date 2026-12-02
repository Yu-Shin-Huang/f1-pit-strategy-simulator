from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import json
import unittest
from full_race.agent_contract import AgentConfig,decode_action,encode,validate_request
from full_race.agent_context_revision import upgraded_request
from full_race.agent_model_brief import model_brief,own_progress,validate_context
from full_race.phase_six_evaluation import full_distance_experiment
from full_race.physics import calculate_lap_time
from full_race.models import create_initial_state,SelectStartingTire,DriverPaceMode,RaceControlStatus,RaceControlState,StayOut
from full_race.transitions import transition
from full_race.monte_carlo import run_batch

class AgentModelBriefTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config=full_distance_experiment((0,)).config
        cls.performance=dict(clean_air_pace_offset=0.,degradation_multiplier=1.,warmup_multiplier=1.)
        cls.brief=model_brief(cls.config,cls.performance)
        # Synthetic old-protocol records: the suite never requires a paid pilot.
        class Script:
            paid=False
            def complete(self,request_json,**kwargs):
                request=json.loads(request_json);stage=request['stage'];lap=request['lap']
                if stage=='START':
                    return encode(dict(set_id='M1',reason='Offline fixture.',private_plan=dict(
                        team_id=request['team_id'],tire_sequence=['M1','H1','S1'],
                        pit_windows=[dict(earliest_lap=20,latest_lap=25),dict(earliest_lap=42,latest_lap=47)],
                        pace_approach='Normal',contingencies=dict(sc='Review',vsc='Review',traffic='Review'))))
                if stage=='PACE': return encode(dict(mode='Normal',reason='Offline fixture.'))
                return encode(dict(destination_set_id='H1' if lap==20 else 'S1' if lap==22 else None,reason='Offline fixture.'))
        experiment=replace(full_distance_experiment((0,)),assignments=(('pi_fake','fixed','fixed'),),
            pi_settings=AgentConfig(pre_race_planning=True,memory_enabled=True,timeout_seconds=1))
        batch=run_batch(experiment,pi_transport_factory=lambda car,settings:Script())
        if batch.failures: raise AssertionError(batch.failures[0].error)
        cls.race=batch.races[0];cls.rows=dict(cls.race.agent_histories)['1']
        cls.settings=replace(AgentConfig(pre_race_planning=True,memory_enabled=True),informed_context=True,max_request_bytes=32000)
    def request(self,stage,lap=None):
        row=next(row for row in self.rows if row['stage']==stage and row['lap']==lap)
        return upgraded_request(row,self.rows,self.brief,self.settings)
    def test_numeric_example_matches_engine_at_twenty_normal_laps(self):
        for example in self.brief['examples']:
            tire=next(tire for tire in self.config.available_inventory.sets if tire.compound.value==example['compound'])
            state=replace(create_initial_state(self.config,SelectStartingTire(tire.set_id)),effective_wear_units=2000)
            self.assertAlmostEqual(calculate_lap_time(self.config,state).degradation_loss,example['degradation_seconds'])
        self.assertEqual(next(x['degradation_seconds'] for x in self.brief['examples'] if x['compound']=='Soft'),2.8)
    def test_normal_and_controlled_wear_match_documented_override(self):
        state=create_initial_state(self.config,SelectStartingTire('H1'))
        for mode in DriverPaceMode:
            green=transition(self.config,state,StayOut(mode));self.assertEqual(green.wear_increment_units,self.config.pace_mode_model(mode).wear_increment_units)
            for state_enum,params in ((RaceControlState.VSC,self.config.vsc_parameters),(RaceControlState.SAFETY_CAR,self.config.safety_car_parameters)):
                result=transition(self.config,state,StayOut(mode),race_control_status=RaceControlStatus(state=state_enum))
                self.assertEqual(result.wear_increment_units,max(1,round(100*params.tire_wear_multiplier)))
    def test_current_progress_uses_only_executed_stops(self):
        request=self.request('PIT',22);progress=request['context']['own_progress']
        self.assertEqual(progress['pit_history'],[dict(lap=20,from_set='M1',to_set='H1')])
        self.assertEqual(progress['stops_remaining'],1);self.assertTrue(progress['compound_requirement_satisfied'])
        self.assertEqual(progress['remaining_laps_including_current'],40)
        self.assertEqual(progress['next_advisory_window'],dict(earliest_lap=42,latest_lap=47))
    def test_brief_persists_without_solved_start_plan_or_other_private_data(self):
        start=self.request('START');pace=self.request('PACE',22)
        self.assertEqual(start['context']['public_model'],pace['context']['public_model'])
        self.assertIsNone(start['context']['private_plan']);self.assertIsNone(start['context']['payoff_forecasts'])
        self.assertIn('One stop is allowed',start['instruction'])
        self.assertEqual(pace['context']['own_progress']['current_nominal_pit_loss_seconds'],22)
    def test_pit_requires_bounded_justification_stay_does_not(self):
        request=self.request('PIT',22);legal=request['legal_actions']
        with self.assertRaises(ValueError): decode_action(encode(dict(destination_set_id='S1',reason='Pit')), 'PIT',legal,self.settings)
        justification=dict(why_now='Current tyre condition.',why_this_tyre='Remaining stint.',benefit_vs_pit_loss='Uncertain, not quantified.',compound_rule_status='Already satisfied.')
        action,reason=decode_action(encode(dict(destination_set_id='S1',reason='Pit',pit_justification=justification)),'PIT',legal,self.settings)
        self.assertEqual(action,dict(destination_set_id='S1'))
        decode_action(encode(dict(destination_set_id=None,reason='Stay')),'PIT',legal,self.settings)
        with self.assertRaises(ValueError): decode_action(encode(dict(destination_set_id=None,reason='Stay',pit_justification=justification)),'PIT',legal,self.settings)
        justification['why_now']='x'*141
        with self.assertRaises(ValueError): decode_action(encode(dict(destination_set_id='S1',reason='Pit',pit_justification=justification)),'PIT',legal,self.settings)
    def test_context_rejects_extra_hidden_objects_and_future_stops(self):
        for mutation in ('extra','nested','future'):
            request=deepcopy(self.request('PIT',22))
            if mutation=='extra': request['context']['public_model']['rival_wear']=0
            elif mutation=='nested': request['context']['public_model']['own_nominal_car']['degradation_multiplier']={'rival_wear':0}
            else: request['context']['own_progress']['pit_history'][0]['lap']=22
            with self.assertRaises(ValueError): validate_request(request)
    def test_legacy_schema_and_old_one_stop_plan_remain_valid(self):
        validate_request(self.rows[0]['request']);self.assertNotIn('public_model',self.rows[0]['request']['context'])
        from full_race.agent_planning import validate_private_plan
        plan=dict(team_id='1',tire_sequence=['H1','M1'],pit_windows=[dict(earliest_lap=35,latest_lap=35)],pace_approach='Normal',contingencies=dict(sc='Review',vsc='Review',traffic='Review'))
        validate_private_plan(plan,'1','H1',self.config)
