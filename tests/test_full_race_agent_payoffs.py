from copy import deepcopy
from dataclasses import replace
from itertools import product
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from full_race.agent_contract import AgentConfig, MockTransport, PUBLIC_RIVAL_FIELDS, validate_request
from full_race.agent_controller import OfflineAgentController
from full_race.agent_memory_smoke import run_memory_smoke
from full_race.agent_payoffs import TeamPayoffBuilder, validate_table
from full_race.agent_payoff_smoke import run_payoff_smoke
from full_race.controllers import MultiCarRaceRunner
from full_race.multi_car_environment import MultiCarRaceEnvironment
from full_race.models import DriverPaceMode, StayOut
from tests.test_full_race_pi_bridge import SDK_AVAILABLE


class AgentPayoffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample,cls.previous = run_memory_smoke(sdk=False)

    def setup_race(self):
        environment=MultiCarRaceEnvironment(self.sample.config,self.sample.entries)
        teams=tuple(OfflineAgentController(old.car_id,self.sample.config,old.plan,MockTransport(),
                    AgentConfig(pre_race_planning=True,memory_enabled=True,payoff_assistance=True,
                                max_request_bytes=32000,payoff_max_bytes=24000)) for old in self.previous)
        runner=MultiCarRaceRunner(environment,teams); runner.start()
        return environment,teams,runner

    def test_complete_cartesian_table_and_no_solver_path(self):
        environment,teams,runner=self.setup_race()
        with (patch('full_race.game_team.GameTheoryTeamController._tree',side_effect=AssertionError('no response solver')),
              patch('full_race.starting_game.solve_starting_game',side_effect=AssertionError('no equilibrium'))):
            runner.step()
        for team in teams:
            row=team.records[1]; table=row['request']['context']['payoff_forecasts']
            self.assertEqual(table['row_count'],81)
            self.assertEqual([tuple(item[0]) for item in table['rows']],list(product(*table['action_options'])))
            self.assertEqual(table['conditioned_on'],[])
            self.assertEqual(table['own_pace'],None)
            validate_table(table,row['request'])
            self.assertFalse({'recommended_action','equilibrium','best_response','selected_path'} & set(table))

    def test_visible_pit_conditions_and_fixed_own_pace(self):
        _,teams,runner=self.setup_race(); runner.step()
        table=teams[2].records[2]['request']['context']['payoff_forecasts']
        self.assertEqual(table['row_count'],9)
        self.assertEqual([item['car_id'] for item in table['conditioned_on']],['1'])
        self.assertTrue(all(row[0][0]=='Stay/Normal' for row in table['rows']))
        self.assertTrue(all(row[0][2].endswith('/'+table['own_pace']) for row in table['rows']))
        self.assertEqual(table['own_pace'],teams[2]._mode.value)
        self.assertEqual(len(table['action_options'][1]),3)  # Hidden adjacent car remains hypothetical.

    def test_numerical_forecast_matches_authoritative_joint_evaluator(self):
        environment,teams,_=self.setup_race()
        view=environment.observe().for_car('3'); builder=teams[2]._payoff_builder
        table=builder.build(view,'PACE')
        states=builder.estimator._estimated_states(view)
        order=tuple(table['cars'])
        payoff=builder.evaluator.evaluate(order,states,
            {car.car_id:car.cumulative_elapsed_time for car in view.shared.classification.ordered_cars},
            {car:StayOut(DriverPaceMode.NORMAL) for car in order},view.shared.race_control)
        row=next(row for row in table['rows'] if row[0]==['Stay/Normal']*3)
        self.assertEqual(row[1],[round(dict(payoff.expected_positions)[car],6) for car in order])
        self.assertEqual(row[2],[round(dict(payoff.expected_times)[car],3) for car in order])

    def test_public_only_opponents_and_no_future_seed_peeking(self):
        environment,teams,runner=self.setup_race(); view=environment.observe().for_car('1')
        builder=teams[0]._payoff_builder; original=builder.build(view,'PACE')
        rivals=tuple(SimpleNamespace(**{key:getattr(rival,key) for key in PUBLIC_RIVAL_FIELDS},
                      actual_wear='PRIVATE',private_plan='PRIVATE',actual_pace='Push') for rival in view.competitors)
        self.assertEqual(original,builder.build(replace(view,competitors=rivals),'PACE'))
        other=TeamPayoffBuilder('1',replace(self.sample.config,race_seed=999,race_control_events=()),teams[0].plan)
        self.assertEqual(original,other.build(view,'PACE'))
        runner.step()
        view=environment.observe().for_car('1')
        original=builder.build(view,'PACE')
        changed=replace(view,own=replace(view.own,effective_wear_units=view.own.effective_wear_units+10))
        self.assertNotEqual(original,builder.build(changed,'PACE'))

    def test_tampered_missing_rows_and_hidden_commitments_rejected(self):
        _,teams,runner=self.setup_race(); runner.step()
        request=deepcopy(teams[2].records[1]['request'])
        table=request['context']['payoff_forecasts']; table['rows'].pop(); table['row_count']-=1
        with self.assertRaises(ValueError): validate_request(request)
        request=deepcopy(teams[2].records[1]['request'])
        request['context']['payoff_forecasts']['conditioned_on']=[dict(car_id='2',position=2,pits=False,destination_compound=None)]
        with self.assertRaises(ValueError): validate_request(request)

    def test_assisted_disabled_and_budget_fallback_do_not_force_actions(self):
        off,teams=run_payoff_smoke(False,sdk=False)
        on,assisted=run_payoff_smoke(True,sdk=False)
        omitted,budgeted=run_payoff_smoke(True,budget=1,sdk=False)
        self.assertEqual(off.history,on.history)
        self.assertEqual(on.history,omitted.history)
        for team in budgeted:
            for row in team.records[1:]:
                self.assertEqual(row['payoff_info']['status'],'omitted_table_budget')
                self.assertIsNone(row['request']['context']['payoff_forecasts'])
                self.assertGreater(row['payoff_info']['rows_computed'],0)
                self.assertFalse(row['used_fallback'])
        _,small=run_payoff_smoke(True,sdk=False,request_budget=6000)
        self.assertTrue(any(row['payoff_info']['status']=='omitted_request_budget' for team in small for row in team.records))
        self.assertFalse(any(row['used_fallback'] for team in small for row in team.records))
        with self.assertRaises(ValueError): AgentConfig(payoff_assistance=True)

    def test_infeasible_terminal_rows_remain_explicit(self):
        _,teams=run_payoff_smoke(True,sdk=False)
        table=next(row['payoff_table'] for row in teams[0].records if row['lap']==5 and row['stage']=='PACE')
        invalid=[row for row in table['rows'] if not row[3]]
        self.assertTrue(invalid)
        self.assertTrue(all(value is None for row in invalid for column in row[1:3] for value in column))

    @unittest.skipUnless(SDK_AVAILABLE,'installed Pi SDK required')
    def test_real_sdk_assisted_race_is_offline(self):
        teams=()
        try:
            with patch('socket.socket.connect',side_effect=AssertionError('network forbidden')) as network:
                _,teams=run_payoff_smoke()
                self.assertEqual(network.call_count,0)
            self.assertEqual(sum(row['payoff_info']['status']=='included' for team in teams for row in team.records),36)
            self.assertFalse(any(row['used_fallback'] for team in teams for row in team.records))
        finally:
            for team in teams: team.transport.close()


if __name__=='__main__': unittest.main()
