import unittest
from itertools import product

from full_race.controllers import MultiCarRaceRunner
from full_race.game_team import GameTheoryTeamController
from full_race.game_team_examples import game_team_config
from full_race.joint_payoff_report import ReportingGameTheoryTeam, render_report
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import recover_all_plans
from full_race.models import legal_race_actions
from full_race.transitions import transition


class JointPayoffReportTests(unittest.TestCase):
    def test_reporting_preserves_actions_and_enumerates_full_table(self):
        config = game_team_config(4)
        plan = min(recover_all_plans(FullRaceOptimizer(config)).plans,
                   key=lambda p: p.predicted_total_time)
        entries = tuple(CarEntry(str(i), f'Car {i}', initial_time_offset=i*.25)
                        for i in range(1, 4))
        histories = []
        for controller in (GameTheoryTeamController, ReportingGameTheoryTeam):
            teams = tuple(controller(entry.car_id, config, plan) for entry in entries)
            environment = MultiCarRaceEnvironment(config, entries)
            MultiCarRaceRunner(environment, teams).run_to_finish()
            histories.append(environment.history)
        self.assertEqual(histories[0], histories[1])
        team = teams[1]
        self.assertEqual(len(team.reports), 8)
        for analysis, order, rows, responses in team.reports:
            states = dict(analysis.state_estimates)
            modes = ({model.mode for model in config.pace_mode_models}
                     if analysis.stage == 'PACE' else {analysis.selected_action.mode})
            choices = [tuple(a for a in legal_race_actions(config, states[car])
                             if a.mode in (modes if car == team.car_id else {team.opponent_pace_belief})
                             and team._evaluator.solvers[car].green_solver.solve_state(
                                 transition(config, states[car], a).next_state).remaining_time < float('inf'))
                       for car in order]
            expected = {tuple(zip(order, actions)) for actions in product(*choices)}
            self.assertEqual({actions for actions, _ in rows}, expected)
            if analysis.stage == 'PACE':
                self.assertTrue(responses)
            for evaluation in analysis.evaluations:
                path = dict(evaluation.outcome.chosen_actions)
                matching = [outcome for actions, outcome in rows if dict(actions) == path]
                self.assertEqual(len(matching), 1)
                self.assertEqual(matching[0], evaluation.outcome)
        text = render_report(team, 1)
        self.assertIn('Visible earlier commitments', text)
        self.assertIn('Predicted response paths', text)
        self.assertIn('Visited response nodes', text)


if __name__ == '__main__':
    unittest.main()
