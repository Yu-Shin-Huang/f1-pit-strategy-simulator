from dataclasses import replace
import unittest
from full_race.retirement import RetirementRisk, RetirementDirector, TEAM_RETIREMENT_RISKS
from full_race.multi_car_environment import CarEntry
from full_race.game_team_examples import run_game_teams
from full_race.seed_examples import seeded_example_config
from full_race.passing_report import verify_passing_replay
from full_race.models import SelectStartingTire


class RetirementTests(unittest.TestCase):
    def test_hazard_conversion(self):
        for risk in TEAM_RETIREMENT_RISKS.values():
            self.assertAlmostEqual(1-(1-risk.per_lap(61))**61, risk.race_probability)
        for probability in (-1, 2, float('nan')):
            with self.assertRaises(ValueError):
                RetirementRisk(probability)

    def test_identity_streams(self):
        first, other = RetirementDirector(42), RetirementDirector(42)
        first.sample('a', 1, .1)
        self.assertEqual(first.sample('b', 1, .1), other.sample('b', 1, .1))
        first.reset()
        self.assertEqual(first.sample('b', 1, .1), RetirementDirector(42).sample('b', 1, .1))

    def run_case(self, probabilities):
        entries = tuple(CarEntry(str(index), str(index), retirement_risk=RetirementRisk(probability))
                        for index, probability in enumerate(probabilities, 1))
        config, environment, teams, result = run_game_teams(config=seeded_example_config(42), entries=entries)
        for team, probability in zip(teams, probabilities):
            car = result.environment_result.for_car(team.car_id)
            self.assertEqual(car.retired, probability == 1)
            self.assertEqual(len(team.payoff_history), 2 if probability else 16)
            self.assertEqual(len(car.lap_history), 1 if probability else 8)
            if probability:
                self.assertFalse(car.legal_finish)
                self.assertEqual(environment.legal_actions(team.car_id), ())
                self.assertTrue(environment.observe().for_car(team.car_id).own.public.finished)
        starts = {team.car_id: SelectStartingTire(team.plan.starting_tire_set_id) for team in teams}
        self.assertTrue(verify_passing_replay(config, entries, starts, environment.history).complete_race)
        return result

    def test_two_survivors(self):
        result = self.run_case((1, 0, 0))
        self.assertEqual(result.environment_result.final_classification.ordered_cars[-1].car_id, '1')

    def test_one_survivor(self):
        self.run_case((1, 1, 0))

    def test_no_survivors(self):
        result = self.run_case((1, 1, 1))
        self.assertEqual(len(result.environment_result.shared_lap_history), 1)

    def test_no_retirements(self):
        self.run_case((0, 0, 0))

    def test_seeded_late_retirement_stops_decisions_and_replays(self):
        from full_race.retirement_examples import run
        config, environment, teams, result = run(2)
        self.assertEqual(result.environment_result.for_car('3').retirement_lap, 6)
        self.assertEqual([entry.lap for entry in teams[2].payoff_history],
                         [lap for lap in range(1, 7) for _ in range(2)])
        self.assertTrue(all(draw.lap <= 6 for draw in environment.retirement_draws if draw.car_id == '3'))
        self.assertTrue(all(car.car_id != '3' for lap in environment.history[6:] for car in lap.car_results))
        starts = {team.car_id: SelectStartingTire(team.plan.starting_tire_set_id) for team in teams}
        self.assertTrue(verify_passing_replay(config, environment.entries, starts, environment.history).complete_race)
        _, _, other_teams, other_result = run(2)
        self.assertEqual(result, other_result)
        self.assertEqual(tuple(team.payoff_history for team in teams),
                         tuple(team.payoff_history for team in other_teams))

    def test_safety_car_does_not_advance_retired_car(self):
        from full_race.models import RaceControlEvent, RaceControlState
        entries = tuple(CarEntry(str(index), str(index), retirement_risk=RetirementRisk(1 if index < 3 else 0))
                        for index in range(1, 4))
        config = replace(seeded_example_config(42), race_control_events=(RaceControlEvent(2, RaceControlState.SAFETY_CAR, 2),))
        _, environment, teams, result = run_game_teams(config=config, entries=entries)
        self.assertEqual(len(result.environment_result.for_car('1').lap_history), 1)
        self.assertEqual(len(teams[2].payoff_history), 16)
