from copy import deepcopy
from dataclasses import replace
import unittest
from unittest.mock import patch

from full_race.agent_contract import AgentConfig, request_schema, validate_request, encode
from full_race.agent_planning import PROFILES, profile_context, validate_private_plan, fallback_private_plan
from full_race.agent_planning_smoke import run_planning_smoke
from full_race.models import Pit
from tests.test_full_race_pi_bridge import SDK_AVAILABLE


class AgentPlanningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.environment, cls.teams = run_planning_smoke(sdk=False)

    def test_profiles_competent_and_identical_choices_allowed(self):
        self.assertEqual(set(PROFILES),{'neutral','redbull','mercedes','ferrari'})
        self.assertEqual(len({profile_context(key)['objective'] for key in PROFILES}),1)
        self.assertEqual(len({tuple(team.private_plan['tire_sequence']) for team in self.teams}),1)
        self.assertEqual([team.records[0]['request']['context']['personality']['id'] for team in self.teams],
                         ['redbull','mercedes','ferrari'])

    def test_plan_legality_and_mutation_isolation(self):
        config = self.environment.config
        team = self.teams[0]
        plan = team.private_plan
        validate_private_plan(plan,team.car_id,plan['tire_sequence'][0],config)
        plan['contingencies']['sc'] = 'MUTATED'
        self.assertNotEqual(team.private_plan['contingencies']['sc'],'MUTATED')
        self.assertIsNot(self.teams[0]._private_plan,self.teams[1]._private_plan)

    def test_invalid_plans_rejected(self):
        team = self.teams[0]
        good = team.private_plan
        mutations = [lambda p:p.update(team_id='OTHER'),lambda p:p['tire_sequence'].__setitem__(0,'UNKNOWN'),
                     lambda p:p['tire_sequence'].__setitem__(1,p['tire_sequence'][0]),
                     lambda p:p['pit_windows'][0].update(earliest_lap=True),
                     lambda p:p['pit_windows'][0].update(latest_lap=6),
                     lambda p:p.update(extra='forbidden'),lambda p:p.update(pace_approach='Attack'),
                     lambda p:p['contingencies'].update(sc='x'*161)]
        for mutate in mutations:
            plan = deepcopy(good); mutate(plan)
            with self.assertRaises(ValueError):
                validate_private_plan(plan,team.car_id,good['tire_sequence'][0],self.environment.config)
        with self.assertRaises(ValueError):
            validate_private_plan(good,team.car_id,good['tire_sequence'][0],
                                  replace(self.environment.config,rules=replace(self.environment.config.rules,maximum_stops=0)))

    def test_invalid_start_plan_falls_back_atomically(self):
        environment,teams = run_planning_smoke(True,sdk=False)
        row = teams[0].records[0]
        self.assertTrue(row['used_fallback'])
        self.assertEqual(row['action']['set_id'],teams[0].plan.starting_tire_set_id)
        self.assertEqual(row['action']['private_plan'],fallback_private_plan('1',teams[0].plan,environment.config))
        self.assertNotIn('UNKNOWN',encode(row['action']))

    def test_plan_is_advisory_and_private(self):
        for team in self.teams:
            intended = [window['earliest_lap'] for window in team.private_plan['pit_windows']]
            actual = [lap.completed_lap for lap in self.environment.history if isinstance(lap.for_car(team.car_id).record.action,Pit)]
            self.assertNotEqual(intended,actual)  # Fake model is allowed to revise the advisory plan.
            self.assertIsNone(team.records[0]['request']['context']['private_plan'])
            for row in team.records[1:]:
                request = row['request']; validate_request(request)
                self.assertEqual(request['context']['private_plan']['team_id'],team.car_id)
                self.assertEqual(request['context']['private_plan'],team.private_plan)
                self.assertIsNone(request['context']['memory_summary'])
                self.assertIsNone(request['context']['payoff_forecasts'])

    def test_v2_context_owner_schema_and_neutral_control(self):
        self.assertEqual(request_schema(True)['properties']['version']['const'],'pi-agent-v2')
        request = deepcopy(self.teams[0].records[1]['request'])
        request['context']['private_plan']['team_id'] = 'OTHER'
        with self.assertRaises(ValueError): validate_request(request)
        request = deepcopy(self.teams[0].records[1]['request'])
        request['context']['personality'] = profile_context('neutral')
        validate_request(request)
        self.assertEqual(AgentConfig(pre_race_planning=True).profile,'neutral')

    @unittest.skipUnless(SDK_AVAILABLE,'installed Pi SDK required')
    def test_real_sdk_profiled_race_is_free(self):
        teams = ()
        try:
            with patch('socket.socket.connect',side_effect=AssertionError('network forbidden')) as network:
                _,teams = run_planning_smoke()
                self.assertEqual(network.call_count,0)
            self.assertTrue(all(not row['used_fallback'] for team in teams for row in team.records))
            self.assertEqual(sum(len(team.transport.records) for team in teams),39)
        finally:
            for team in teams: team.transport.close()


if __name__ == '__main__': unittest.main()
