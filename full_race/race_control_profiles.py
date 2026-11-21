"""Circuit-labelled event inputs; rates apply per eligible GREEN transition.

The generic rates are historically informed assumptions, not fitted hazards.
Duration distributions are synthetic. Custom profiles can supply calibrated
inputs without changing the runtime or team belief model.
"""
from dataclasses import dataclass
from full_race.models import MarkovRaceControlParameters


@dataclass(frozen=True)
class RaceControlProfile:
    name: str
    parameters: MarkovRaceControlParameters
    provenance: str

    def __post_init__(self):
        if not self.name.strip() or not self.provenance.strip():
            raise ValueError("profile name and provenance are required")
        if not isinstance(self.parameters, MarkovRaceControlParameters):
            raise TypeError("profile requires MarkovRaceControlParameters")
        if self.parameters.vsc_to_safety_car:
            raise ValueError("distribution profiles do not allow escalation")
        if self.parameters.vsc_continue_by_lap[-1] or self.parameters.safety_car_continue_by_lap[-1]:
            raise ValueError("distribution profiles require bounded durations")


GENERIC_PROFILE = RaceControlProfile(
    "Generic circuit", MarkovRaceControlParameters.from_duration_distributions(),
    "Assumed GREEN hazards: VSC 1%, SC 1.5%. Historical context: official F1 "
    "2025 previews Barcelona SC38%/VSC25%, Bahrain SC63%/VSC50%, "
    "Silverstone SC88%/VSC13%, Canada SC83%/VSC50% per race. "
    "These are not measured per-lap rates. Durations are synthetic.")
