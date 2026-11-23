"""Run three independently deciding teams: python -m full_race.game_team_examples"""

from full_race.controllers import MultiCarRaceRunner, format_controlled_race_result
from full_race.game_team import GameTheoryTeamController
from full_race.models import (
    BackgroundTrafficParameters, CompoundModel, FullRaceConfig, PassingMode, PassingParameters,
    RaceControlEvent, RaceControlState, RaceRules, TireSet, TrackInteractionParameters, standard_pace_mode_models,
)
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import recover_all_plans
from models import TireCompound


def game_team_config(laps=8, reaction_time=2.0):
    config = FullRaceConfig(
        race_name='Synthetic independent game-theory teams', race_laps=laps,
        track_base_time=100, pit_loss=2.0, lap_1_fuel_time_loss=2,
        compound_models=(
            CompoundModel(TireCompound.SOFT, -.6, .18, .025, (.2,)),
            CompoundModel(TireCompound.MEDIUM, -.2, .10, .012, (.4,)),
            CompoundModel(TireCompound.HARD, 0, .07, .006, (.6,)),
        ),
        tire_sets=(TireSet('S1', TireCompound.SOFT), TireSet('M1', TireCompound.MEDIUM), TireSet('H1', TireCompound.HARD)),
        rules=RaceRules(minimum_distinct_dry_compounds=2, maximum_stops=2),
        pace_mode_models=standard_pace_mode_models(), pit_reaction_time_seconds=reaction_time,
        track_interactions=TrackInteractionParameters.balanced(),
        passing=PassingParameters(PassingMode.STOCHASTIC, seed=4),
        background_traffic=BackgroundTrafficParameters(True, .3, .8, 17),
        race_control_events=(RaceControlEvent(4, RaceControlState.VSC, 1),) if laps >= 4 else (),
    )
    return config


def run_game_teams(laps=8, reaction_time=2.0, config=None, entries=None):
    config = config or game_team_config(laps, reaction_time)
    plans = {plan.starting_compound: plan for plan in recover_all_plans(FullRaceOptimizer(config)).plans}
    entries = entries or tuple(CarEntry(str(index), label, initial_time_offset=offset)
                    for index, label, offset in ((1, 'First Car', 0), (2, 'Second Car', .25), (3, 'Third Car', .4)))
    teams = tuple(GameTheoryTeamController(entry.car_id, config, plans[compound])
                  for entry, compound in zip(entries, (TireCompound.SOFT, TireCompound.MEDIUM, TireCompound.HARD)))
    environment = MultiCarRaceEnvironment(config, entries)
    result = MultiCarRaceRunner(environment, teams).run_to_finish()
    return config, environment, teams, result


def main():
    config, environment, teams, result = run_game_teams()
    print('THREE INDEPENDENT GAME-THEORY TEAMS (synthetic eight-lap race)')
    print('Each minimizes (expected finishing position, expected total race time). Rivals assumed Normal.')
    print('Private simultaneous pace, then sequential pit commitments. Not a Nash-equilibrium claim.')
    print('PACE rows include forecast pit responses; only pace is committed at that stage.')
    for lap in environment.history:
        choices = ', '.join(f'{car.car_id}: {car.record.action!r}' for car in lap.car_results)
        gaps = ', '.join(f'{car.display_name} P{car.position} +{car.gap_to_leader:.3f}s'
                         for car in lap.ending_classification.ordered_cars)
        print(f'Lap {lap.completed_lap}: {choices}\n  Environment: {gaps}')
    for team in teams:
        print(f'\nTEAM {team.car_id}: lap-one payoff alternatives (* selected)')
        for analysis in team.payoff_history[:2]:
            print(f' {analysis.stage}: {len(analysis.assumed_prior_actions)} hidden earlier actions estimated')
            for candidate in analysis.evaluations:
                marker = '*' if candidate.action == analysis.selected_action else ' '
                print(f'  {marker} {candidate.action!r}: E[position]={candidate.outcome.position_for(team.car_id):.4f}, '
                      f'E[time]={candidate.outcome.time_for(team.car_id):.3f}s, '
                      f'branches={len(candidate.outcome.joint_branches)}')
    print('\n' + format_controlled_race_result(result))
    print('All finishes legal:', all(car.legal_finish for _, car in result.environment_result.cars))


if __name__ == '__main__':
    main()
