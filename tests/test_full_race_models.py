import unittest

from full_race.models import (
    CompoundModel,
    DriverPaceMode,
    FullRaceConfig,
    Pit,
    RaceRules,
    RaceControlEvent,
    RaceControlState,
    RaceControlStatus,
    PaceModeModel,
    SelectStartingTire,
    StayOut,
    TireInventory,
    TireSet,
    TrackInteractionParameters,
    VSCParameters,
    create_initial_state,
    legal_race_actions,
    legal_starting_actions,
    standard_pace_mode_models,
)
from models import TireCompound


def sample_config(**overrides) -> FullRaceConfig:
    values = {
        "race_name": "Test Grand Prix",
        "race_laps": 10,
        "track_base_time": 90.0,
        "pit_loss": 20.0,
        "lap_1_fuel_time_loss": 5.0,
        "compound_models": (
            CompoundModel(TireCompound.SOFT, 0.0, 0.10, 0.005, (0.5,)),
            CompoundModel(TireCompound.MEDIUM, 0.2, 0.05, 0.001, (0.7, 0.3)),
            CompoundModel(TireCompound.HARD, 0.5, 0.02, 0.0004, (1.0, 0.5)),
        ),
        "tire_sets": (
            TireSet("S1", TireCompound.SOFT),
            TireSet("M1", TireCompound.MEDIUM),
            TireSet("M2", TireCompound.MEDIUM, initial_age=2),
            TireSet("H1", TireCompound.HARD),
        ),
        "rules": RaceRules(),
    }
    values.update(overrides)
    return FullRaceConfig(**values)


class FullRaceInputTests(unittest.TestCase):
    def test_track_interaction_profiles_are_public_validated_inputs(self) -> None:
        disabled = TrackInteractionParameters.disabled()
        balanced = TrackInteractionParameters.balanced()
        attacker = TrackInteractionParameters.attacker_friendly()
        defender = TrackInteractionParameters.defender_friendly()
        self.assertFalse(disabled.enabled)
        self.assertTrue(balanced.enabled)
        self.assertLess(attacker.overtaking_difficulty, defender.overtaking_difficulty)
        self.assertGreater(attacker.attack_time_gain, defender.attack_time_gain)
        self.assertEqual(balanced.minimum_failed_pass_gap_seconds, 0.15)
        self.assertEqual(sample_config().track_interactions, disabled)
        self.assertEqual(
            sample_config(track_interactions=attacker).track_interactions,
            attacker,
        )

        invalid = (
            {"following_threshold_seconds": 0.0},
            {"attack_threshold_seconds": 2.1},
            {"maximum_dirty_air_time_loss": -0.1},
            {"maximum_dirty_air_wear_increase": 1.1},
            {"overtaking_difficulty": -0.1},
            {"primary_overtake_point_fraction": 1.1},
            {"minimum_failed_pass_gap_seconds": 0.0},
            {"attack_time_gain": float("nan")},
        )
        for values in invalid:
            with self.subTest(values=values):
                with self.assertRaises((TypeError, ValueError)):
                    TrackInteractionParameters(**values)

    def test_vsc_parameters_are_configurable_and_validated(self) -> None:
        parameters = VSCParameters(25.0, 0.4, 0.5)
        self.assertEqual(sample_config(vsc_parameters=parameters).vsc_parameters, parameters)
        for invalid in (
            {"lap_time_delta": -1.0},
            {"tire_wear_multiplier": 0.0},
            {"tire_wear_multiplier": 1.1},
            {"pit_loss_multiplier": -0.1},
            {"pit_loss_multiplier": 1.1},
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    VSCParameters(**invalid)

    def test_race_control_schedule_reports_start_of_lap_public_status(self) -> None:
        config = sample_config(
            race_control_events=(
                RaceControlEvent(2, RaceControlState.VSC, 3),
                RaceControlEvent(7, RaceControlState.SAFETY_CAR, 2),
            )
        )

        self.assertEqual(config.race_control_status(1), RaceControlStatus())
        self.assertEqual(
            config.race_control_status(2),
            RaceControlStatus(RaceControlState.VSC, 0, False),
        )
        self.assertEqual(
            config.race_control_status(4),
            RaceControlStatus(RaceControlState.VSC, 2, True),
        )
        self.assertEqual(config.race_control_status(5), RaceControlStatus())
        self.assertEqual(
            config.race_control_status(8),
            RaceControlStatus(RaceControlState.SAFETY_CAR, 1, True),
        )

    def test_race_control_schedule_rejects_invalid_events(self) -> None:
        with self.assertRaisesRegex(ValueError, "implicit"):
            RaceControlEvent(2, RaceControlState.GREEN, 1)
        with self.assertRaisesRegex(ValueError, "duration"):
            RaceControlEvent(2, RaceControlState.VSC, 0)
        with self.assertRaisesRegex(ValueError, "positive"):
            RaceControlEvent(0, RaceControlState.VSC, 1)
        with self.assertRaisesRegex(ValueError, "beyond"):
            sample_config(
                race_control_events=(
                    RaceControlEvent(10, RaceControlState.VSC, 2),
                )
            )
        with self.assertRaisesRegex(ValueError, "overlap"):
            sample_config(
                race_control_events=(
                    RaceControlEvent(2, RaceControlState.VSC, 3),
                    RaceControlEvent(4, RaceControlState.SAFETY_CAR, 2),
                )
            )
        with self.assertRaisesRegex(ValueError, "chronological"):
            sample_config(
                race_control_events=(
                    RaceControlEvent(6, RaceControlState.VSC, 1),
                    RaceControlEvent(2, RaceControlState.SAFETY_CAR, 1),
                )
            )

    def test_inventory_is_canonical_and_hashable(self) -> None:
        first = TireInventory((
            TireSet("M1", TireCompound.MEDIUM),
            TireSet("H1", TireCompound.HARD),
        ))
        second = TireInventory(tuple(reversed(first.sets)))
        self.assertEqual(first, second)
        self.assertEqual(hash(first), hash(second))

    def test_duplicate_tire_ids_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "unique"):
            TireInventory((
                TireSet("M1", TireCompound.MEDIUM),
                TireSet("M1", TireCompound.HARD),
            ))

    def test_config_requires_enough_compounds(self) -> None:
        with self.assertRaisesRegex(ValueError, "compound requirement"):
            sample_config(tire_sets=(
                TireSet("M1", TireCompound.MEDIUM),
                TireSet("M2", TireCompound.MEDIUM),
            ))

    def test_shared_fuel_loss_belongs_to_config(self) -> None:
        config = sample_config(lap_1_fuel_time_loss=6.0)
        state = create_initial_state(config, SelectStartingTire("M1"))
        self.assertEqual(config.lap_1_fuel_time_loss, 6.0)
        self.assertFalse(hasattr(state, "fuel"))

    def test_pit_reaction_time_defaults_to_two_seconds_and_is_validated(self) -> None:
        self.assertEqual(sample_config().pit_reaction_time_seconds, 2.0)
        self.assertEqual(
            sample_config(pit_reaction_time_seconds=0.0).pit_reaction_time_seconds,
            0.0,
        )
        for invalid in (-0.1, float("inf"), float("nan")):
            with self.subTest(invalid=invalid):
                with self.assertRaisesRegex(ValueError, "reaction time"):
                    sample_config(pit_reaction_time_seconds=invalid)

    def test_normal_mode_must_remain_enabled(self) -> None:
        with self.assertRaisesRegex(ValueError, "Normal"):
            sample_config(
                pace_mode_models=(
                    PaceModeModel(DriverPaceMode.PUSH, -0.2, 130),
                )
            )

    def test_pace_mode_requires_positive_integer_wear(self) -> None:
        with self.assertRaisesRegex(ValueError, "positive"):
            PaceModeModel(DriverPaceMode.CONSERVE, 0.25, 0)


class StrategyStateTests(unittest.TestCase):
    def test_starting_tire_is_consumed_without_warmup_or_stop(self) -> None:
        config = sample_config()
        state = create_initial_state(config, SelectStartingTire("M2"))
        self.assertEqual(state.lap, 1)
        self.assertEqual(state.current_tire.set_id, "M2")
        self.assertEqual(state.current_tire_age, 2)
        self.assertFalse(state.remaining_tires.contains("M2"))
        self.assertEqual(state.compounds_used, frozenset({TireCompound.MEDIUM}))
        self.assertEqual(state.stops_completed, 0)
        self.assertEqual(state.warmup_step, 2)

    def test_warmup_profiles_are_part_of_compound_model(self) -> None:
        config = sample_config()
        hard = config.compound_model(TireCompound.HARD)
        self.assertEqual(hard.warmup_profile, (1.0, 0.5))

    def test_negative_warmup_profile_value_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "warm-up"):
            CompoundModel(TireCompound.HARD, 0.5, 0.02, 0.0004, (1.0, -0.1))

    def test_warmup_profile_is_canonical_and_hashable(self) -> None:
        model = CompoundModel(
            TireCompound.HARD, 0.5, 0.02, 0.0004, [1.0, 0.5]
        )
        self.assertEqual(model.warmup_profile, (1.0, 0.5))
        hash(model)

    def test_equal_states_are_hashable(self) -> None:
        config = sample_config()
        first = create_initial_state(config, SelectStartingTire("S1"))
        second = create_initial_state(config, SelectStartingTire("S1"))
        self.assertEqual(first, second)
        self.assertEqual(hash(first), hash(second))


class LegalActionTests(unittest.TestCase):
    def test_each_available_set_can_be_a_starting_tire(self) -> None:
        actions = legal_starting_actions(sample_config())
        self.assertEqual(
            {action.set_id for action in actions}, {"S1", "M1", "M2", "H1"}
        )

    def test_unavailable_set_cannot_be_selected(self) -> None:
        config = sample_config(tire_sets=(
            TireSet("S1", TireCompound.SOFT),
            TireSet("M1", TireCompound.MEDIUM),
            TireSet("H1", TireCompound.HARD, available=False),
        ))
        self.assertNotIn(
            SelectStartingTire("H1"), legal_starting_actions(config)
        )
        with self.assertRaisesRegex(ValueError, "available"):
            create_initial_state(config, SelectStartingTire("H1"))

    def test_actions_include_stay_out_and_each_remaining_set(self) -> None:
        config = sample_config()
        state = create_initial_state(config, SelectStartingTire("S1"))
        actions = legal_race_actions(config, state)
        self.assertTrue(any(isinstance(action, StayOut) for action in actions))
        self.assertEqual(
            {action.set_id for action in actions if isinstance(action, Pit)},
            {"M1", "M2", "H1"},
        )

    def test_same_compound_stop_is_never_generated(self) -> None:
        config = sample_config()
        state = create_initial_state(config, SelectStartingTire("M1"))
        actions = legal_race_actions(config, state)
        self.assertNotIn(Pit("M2"), actions)
        self.assertEqual(
            {action.set_id for action in actions if isinstance(action, Pit)},
            {"S1", "H1"},
        )

    def test_final_lap_does_not_offer_a_pit_action(self) -> None:
        config = sample_config(race_laps=1)
        state = create_initial_state(config, SelectStartingTire("S1"))
        self.assertEqual(legal_race_actions(config, state), (StayOut(),))

    def test_stop_limit_removes_pit_actions(self) -> None:
        config = sample_config(rules=RaceRules(maximum_stops=1))
        state = create_initial_state(config, SelectStartingTire("S1"))
        state = type(state)(
            lap=state.lap,
            current_tire=state.current_tire,
            current_tire_age=state.current_tire_age,
            remaining_tires=state.remaining_tires,
            compounds_used=state.compounds_used,
            stops_completed=1,
            warmup_step=state.warmup_step,
        )
        self.assertEqual(legal_race_actions(config, state), (StayOut(),))

    def test_existing_actions_default_to_normal_mode(self) -> None:
        self.assertEqual(StayOut().mode, DriverPaceMode.NORMAL)
        self.assertEqual(Pit("H1").mode, DriverPaceMode.NORMAL)

    def test_enabled_modes_expand_each_tire_decision(self) -> None:
        config = sample_config(pace_mode_models=standard_pace_mode_models())
        state = create_initial_state(config, SelectStartingTire("S1"))
        actions = legal_race_actions(config, state)
        stay_modes = {
            action.mode for action in actions if isinstance(action, StayOut)
        }
        hard_modes = {
            action.mode
            for action in actions
            if isinstance(action, Pit) and action.set_id == "H1"
        }
        self.assertEqual(stay_modes, set(DriverPaceMode))
        self.assertEqual(hard_modes, set(DriverPaceMode))

    def test_starting_used_tire_derives_initial_effective_wear(self) -> None:
        state = create_initial_state(sample_config(), SelectStartingTire("M2"))
        self.assertEqual(state.current_tire_age, 2)
        self.assertEqual(state.effective_wear_units, 200)


if __name__ == "__main__":
    unittest.main()
