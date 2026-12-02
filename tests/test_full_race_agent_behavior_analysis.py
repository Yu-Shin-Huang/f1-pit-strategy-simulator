from types import SimpleNamespace
from pathlib import Path
import unittest
from full_race.agent_behavior_analysis import (performance_by_grid,time_components,stints,
    expected_visible,forecast_dominance,forecast_claim_conflict,analyze)
from full_race.physics import LapTimeBreakdown
from full_race.models import TireCompound


class AgentBehaviorAnalysisTests(unittest.TestCase):
    def row(self,condition,grid,position,matchup='Pi/game/fixed'):
        return dict(condition=condition,matchup=matchup,controller='pi',grid=grid,
                    position=position,win=position==1,retired=False,gap_seconds=10.,elapsed_seconds=100.)

    def test_equal_grid_weighting_does_not_silently_pool_unbalanced_starts(self):
        rows=[self.row('off',1,1),self.row('off',1,1),self.row('off',2,2),self.row('off',3,3)]
        result=performance_by_grid(rows)[0]
        self.assertEqual(result['overall_grid_balanced_mean'],2)
        self.assertEqual(result['pooled_mean_finish'],1.75)
        self.assertEqual((result['p1_n'],result['p2_n'],result['p3_n']),(2,1,1))

    def test_conditions_and_opponent_combinations_stay_separate(self):
        rows=[self.row(condition,grid,position,matchup) for condition,position in [('off',3),('on',2)]
              for matchup in ('Pi/game/fixed','Pi/fixed/reactive') for grid in (1,2,3)]
        result=performance_by_grid(rows)
        self.assertEqual(len(result),4)
        self.assertTrue(all(row['overall_grid_balanced_mean']==(2 if row['condition']=='on' else 3) for row in result))

    def test_missing_grid_cannot_produce_overall_grid_mean(self):
        with self.assertRaises(ValueError): performance_by_grid([self.row('off',1,1)])

    def test_time_component_signs_and_grid_offset_reconcile(self):
        breakdown=LapTimeBreakdown(100.,1.,.3,0.,-.2,2.,1.,dirty_air_loss=.2,
            close_range_time_gain=.4,background_traffic_loss=.5,passing_timing_adjustment=-.1)
        lap=SimpleNamespace(time_breakdown=breakdown,pit_loss=22.,gap_compression_gain=3.)
        car=SimpleNamespace(lap_history=[lap],total_time=breakdown.total_time+22-3+.4)
        result=time_components(car,.4)
        self.assertEqual(result['close_range_time_gain'],-.4)
        self.assertEqual(result['gap_compression_gain'],-3)
        self.assertAlmostEqual(sum(result.values()),car.total_time)
        car.total_time+=1
        with self.assertRaises(ValueError): time_components(car,.4)

    def test_new_stint_starts_after_pit_lap(self):
        def lap(n,tire,compound):
            return SimpleNamespace(lap=n,tire_set_id=tire,compound=compound,
                time_breakdown=SimpleNamespace(degradation_loss=1.))
        result=stints([lap(10,'H1',TireCompound.HARD),lap(11,'S1',TireCompound.SOFT),lap(12,'S1',TireCompound.SOFT)])
        self.assertEqual([(x['first_lap'],x['last_lap'],x['laps']) for x in result],[(10,10,1),(11,12,2)])

    def test_pairwise_visibility_boundary_and_retirement(self):
        obs=dict(pit_reaction_time_seconds=2.,classification=dict(ordered_cars=[
            dict(car_id='1',position=1,gap_to_leader=0.,retired=False),
            dict(car_id='2',position=2,gap_to_leader=.001,retired=False),
            dict(car_id='3',position=3,gap_to_leader=2.,retired=False)]))
        self.assertEqual(expected_visible(obs,'3'),['1'])
        obs['classification']['ordered_cars'][0]['retired']=True
        self.assertEqual(expected_visible(obs,'3'),[])

    def table(self,rows): return dict(cars=['own','rival'],rows=rows)
    def test_dominance_requires_all_rival_contexts_without_probabilities(self):
        rows=[(['Stay/Normal',rival],[2.,1.],[100.,90.],True) for rival in ('Stay/Normal','Pit:Hard/Normal')]
        rows += [(['Pit:Hard/Normal','Stay/Normal'],[1.,2.],[120.,90.],True),
                 (['Pit:Hard/Normal','Pit:Hard/Normal'],[3.,1.],[80.,90.],True)]
        self.assertFalse(forecast_dominance(self.table(rows),'own','PIT','Stay/Normal')['flagged'])
        rows[-1][1][0]=1
        self.assertEqual(forecast_dominance(self.table(rows),'own','PIT','Stay/Normal')['forecast_dominators'],['Pit:Hard/Normal'])

    def test_null_forecast_is_not_zero_cost_or_proof_of_dominance(self):
        table=self.table([(['Stay/Normal','Stay/Normal'],[2.,1.],[100.,90.],True),
                          (['Pit:Hard/Normal','Stay/Normal'],[None,None],[None,None],False)])
        result=forecast_dominance(table,'own','PIT','Stay/Normal')
        self.assertFalse(result['flagged']); self.assertEqual(result['unsupported_alternatives'],1)

    def test_pace_dominance_conditions_on_own_uncommitted_pit_choice(self):
        rows=[(['Stay/Normal','Stay/Normal'],[2.,1.],[100.,90.],True),
              (['Stay/Push','Stay/Normal'],[1.,2.],[100.,90.],True),
              (['Pit:Hard/Normal','Stay/Normal'],[1.,2.],[100.,90.],True),
              (['Pit:Hard/Push','Stay/Normal'],[2.,1.],[100.,90.],True)]
        self.assertFalse(forecast_dominance(self.table(rows),'own','PACE','Normal')['flagged'])
        self.assertEqual(forecast_dominance(self.table(rows[:-1]),'own','PACE','Normal')['unsupported_alternatives'],1)

    def test_analysis_cannot_overwrite_its_source_directory(self):
        with self.assertRaises(ValueError): analyze(Path('reports/phase7_6_live'),Path('reports/phase7_6_live'))

    def test_explanation_flag_requires_explicit_claim_not_just_forecast_mention(self):
        row=dict(stage='PIT',used_fallback=False,reason='Forecast favors this over staying.')
        diagnostic=dict(selected='Pit:Hard/Normal',forecast_dominators=['Stay/Normal'])
        self.assertTrue(forecast_claim_conflict(row,diagnostic))
        row['reason']='Forecast favors staying, but I pit for a separate reason.'
        self.assertFalse(forecast_claim_conflict(row,diagnostic))
        row.update(reason='Forecast favors stopping now over staying.',used_fallback=True)
        self.assertFalse(forecast_claim_conflict(row,diagnostic))
