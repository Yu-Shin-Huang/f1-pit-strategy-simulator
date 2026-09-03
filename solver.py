"""Dynamic compound-action payoff matrix and rolling-horizon solver."""

from dataclasses import dataclass

from models import (
    Action,
    CellOutcome,
    Decision,
    PayoffMatrix,
    RaceParameters,
    RaceState,
    STAY_OUT,
    TireCompound,
)
from physics import finish_payoff, lap_time, remaining_time


@dataclass(frozen=True)
class SimulationResult:
    trigger_lap: int
    b_compound: TireCompound
    a_stop_lap: int
    a_compound: TireCompound
    predicted_gap: float
    b_wins: bool


class StrategySolver:
    def __init__(self, parameters: RaceParameters) -> None:
        self.parameters = parameters
        self.actions = (STAY_OUT,) + tuple(
            Action(compound) for compound in parameters.available_pit_compounds
        )

    def _payoff(
        self,
        state: RaceState,
        pit_a: int,
        compound_a: TireCompound,
        pit_b: int,
        compound_b: TireCompound,
        **b_kwargs: float,
    ) -> float:
        time_a = remaining_time(
            state.tire_age_a, state.compound_a, state.laps_remaining,
            pit_a, compound_a, self.parameters,
        )
        time_b = remaining_time(
            state.tire_age_b, state.compound_b, state.laps_remaining,
            pit_b, compound_b, self.parameters, **b_kwargs,
        )
        return finish_payoff(state.gap, time_a, time_b)

    def _a_best_response(
        self,
        state: RaceState,
        pit_b: int,
        compound_b: TireCompound,
        earliest_a: int,
        **b_kwargs: float,
    ) -> CellOutcome:
        choices = []
        for pit_a in range(earliest_a, state.laps_remaining):
            for compound_a in self.parameters.available_pit_compounds:
                choices.append(CellOutcome(
                    self._payoff(
                        state, pit_a, compound_a, pit_b, compound_b, **b_kwargs
                    ),
                    pit_a, compound_a, pit_b, compound_b,
                ))
        return min(choices, key=lambda item: (
            item.payoff, item.a_stop_offset or 0,
            item.a_compound.value if item.a_compound else "",
        ))

    def undercut(self, state: RaceState, compound_b: TireCompound) -> CellOutcome:
        earliest_a = 0 if state.laps_remaining == 1 else 1
        return self._a_best_response(
            state, 0, compound_b, earliest_a,
            extra_pit_penalty=self.parameters.traffic_penalty,
        )

    def overcut(self, state: RaceState, compound_a: TireCompound) -> CellOutcome:
        choices = []
        earliest_b = 0 if state.laps_remaining == 1 else 1
        for pit_b in range(earliest_b, state.laps_remaining):
            for compound_b in self.parameters.available_pit_compounds:
                choices.append(CellOutcome(
                    self._payoff(
                        state, 0, compound_a, pit_b, compound_b,
                        clean_air_laps=pit_b,
                    ),
                    0, compound_a, pit_b, compound_b,
                ))
        return max(choices, key=lambda item: (
            item.payoff, -(item.b_stop_offset or 0),
            item.b_compound.value if item.b_compound else "",
        ))

    def future_game(self, state: RaceState) -> CellOutcome:
        earliest = 0 if state.laps_remaining == 1 else 1
        b_choices = []
        for pit_b in range(earliest, state.laps_remaining):
            for compound_b in self.parameters.available_pit_compounds:
                b_choices.append(self._a_best_response(
                    state, pit_b, compound_b, earliest_a=earliest
                ))
        return max(b_choices, key=lambda item: (
            item.payoff, -(item.b_stop_offset or 0)
        ))

    def build_matrix(self, state: RaceState) -> PayoffMatrix:
        cells = {}
        for action_a in self.actions:
            for action_b in self.actions:
                if action_a.is_pit and action_b.is_pit:
                    cells[(action_a, action_b)] = CellOutcome(
                        self._payoff(
                            state, 0, action_a.compound, 0, action_b.compound
                        ),
                        0, action_a.compound, 0, action_b.compound,
                    )
                elif action_a.is_pit:
                    cells[(action_a, action_b)] = self.overcut(
                        state, action_a.compound
                    )
                elif action_b.is_pit:
                    cells[(action_a, action_b)] = self.undercut(
                        state, action_b.compound
                    )
                else:
                    cells[(action_a, action_b)] = self.future_game(state)
        return PayoffMatrix(self.actions, self.actions, cells)

    @staticmethod
    def solve_matrix(matrix: PayoffMatrix) -> Decision:
        guaranteed = []
        for action_b in matrix.actions_b:
            action_a = min(matrix.actions_a, key=lambda candidate: (
                matrix.outcome(candidate, action_b).payoff, candidate.label
            ))
            guaranteed.append(Decision(
                action_b, action_a, matrix.outcome(action_a, action_b)
            ))
        return max(guaranteed, key=lambda item: (
            item.outcome.payoff, not item.b_action.is_pit
        ))

    @staticmethod
    def format_matrix(matrix: PayoffMatrix) -> str:
        width = 16
        rows = ["A \\ B".ljust(width) + "".join(
            action.label.rjust(width) for action in matrix.actions_b
        )]
        for action_a in matrix.actions_a:
            rows.append(action_a.label.ljust(width) + "".join(
                f"{matrix.outcome(action_a, action_b).payoff:+.3f} s".rjust(width)
                for action_b in matrix.actions_b
            ))
        return "\n".join(rows)

    def run(self, initial_state: RaceState, *, verbose: bool = True) -> SimulationResult:
        state = initial_state
        while True:
            matrix = self.build_matrix(state)
            decision = self.solve_matrix(matrix)
            if verbose:
                print(f"\nLap {state.current_lap} | {state.laps_remaining} laps remaining")
                print(
                    f"Gap: {state.gap:.3f} s | Tires A/B: "
                    f"{state.compound_a.value} {state.tire_age_a} / "
                    f"{state.compound_b.value} {state.tire_age_b}"
                )
                print(self.format_matrix(matrix))
                print(
                    f"Choice: B {decision.b_action.label}; A best response: "
                    f"{decision.a_response.label} ({decision.outcome.payoff:+.3f} s)"
                )

            if decision.b_action.is_pit or state.laps_remaining == 1:
                outcome = decision.outcome
                b_compound = decision.b_action.compound or outcome.b_compound
                a_compound = outcome.a_compound
                result = SimulationResult(
                    state.current_lap,
                    b_compound,
                    state.current_lap + (outcome.a_stop_offset or 0),
                    a_compound,
                    abs(outcome.payoff),
                    outcome.payoff > 0,
                )
                if verbose:
                    winner = "Car B" if result.b_wins else "Car A"
                    print("\n=== Final Strategy Summary ===")
                    print(
                        f"Car B: pit on lap {result.trigger_lap} for "
                        f"{result.b_compound.value}"
                    )
                    print(
                        f"Car A: pit on lap {result.a_stop_lap} for "
                        f"{result.a_compound.value}"
                    )
                    print(f"Predicted winner: {winner} by {result.predicted_gap:.3f} s")
                return result

            time_a = lap_time(
                state.tire_age_a, self.parameters, state.compound_a
            )
            time_b = lap_time(
                state.tire_age_b, self.parameters, state.compound_b
            )
            state = state.advance_one_lap(time_a, time_b)
