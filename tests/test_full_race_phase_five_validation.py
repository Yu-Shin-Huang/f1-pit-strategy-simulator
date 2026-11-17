"""Completion-gate evidence and deliberate-corruption detection."""

import contextlib
import io
import unittest
from dataclasses import replace

from full_race.__main__ import build_parser
from full_race.game_team_examples import run_game_teams
from full_race.phase_five_validation import (
    PhaseFiveValidationError, audit_team_race, format_phase_five_completion, validate_phase_five_completion,
)


class PhaseFiveGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = validate_phase_five_completion()

    def test_complete_gate_covers_full_races_replay_physics_and_pace_tradeoffs(self):
        cases = {case.name: case for case in self.report.scenarios}
        self.assertEqual(len(cases), 7)
        self.assertEqual(sum(case.laps for case in cases.values()), 97)
        self.assertEqual(sum(case.team_decisions for case in cases.values()), 582)
        self.assertTrue(all(case.legal_finishes and case.exact_replay and case.fresh_team_replay for case in cases.values()))
        self.assertEqual(cases['61-lap-default-regression'].laps, 61)
        self.assertEqual(cases['balanced-sc-visible-commitments'].hidden_prior_assumptions, 0)
        self.assertGreater(cases['balanced-vsc-hidden-commitments'].hidden_prior_assumptions, 0)
        self.assertIn('Conserve', cases['conserve-tradeoff'].selected_paces)
        self.assertEqual(cases['push-tradeoff'].selected_paces, ('Push',))
        self.assertEqual(len(self.report.physics_checks), 5)
        self.assertEqual(self.report.objective, '(expected finishing position, expected total race time)')
        text = format_phase_five_completion(self.report)
        self.assertIn('PHASE 5.12 COMPLETION GATE: PASS', text)
        self.assertIn('does not claim a Nash equilibrium', text)

    def test_cli_exposes_gate_as_a_mutually_exclusive_operation(self):
        self.assertTrue(build_parser().parse_args(['--validate-phase-5']).validate_phase_5)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            build_parser().parse_args(['--validate-phase-5', '--three-car-game'])

    def test_gate_rejects_a_nonminimum_team_choice(self):
        config, env, teams, result = run_game_teams(laps=3)
        analysis = teams[0]._payoff_history[0]
        other = next(item.action for item in analysis.evaluations if item.action != analysis.selected_action)
        teams[0]._payoff_history[0] = replace(analysis, selected_action=other)
        with self.assertRaisesRegex(PhaseFiveValidationError, 'minimum expected cost'):
            audit_team_race(config, env, teams, result)

    def test_gate_rejects_an_incorrect_weighted_rival_time(self):
        config, env, teams, result = run_game_teams(laps=3)
        analysis = teams[0]._payoff_history[0]
        candidate = analysis.evaluations[0]
        rival = teams[1].car_id
        times = tuple((car, time + 1 if car == rival else time) for car, time in candidate.outcome.predicted_times)
        bad = replace(candidate, outcome=replace(candidate.outcome, predicted_times=times))
        teams[0]._payoff_history[0] = replace(analysis, evaluations=(bad,) + analysis.evaluations[1:])
        with self.assertRaisesRegex(PhaseFiveValidationError, 'weighted time mismatch'):
            audit_team_race(config, env, teams, result)

    def test_gate_rejects_missing_hidden_commitment_assumptions(self):
        config, env, teams, result = run_game_teams(laps=3)
        analysis = teams[1]._payoff_history[1]
        self.assertTrue(analysis.assumed_prior_actions)
        teams[1]._payoff_history[1] = replace(analysis, assumed_prior_actions=())
        with self.assertRaisesRegex(PhaseFiveValidationError, 'hidden commitment assumptions'):
            audit_team_race(config, env, teams, result)

    def test_gate_rejects_inconsistent_executed_timing(self):
        config, env, teams, result = run_game_teams(laps=3)
        lap = env._history[0]
        car = lap.car_results[0]
        bad = replace(car, record=replace(car.record, total_time=car.record.total_time + 1))
        env._history[0] = replace(lap, car_results=(bad,) + lap.car_results[1:])
        with self.assertRaisesRegex(PhaseFiveValidationError, 'timing breakdown'):
            audit_team_race(config, env, teams, result)
