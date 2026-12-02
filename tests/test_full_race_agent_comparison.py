from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from full_race.agent_comparison import (LINEUPS,schedule,design_counts,rotations,replay_responses,
                                      audit_agents,grid_statistics,cost_proposal,RecordedResponseTransport,run_evaluation)
from full_race.monte_carlo import run_batch
from full_race.evaluation_report import save_batch_evidence,load_batch_evidence,audit_race


class AgentComparisonTests(unittest.TestCase):
    def small(self,faults=()):
        experiment=schedule('mock')[0][1]
        return replace(experiment,seeds=(0,),assignments=(experiment.assignments[0],),pi_faults=faults)

    def test_matrix_counts_rotations_and_personality_pairing(self):
        jobs=schedule('mock'); counts=design_counts(jobs)
        self.assertEqual((counts['races'],counts['shared_race_laps'],counts['maximum_fake_decision_calls']),
                         (114,1069,2779))
        for name,experiment in jobs:
            if name.startswith('integration/pi_'): self.assertEqual(len(experiment.assignments),6)
            if name.startswith('integration/all_'): self.assertEqual(len(experiment.assignments),1)
        named=[(name,experiment) for name,experiment in jobs if name.startswith('personalities/')]
        self.assertEqual(len(named),12)
        self.assertEqual(len({experiment.pi_profiles for _,experiment in named}),6)
        self.assertEqual(len(LINEUPS),7)

    def test_saved_schemas_stay_json_lists_and_response_replay(self):
        experiment=self.small(); batch=run_batch(experiment)
        self.assertFalse(batch.failures)
        with tempfile.TemporaryDirectory(dir='.') as directory:
            save_batch_evidence(batch,Path(directory))
            saved=load_batch_evidence(Path(directory)/'races.json.gz')
            race=saved.races[0]
            self.assertTrue(audit_race(race)); audit_agents(race)
            rows=dict(race.agent_histories)['1']
            self.assertIsInstance(rows[0]['request']['response_schema']['required'],list)
            self.assertIsInstance(rows[0]['request']['response_schema']['properties']['private_plan']['properties']['pace_approach']['enum'],list)
            self.assertTrue(replay_responses(experiment,race))

    def test_fault_fallbacks_and_response_replay_without_model(self):
        experiment=self.small(((2,'malformed'),(3,'illegal'),(4,'timeout')))
        race=run_batch(experiment).races[0]
        self.assertIsNone(race.error)
        rows=dict(race.agent_histories)['1']
        self.assertEqual(sum(row['used_fallback'] for row in rows),3)
        self.assertTrue(replay_responses(experiment,race))
        transport=RecordedResponseTransport(rows)
        with self.assertRaises(AssertionError): transport.complete('{}')

    def test_controller_failure_is_retained_not_a_race_result(self):
        with patch('full_race.controllers.FixedPlanRaceController.choose_pace',side_effect=RuntimeError('injected failure')):
            batch=run_batch(self.small())
        self.assertEqual(len(batch.failures),1)
        self.assertIn('injected failure',batch.failures[0].error)
        self.assertTrue(all(item.starts==0 for item in batch.summarize()))
        import json
        with tempfile.TemporaryDirectory(dir='.') as directory:
            with patch('full_race.agent_comparison.schedule',return_value=[('injected',self.small())]), \
                 patch('full_race.controllers.FixedPlanRaceController.choose_pace',side_effect=RuntimeError('injected failure')):
                with self.assertRaises(ValueError): run_evaluation(directory,'mock')
            gate=json.loads((Path(directory)/'gate.json').read_text())
            self.assertEqual(gate['status'],'INCOMPLETE')
            self.assertEqual(len(gate['failures']),1)

    def test_grid_and_seed_group_accounting(self):
        rows=[]
        for seed,positions in ((0,(1,3)),(1,(2,2))):
            rows.extend(dict(group='same matchup',controller='pi_fake',grid=1,seed=seed,position=p,win=p==1)
                        for p in positions)
        row=grid_statistics(rows)[0]
        self.assertEqual(row['n'],4); self.assertEqual(row['seed_groups'],2)
        self.assertEqual(row['mean_position'],2); self.assertEqual(row['win_rate'],.25)
        self.assertEqual(len(rotations(('fixed',)*3)),1)

    def test_cost_proposal_has_no_execution_and_correct_calls(self):
        with tempfile.TemporaryDirectory(dir='.') as directory:
            proposal=cost_proposal(Path(directory),[5000,14000])
        self.assertEqual((proposal['races'],proposal['laps_per_race'],proposal['maximum_api_calls']),(12,61,1476))
        self.assertFalse(proposal['live_dispatch_enabled'])
        self.assertTrue(proposal['approval_required'])
        self.assertLess(proposal['maximum_token_cost_at_snapshot_rates_usd'],2)
        with self.assertRaises(ValueError): replace(self.small(),pi_backend='live')


if __name__=='__main__': unittest.main()
