"""Unsolved team-scoped joint-action forecasts; never choose a response path."""
from itertools import product
import math
import re

from full_race.controllers import SequentialGameTheoryController
from full_race.game_evaluation import JointActionEvaluator
from full_race.models import CarPerformanceParameters, DriverPaceMode, Pit, legal_race_actions
from full_race.transitions import transition


def action_label(config, state, action):
    compound = next(tire.compound.value for tire in state.remaining_tires.sets if isinstance(action,Pit) and tire.set_id == action.set_id) if isinstance(action,Pit) else None
    return f'Pit:{compound}/{action.mode.value}' if compound else f'Stay/{action.mode.value}'


def table_schema():
    return dict(type='object',additionalProperties=False,
        required=['stage','lap','team_id','cars','own_pace','conditioned_on','columns','assumptions','action_options','row_count','rows'],
        properties={key:{} for key in ('stage','lap','team_id','cars','own_pace','conditioned_on','columns','assumptions','action_options','row_count','rows')})


def validate_table(table, request):
    if not isinstance(table,dict) or set(table) != set(table_schema()['required']):
        raise ValueError('invalid payoff table fields')
    if (table['stage'] != request['stage'] or table['lap'] != request['lap'] or
            table['team_id'] != request['team_id'] or table['row_count'] != len(table['rows'])):
        raise ValueError('payoff table identity/coverage mismatch')
    observation = request['observation']
    expected_cars = [car['car_id'] for car in observation['classification']['ordered_cars'] if not car['retired']]
    if table['cars'] != expected_cars:
        raise ValueError('payoff participants differ from public active field')
    if table['conditioned_on'] != observation.get('visible_commitments',[]):
        raise ValueError('table contains unpermitted commitments')
    if table['own_pace'] != observation.get('committed_own_pace'):
        raise ValueError('table pace differs from committed pace')
    if len(set(table['cars'])) != len(table['cars']) or request['team_id'] not in table['cars']:
        raise ValueError('invalid payoff participants')
    width = len(table['cars'])
    options = table['action_options']
    if not isinstance(options,list) or len(options) != width or any(not isinstance(menu,list) or not menu or menu != sorted(set(menu)) for menu in options):
        raise ValueError('invalid action menus')
    actions = []
    for row in table['rows']:
        if (not isinstance(row,list) or len(row) != 4 or type(row[3]) is not bool or
                any(not isinstance(part,list) or len(part) != width for part in row[:3])):
            raise ValueError('invalid payoff row shape')
        if any(not isinstance(action,str) or not re.fullmatch(r'(Stay|Pit:(Soft|Medium|Hard))/(Conserve|Normal|Push)',action) for action in row[0]):
            raise ValueError('invalid payoff action labels')
        for car,action in zip(table['cars'],row[0]):
            mode = action.split('/')[-1]
            if car != request['team_id'] and mode != 'Normal' or table['stage']=='PIT' and car == request['team_id'] and mode != table['own_pace']:
                raise ValueError('payoff pace assumption mismatch')
        if row[3]:
            if any(type(value) not in (float,int) or not math.isfinite(value) for part in row[1:3] for value in part):
                raise ValueError('invalid numerical payoff')
            if any(not 1 <= value <= width for value in row[1]) or any(value < 0 for value in row[2]):
                raise ValueError('payoff outside valid range')
            if not math.isclose(sum(row[1]),width*(width+1)/2,abs_tol=1e-5):
                raise ValueError('expected positions do not form a valid field')
        elif any(value is not None for part in row[1:3] for value in part):
            raise ValueError('infeasible payoff must be explicit null')
        actions.append(tuple(row[0]))
    if actions != sorted(set(actions)):
        raise ValueError('payoff rows must have unique action-based order')
    if actions != list(product(*options)):
        raise ValueError('payoff table is missing joint combinations')
    for commitment in table['conditioned_on']:
        label = f"Pit:{commitment['destination_compound']}/Normal" if commitment['pits'] else 'Stay/Normal'
        if options[table['cars'].index(commitment['car_id'])] != [label]:
            raise ValueError('payoff menus ignore a visible commitment')
    return table


class TeamPayoffBuilder:
    def __init__(self, car_id, config, plan):
        self.car_id,self.config,self.plan = car_id,config,plan
        # Reuse only public state-estimation helpers; no decision/tree method.
        self.estimator = SequentialGameTheoryController(car_id,config,plan)
        self.evaluator = None

    def reset(self):
        self.estimator._seen_compounds.clear()
        self.evaluator = None

    def observe(self, observation):
        if observation.car_id != self.car_id:
            raise ValueError('wrong team payoff observation')
        self.estimator._remember_public_compounds(observation)

    def build(self, observation, stage, own_mode=None, commitments=()):
        self.observe(observation)
        active = tuple(car for car in observation.shared.classification.ordered_cars if not car.retired)
        order = tuple(car.car_id for car in active)
        states = {car:state for car,state in self.estimator._estimated_states(observation).items() if car in order}
        if self.evaluator is None:
            self.evaluator = JointActionEvaluator(self.config,{car:self.plan.car_performance if car == self.car_id else CarPerformanceParameters() for car in order})
        visible = {item.car_id:item for item in commitments}
        choices = []
        for car in order:
            candidates = []
            for action in legal_race_actions(self.config,states[car]):
                if car != self.car_id and action.mode is not DriverPaceMode.NORMAL:
                    continue
                if car == self.car_id and stage == 'PIT' and action.mode is not own_mode:
                    continue
                if car in visible:
                    item = visible[car]
                    if item.pits != isinstance(action,Pit): continue
                    if isinstance(action,Pit):
                        tire = next(tire for tire in states[car].remaining_tires.sets if tire.set_id == action.set_id)
                        if tire.compound != item.destination_compound: continue
                candidates.append(action)
            if not candidates: raise ValueError('no action consistent with public commitments')
            choices.append(sorted(candidates,key=lambda action:action_label(self.config,states[car],action)))
        elapsed = {car.car_id:car.cumulative_elapsed_time for car in active}
        pending = {self.car_id:observation.own.pending_traffic_forecast,
                   **{rival.car_id:rival.pending_traffic_forecast for rival in observation.competitors if rival.car_id in order}}
        rows = []
        for joint in product(*choices):
            labels = [action_label(self.config,states[car],action) for car,action in zip(order,joint)]
            finishable = all(math.isfinite(self.evaluator.solvers[car].green_solver.solve_state(
                transition(self.config,states[car],action,self.evaluator.performances[car]).next_state).remaining_time)
                for car,action in zip(order,joint))
            if finishable:
                payoff = self.evaluator.evaluate(order,states,elapsed,dict(zip(order,joint)),observation.shared.race_control,pending)
                positions,times = dict(payoff.expected_positions),dict(payoff.expected_times)
                rows.append([labels,[round(positions[car],6) for car in order],
                             [round(times[car],3) for car in order],True])
            else:
                rows.append([labels,[None]*len(order),[None]*len(order),False])
        from full_race.agent_contract import primitive
        return dict(stage=stage,lap=observation.shared.lap,team_id=self.car_id,cars=list(order),
            own_pace=own_mode.value if own_mode is not None else None,conditioned_on=primitive(commitments),
            columns=['joint_actions','expected_position','expected_total_race_seconds','legal_finish_possible'],
            assumptions=['Approximate forecasts, not guaranteed outcomes or recommendations.',
                'Own wear exact; rival wear estimated as 100 units per public stint lap; rivals assumed Normal now.',
                'One physical set per compound; rival inventory estimated from observed compounds.',
                'Current interactions plus limited next-lap correction and individual optimized continuations; not a full future battle rollout.',
                'Future DNF and hidden sampled performance are not forecast.',
                'All current legal combinations shown; infeasible terminal continuations have null forecasts.',
                'Rows ordered by actions only; PIT conditions only on visible commitments.'],
            action_options=[[action_label(self.config,states[car],action) for action in candidates]
                            for car,candidates in zip(order,choices)],row_count=len(rows),rows=rows)
