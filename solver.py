"""Backward-induction and rolling-horizon strategy solver."""

from dataclasses import dataclass

from models import Decision, PayoffMatrix, RaceParameters, RaceState
from physics import finish_payoff, lap_time, remaining_time


@dataclass(frozen=True)
class SimulationResult:
    trigger_lap: int
    a_counter_lap: int
    predicted_gap: float
    b_wins: bool


class StrategySolver:
    def __init__(self, parameters: RaceParameters) -> None:
        self.parameters = parameters

    def _payoff(self, state: RaceState, pit_a: int, pit_b: int, **b_kwargs: float) -> float:
        time_a = remaining_time(
            state.tire_age_a, state.laps_remaining, pit_a, self.parameters
        )
        time_b = remaining_time(
            state.tire_age_b,
            state.laps_remaining,
            pit_b,
            self.parameters,
            **b_kwargs,
        )
        return finish_payoff(state.gap, time_a, time_b)

    def _a_best_response(self, state: RaceState, pit_b: int, earliest_a: int) -> tuple[float, int]:
        choices = [
            (self._payoff(state, pit_a, pit_b), pit_a)
            for pit_a in range(earliest_a, state.laps_remaining)
        ]
        return min(choices, key=lambda item: (item[0], item[1]))

    def undercut(self, state: RaceState) -> tuple[float, int]:
        """B pits now; A selects its best counter-stop from the next lap on."""
        if state.laps_remaining == 1:
            return self._payoff(
                state, 0, 0, extra_pit_penalty=self.parameters.traffic_penalty
            ), 0
        choices = []
        for pit_a in range(1, state.laps_remaining):
            payoff = self._payoff(
                state,
                pit_a,
                0,
                extra_pit_penalty=self.parameters.traffic_penalty,
            )
            choices.append((payoff, pit_a))
        return min(choices, key=lambda item: (item[0], item[1]))

    def overcut(self, state: RaceState) -> tuple[float, int]:
        """A pits now; B selects the future stop producing its best payoff."""
        if state.laps_remaining == 1:
            return self._payoff(state, 0, 0), 0
        choices = []
        for pit_b in range(1, state.laps_remaining):
            payoff = self._payoff(
                state, 0, pit_b, clean_air_laps=pit_b
            )
            choices.append((payoff, pit_b))
        return max(choices, key=lambda item: (item[0], -item[1]))

    def future_game(self, state: RaceState) -> float:
        """Stackelberg value if both decline to pit on the current lap.

        B chooses a future stop lap and A observes that choice, selecting the
        response that minimizes B's finish payoff.
        """
        if state.laps_remaining == 1:
            return self._payoff(state, 0, 0)
        b_choices = []
        for pit_b in range(1, state.laps_remaining):
            payoff, _ = self._a_best_response(state, pit_b, earliest_a=1)
            b_choices.append((payoff, pit_b))
        return max(b_choices, key=lambda item: (item[0], -item[1]))[0]

    def build_matrix(self, state: RaceState) -> PayoffMatrix:
        mutual = self._payoff(state, 0, 0)
        overcut, _ = self.overcut(state)
        undercut, _ = self.undercut(state)
        both_stay = self.future_game(state)
        return PayoffMatrix(mutual, overcut, undercut, both_stay)

    @staticmethod
    def solve_matrix(matrix: PayoffMatrix) -> Decision:
        """Solve B's maximin choice after A's payoff-minimizing responses."""
        pit_responses = [(matrix.mutual_pit, "Pit"), (matrix.undercut, "Stay Out")]
        stay_responses = [(matrix.overcut, "Pit"), (matrix.both_stay, "Stay Out")]
        pit_value, pit_a = min(pit_responses, key=lambda item: (item[0], item[1]))
        stay_value, stay_a = min(stay_responses, key=lambda item: (item[0], item[1]))

        # On an exact tie, delaying preserves optionality, so B stays out.
        if pit_value > stay_value:
            return Decision("Pit", pit_a, pit_value)
        return Decision("Stay Out", stay_a, stay_value)

    @staticmethod
    def format_matrix(matrix: PayoffMatrix) -> str:
        return (
            "                         B: Pit       B: Stay Out\n"
            f"A: Pit                 {matrix.mutual_pit:+9.3f} s   {matrix.overcut:+9.3f} s\n"
            f"A: Stay Out            {matrix.undercut:+9.3f} s   {matrix.both_stay:+9.3f} s"
        )

    def run(self, initial_state: RaceState, *, verbose: bool = True) -> SimulationResult:
        state = initial_state
        while True:
            matrix = self.build_matrix(state)
            decision = self.solve_matrix(matrix)
            if verbose:
                print(f"\nLap {state.current_lap} | {state.laps_remaining} laps remaining")
                print(f"Gap: {state.gap:.3f} s | Tire ages A/B: {state.tire_age_a}/{state.tire_age_b}")
                print(self.format_matrix(matrix))
                print(
                    f"Backward-induction choice: B {decision.b_action}; "
                    f"A best response: {decision.a_response} ({decision.payoff:+.3f} s)"
                )

            if decision.b_action == "Pit" or state.laps_remaining == 1:
                payoff, counter_offset = self.undercut(state)
                if state.laps_remaining == 1:
                    counter_offset = 0
                result = SimulationResult(
                    trigger_lap=state.current_lap,
                    a_counter_lap=state.current_lap + counter_offset,
                    predicted_gap=abs(payoff),
                    b_wins=payoff > 0,
                )
                if verbose:
                    winner = "Car B" if result.b_wins else "Car A"
                    print("\n=== Final Strategy Summary ===")
                    print(f"Car B pit trigger: lap {result.trigger_lap}")
                    print(f"Car A optimal counter-stop: lap {result.a_counter_lap}")
                    print(f"Predicted winner: {winner} by {result.predicted_gap:.3f} s")
                return result

            time_a = lap_time(state.tire_age_a, self.parameters)
            time_b = lap_time(state.tire_age_b, self.parameters)
            state = state.advance_one_lap(time_a, time_b)

