"""Full-distance historical scenarios adapted to the Phase 1 planner."""

from dataclasses import dataclass

from full_race_models import (
    CompoundModel,
    FullRaceConfig,
    RaceRules,
    TireSet,
)
from models import TireCompound


@dataclass(frozen=True)
class HistoricalFullRaceScenario:
    """Reproducible historical inputs plus their modeling limitations."""

    name: str
    description: str
    config: FullRaceConfig
    historical_strategy: str
    calibration_notes: tuple[str, ...]
    source_urls: tuple[str, ...]


SINGAPORE_2019_FULL_RACE = HistoricalFullRaceScenario(
    name="singapore-2019-full-race",
    description=(
        "Deterministic green-flag pre-race model of the 61-lap 2019 "
        "Singapore Grand Prix."
    ),
    config=FullRaceConfig(
        race_name="2019 Singapore Grand Prix — green-flag model",
        race_laps=61,
        track_base_time=103.0,
        pit_loss=22.0,
        lap_1_fuel_time_loss=6.0,
        compound_models=(
            CompoundModel(
                TireCompound.SOFT,
                pace_offset=0.0,
                alpha=0.080,
                beta=0.00300,
                warmup_profile=(0.5,),
            ),
            CompoundModel(
                TireCompound.MEDIUM,
                pace_offset=0.3,
                alpha=0.045,
                beta=0.00080,
                warmup_profile=(0.8, 0.3),
            ),
            CompoundModel(
                TireCompound.HARD,
                pace_offset=0.6,
                alpha=0.025,
                beta=0.00035,
                warmup_profile=(1.2, 0.5),
            ),
        ),
        tire_sets=(
            TireSet("S1", TireCompound.SOFT),
            TireSet("M1", TireCompound.MEDIUM),
            TireSet("H1", TireCompound.HARD),
        ),
        rules=RaceRules(
            minimum_distinct_dry_compounds=2,
            maximum_stops=2,
        ),
    ),
    historical_strategy=(
        "The leading group used Soft to Hard. Vettel stopped on lap 19, "
        "Leclerc on lap 20, and Vettel won the 61-lap race."
    ),
    calibration_notes=(
        "Race distance, results, and observed pit laps come from official F1 "
        "and FIA timing documents.",
        "The 103-second base, six-second lap-one fuel effect, 22-second net "
        "pit loss, degradation curves, and warm-up profiles are transparent "
        "model estimates informed by the official lap analysis; they are not "
        "official Pirelli or team telemetry.",
        "The Soft curve reaches the managed pre-stop pace near lap 18. Hard "
        "is slower when new but supports the long historical final stint.",
        "Safety Cars, traffic, dirty air, overtaking difficulty, driver pace, "
        "and team interaction are excluded, so predicted total time should "
        "not be compared directly with the classified race time.",
        "The free-start result is a counterfactual. The Soft-start conditional "
        "plan is the historically comparable strategy.",
    ),
    source_urls=(
        "https://www.formula1.com/en/results/2019/races/1014/singapore/race-result",
        "https://www.fia.com/sites/default/files/2019_15_sgp_f1_r0_timing_racepitstopsummary_v01.pdf",
        "https://www.fia.com/sites/default/files/2019_15_sgp_f1_r0_timing_racelapanalysis_v01.pdf",
        "https://www.formula1.com/en/latest/article/what-the-teams-said-race-day-in-singapore-2019.4rRz5ZFx22xuAL6AeirgNK.4rRz5ZFx22xuAL6AeirgNK",
    ),
)


FULL_RACE_SCENARIOS = {
    SINGAPORE_2019_FULL_RACE.name: SINGAPORE_2019_FULL_RACE,
}


def get_full_race_scenario(name: str) -> HistoricalFullRaceScenario:
    try:
        return FULL_RACE_SCENARIOS[name]
    except KeyError as error:
        raise ValueError(f"unknown full-race scenario: {name}") from error
