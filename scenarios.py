"""Curated real-race inputs adapted to the simulator's simple model."""

from dataclasses import dataclass

from models import RaceParameters, RaceState


@dataclass(frozen=True)
class RaceScenario:
    name: str
    description: str
    state: RaceState
    parameters: RaceParameters
    actual_outcome: str
    calibration_notes: tuple[str, ...]


SINGAPORE_2019 = RaceScenario(
    name="singapore-2019",
    description=(
        "2019 Singapore GP, start of lap 19: Charles Leclerc leads and "
        "Sebastian Vettel is the strategic chaser."
    ),
    state=RaceState(
        current_lap=19,
        laps_remaining=43,
        gap=3.502,
        tire_age_a=18,
        tire_age_b=18,
    ),
    parameters=RaceParameters(
        base_time=105.5,
        alpha=0.12,
        beta=0.006,
        pit_loss=22.0,
        traffic_penalty=0.5,
        clean_air_bonus=0.5,
        warmup_penalty=1.5,
    ),
    actual_outcome=(
        "Vettel pitted on lap 19, Leclerc responded on lap 20, and Vettel's "
        "undercut moved him ahead. Vettel ultimately won by 2.641 seconds."
    ),
    calibration_notes=(
        "The 3.502-second starting gap is reconstructed from official lap "
        "times through lap 18; lap-one timestamps are published only to the "
        "nearest second, so treat it as an approximation.",
        "Both Ferraris started on soft tires, modeled here as age 18 at the "
        "start of lap 19.",
        "The 105.5-second base and degradation coefficients approximate the "
        "roughly four-second old-tire/new-tire swing described by F1's race "
        "analysis; they are model calibration values, not official telemetry.",
        "Traffic, clean-air, and warm-up values are simplified estimates.",
        "Late safety cars are intentionally excluded because the simulator "
        "models a deterministic green-flag pit window.",
    ),
)


SCENARIOS = {SINGAPORE_2019.name: SINGAPORE_2019}


def get_scenario(name: str) -> RaceScenario:
    try:
        return SCENARIOS[name]
    except KeyError as error:
        raise ValueError(f"unknown scenario: {name}") from error

