"""Runtime scripted and seeded-Markov race-control lifecycle."""

import random
from full_race.seeding import seed_metadata

from full_race.models import (
    FullRaceConfig,
    RaceControlMode,
    RaceControlState,
    RaceControlStatus,
)


class RaceControlDirector:
    """Resolve one stable public status before each lap's team decisions."""

    def __init__(self, config: FullRaceConfig) -> None:
        self.config = config
        self._random = random.Random(seed_metadata(config).race_control)
        self._lap = 1
        self._state = RaceControlState.GREEN
        self._consecutive_laps = 0
        self._next_state = RaceControlState.GREEN
        self._status = RaceControlStatus()

    @property
    def status(self) -> RaceControlStatus:
        return self._status

    def reset(self) -> RaceControlStatus:
        self._random = random.Random(seed_metadata(self.config).race_control)
        self._lap = 1
        if self.config.race_control_mode is RaceControlMode.SCRIPTED:
            self._status = self.config.race_control_status(1)
            return self._status
        self._state = RaceControlState.GREEN
        self._consecutive_laps = 0
        self._next_state = self._sample_next_state()
        self._status = RaceControlStatus()
        return self._status

    def advance_after_lap(self) -> RaceControlStatus:
        previous = self._status.state
        self._lap += 1
        if self.config.race_control_mode is RaceControlMode.SCRIPTED:
            self._status = self.config.race_control_status(self._lap)
            return self._status

        self._state = self._next_state
        if self._state is RaceControlState.GREEN:
            self._consecutive_laps = 0
        elif self._state is previous:
            self._consecutive_laps += 1
        else:
            self._consecutive_laps = 1
        self._next_state = self._sample_next_state()
        self._status = RaceControlStatus(
            state=self._state,
            laps_elapsed=max(0, self._consecutive_laps - 1),
            ending_this_lap=(
                self._state is not RaceControlState.GREEN
                and self._next_state is not self._state
            ),
            is_restart=(
                self._state is RaceControlState.GREEN
                and previous is RaceControlState.SAFETY_CAR
            ),
        )
        return self._status

    def _continuation_probability(self, values: tuple[float, ...]) -> float:
        index = min(max(self._consecutive_laps, 1), len(values)) - 1
        return values[index]

    def _sample_next_state(self) -> RaceControlState:
        probabilities = self.config.markov_race_control
        draw = self._random.random()
        if self._state is RaceControlState.GREEN:
            if draw < probabilities.green_to_safety_car:
                return RaceControlState.SAFETY_CAR
            if draw < probabilities.green_to_safety_car + probabilities.green_to_vsc:
                return RaceControlState.VSC
            return RaceControlState.GREEN
        if self._state is RaceControlState.VSC:
            continue_probability = self._continuation_probability(
                probabilities.vsc_continue_by_lap
            )
            if draw < probabilities.vsc_to_safety_car:
                return RaceControlState.SAFETY_CAR
            if draw < probabilities.vsc_to_safety_car + continue_probability:
                return RaceControlState.VSC
            return RaceControlState.GREEN
        continue_probability = self._continuation_probability(
            probabilities.safety_car_continue_by_lap
        )
        return (
            RaceControlState.SAFETY_CAR
            if draw < continue_probability
            else RaceControlState.GREEN
        )
