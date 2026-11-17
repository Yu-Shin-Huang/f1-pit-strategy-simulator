"""Full-race Formula 1 strategy planning and simulation package."""

from .models import (
    BackgroundTrafficParameters,
    PassingMode,
    PassingParameters,
    CarPerformanceParameters,
    DriverPaceMode,
    PaceModeModel,
    MarkovRaceControlParameters,
    RaceControlEvent,
    RaceControlMode,
    RaceControlState,
    RaceControlStatus,
    SafetyCarParameters,
    TrackInteractionParameters,
    VSCParameters,
    standard_pace_mode_models,
)
from .optimizer import FullRaceOptimizer
from .controllers import (
    ControlledRaceResult,
    FixedPlanRaceController,
    GameActionEvaluation,
    GameDecisionAnalysis,
    MultiCarRaceRunner,
    PaceDecision,
    PlanAwareReactiveController,
    RaceControlAdaptiveController,
    RaceControlDecisionAnalysis,
    PitDecision,
    PublicCommittedPitDecision,
    PredictedGameOutcome,
    RaceController,
    RaceDecision,
    StartingTireDecision,
    StrategyLabel,
    SequentialPitObservation,
    SequentialGameTheoryController,
    format_controlled_race_result,
)
from .multi_car_environment import (
    CarEntry,
    ClassifiedCar,
    FieldClassification,
    MultiCarRaceEnvironment,
)
from .plan import FullRacePlan, FullRacePlanComparison, recover_all_plans
from .plan import (
    FamilyPlanCollection,
    KBestPlanCollection,
    recover_best_family_plans,
    recover_k_best_plans,
)
from .plan_execution import (
    PhaseThreeCompletionReport,
    PhaseTwoCompletionReport,
    format_phase_three_completion,
    validate_phase_three_completion,
    validate_phase_two_completion,
)

from .game_team import GameTheoryTeamController, TeamPayoffAnalysis, format_team_payoffs
from .game_evaluation import JointActionEvaluator, JointPayoff, JointForecastBranch

__all__ = [
    "GameTheoryTeamController",
    "TeamPayoffAnalysis",
    "format_team_payoffs",
    "JointActionEvaluator",
    "JointPayoff",
    "JointForecastBranch",
    "BackgroundTrafficParameters",
    "PassingMode",
    "PassingParameters",
    "FullRaceOptimizer",
    "ControlledRaceResult",
    "FixedPlanRaceController",
    "GameActionEvaluation",
    "GameDecisionAnalysis",
    "MultiCarRaceRunner",
    "PaceDecision",
    "PlanAwareReactiveController",
    "RaceControlAdaptiveController",
    "RaceControlDecisionAnalysis",
    "PitDecision",
    "PublicCommittedPitDecision",
    "PredictedGameOutcome",
    "RaceController",
    "RaceDecision",
    "StartingTireDecision",
    "StrategyLabel",
    "SequentialPitObservation",
    "SequentialGameTheoryController",
    "format_controlled_race_result",
    "CarEntry",
    "ClassifiedCar",
    "FieldClassification",
    "MultiCarRaceEnvironment",
    "CarPerformanceParameters",
    "DriverPaceMode",
    "PaceModeModel",
    "MarkovRaceControlParameters",
    "RaceControlEvent",
    "RaceControlMode",
    "RaceControlState",
    "RaceControlStatus",
    "SafetyCarParameters",
    "TrackInteractionParameters",
    "VSCParameters",
    "FullRacePlan",
    "FullRacePlanComparison",
    "FamilyPlanCollection",
    "KBestPlanCollection",
    "recover_all_plans",
    "recover_best_family_plans",
    "recover_k_best_plans",
    "PhaseTwoCompletionReport",
    "PhaseThreeCompletionReport",
    "format_phase_three_completion",
    "validate_phase_three_completion",
    "validate_phase_two_completion",
    "standard_pace_mode_models",
]

from .race_control_strategy import (
    RaceControlActionEvaluation,
    RaceControlContinuationResult,
    RaceControlContinuationSolver,
)

__all__.extend(
    (
        "RaceControlActionEvaluation",
        "RaceControlContinuationResult",
        "RaceControlContinuationSolver",
    )
)
