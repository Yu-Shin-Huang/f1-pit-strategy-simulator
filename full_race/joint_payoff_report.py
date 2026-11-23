"""Opt-in joint-action and response-tree reporting using the actual team evaluator."""
from itertools import product
from pathlib import Path

from full_race.game_team import GameTheoryTeamController
from full_race.models import Pit


def action_text(action):
    return (f'Pit {action.set_id}' if isinstance(action, Pit) else 'Stay') + f' / {action.mode.value}'


class ReportingGameTheoryTeam(GameTheoryTeamController):
    """Capture diagnostics without changing the base controller's selected actions."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.reports = []
        self._response_rows = {}

    def choose_starting_tire(self, observation):
        self.reports.clear()
        return super().choose_starting_tire(observation)

    def _prepare(self, observation):
        super()._prepare(observation)
        self._response_rows = {}

    def _tree(self, index, actions, public_world=False):
        result = super()._tree(index, actions, public_world)
        if index < len(self._order):
            key = (index, public_world, tuple(actions.items()), self._own_mode)
            self._response_rows[key] = (self._order[index], public_world,
                                        tuple(actions.items()), result)
        return result

    def _capture(self):
        analysis = self.payoff_history[-1]
        selected_mode = self._own_mode
        # Save the decision traversal before exhaustive diagnostic enumeration.
        responses = tuple(self._response_rows.values())
        rows = []
        modes = ([model.mode for model in self.config.pace_mode_models]
                 if analysis.stage == 'PACE' else [selected_mode])
        for mode in modes:
            self._own_mode = mode
            for joint in product(*(self._actions(car) for car in self._order)):
                actions = dict(zip(self._order, joint))
                outcome = self._joint_leaf(actions, False)
                rows.append((tuple(actions.items()), outcome))
        self._own_mode = selected_mode
        self.reports.append((analysis, self._order, tuple(rows), responses))

    def choose_pace(self, observation):
        decision = super().choose_pace(observation)
        self._capture()
        return decision

    def choose_pit(self, observation):
        decision = super().choose_pit(observation)
        self._capture()
        return decision


def render_report(team, lap):
    lines = [f'# Joint payoff report: car {team.car_id}, lap {lap}', '',
             'Costs are (expected finishing position, expected total race seconds), '
             'minimized lexicographically. Rivals’ current private pace is assumed Normal. '
             'Rows are counterfactual combinations, not choices we control for rivals. '
             'Public-belief response nodes can have different costs from own-information rows.', '']
    for analysis, order, rows, responses in team.reports:
        if analysis.lap != lap:
            continue
        lines += [f'## {analysis.stage}', '',
                  (f'Selected pace: **{analysis.selected_action.mode.value}**. '
                   f'Provisional pit response: **{action_text(analysis.selected_action)}**; '
                   'only pace is committed at this stage.' if analysis.stage == 'PACE' else
                   f'Selected pit commitment: **{action_text(analysis.selected_action)}**.'), '',
                  f'Visible earlier commitments: `{analysis.visible_commitments}`.', '',
                  f'Assumed hidden earlier actions: `{analysis.assumed_prior_actions}`.', '',
                  '### Complete joint-action table (own information)', '',
                  '| ' + ' | '.join(f'Car {car} action' for car in order) + ' | '
                  + ' | '.join(f'Car {car} cost' for car in order) + ' |',
                  '|' + '---|'*(2*len(order))]
        for actions, outcome in rows:
            lines.append('| ' + ' | '.join(action_text(dict(actions)[car]) for car in order)
                         + ' | ' + ' | '.join(f'({outcome.position_for(car):.6f}, {outcome.time_for(car):.6f})'
                                              for car in order) + ' |')
        lines += ['', '### Predicted response paths for own alternatives', '',
                  '| Own candidate | Predicted joint path | Own cost | Selected |', '|---|---|---|---|']
        for evaluation in analysis.evaluations:
            outcome = evaluation.outcome
            path = '; '.join(f'{car}: {action_text(action)}' for car, action in outcome.chosen_actions)
            lines.append(f'| {action_text(evaluation.action)} | {path} | '
                         f'({outcome.position_for(team.car_id):.6f}, {outcome.time_for(team.car_id):.6f}) | '
                         f'{evaluation.action == analysis.selected_action} |')
        lines += ['', '### Visited response nodes', '',
                  'Each node records the prefix evaluated, decision maker and selected continuation. '
                  'Public belief conceals this team’s private wear and pace. Visibility can replace '
                  'an unseen prefix action with a belief; this is not a perfect-information equilibrium.', '',
                  '| Actor | Information world | Prefix | Selected continuation | Actor cost |',
                  '|---|---|---|---|---|']
        for actor, public, prefix, outcome in responses:
            before = '; '.join(f'{car}: {action_text(action)}' for car, action in prefix) or 'None'
            after = '; '.join(f'{car}: {action_text(action)}' for car, action in outcome.chosen_actions)
            lines.append(f'| {actor} | {"Public belief" if public else "Own information"} | {before} | {after} | '
                         f'({outcome.position_for(actor):.6f}, {outcome.time_for(actor):.6f}) |')
        lines.append('')
    return '\n'.join(lines).rstrip()


def main():
    from full_race.phase_six_evaluation import scenario_experiments
    from full_race.optimizer import FullRaceOptimizer
    from full_race.plan import recover_all_plans
    from full_race.controllers import FixedPlanRaceController, PlanAwareReactiveController, MultiCarRaceRunner
    from full_race.pit_windows import calculate_plan_pit_windows
    from full_race.multi_car_environment import MultiCarRaceEnvironment
    from dataclasses import replace

    experiment = dict(scenario_experiments())['multiple']
    config = replace(experiment.config, race_seed=42)
    plan = min(recover_all_plans(FullRaceOptimizer(config)).plans, key=lambda p: p.predicted_total_time)
    team = ReportingGameTheoryTeam('2', config, plan)
    environment = MultiCarRaceEnvironment(config, experiment.entries)
    runner = MultiCarRaceRunner(environment, (
        FixedPlanRaceController('1', plan, strict_wear=False), team,
        PlanAwareReactiveController('3', config, calculate_plan_pit_windows(config, plan))))
    runner.start()
    while not environment.finished:
        runner.step()
    directory = Path('reports/joint_payoff')
    directory.mkdir(parents=True, exist_ok=True)
    for lap in (1, 32, 35):
        (directory/f'lap_{lap:02d}.md').write_text(render_report(team, lap)+'\n')
    print('Saved complete joint tables and response paths for laps 1, 32 and 35.')


if __name__ == '__main__':
    main()
