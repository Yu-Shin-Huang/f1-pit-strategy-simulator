"""Instructions for reading the unsolved table; no recommendation or equilibrium."""
GUIDANCE_VERSION='matched-payoff-reading-v1'


def payoff_instruction():
    return (' Before choosing, READ context.payoff_forecasts. Locate your team_id in cars; '
        'joint_actions, expected_position and expected_total_race_seconds use that same car order. '
        'Compare your alternatives while holding the SAME rival action tuple fixed; never compare '
        'your best-case row with another action under different rival choices. For PACE also hold '
        'the possible own pit choice fixed when comparing modes; PIT keeps your committed pace fixed. '
        'Minimize expected finishing position first, then expected total race seconds. Rival choices '
        'are uncertain: assess consistent scenarios without assuming a hidden commitment or inventing '
        'scenario probabilities. Null forecasts and infeasible rows are not zero cost. Read the stated '
        'forecast assumptions and limits. In your short reason or pit justification, identify a matched '
        'scenario and the alternative forecasts supporting your choice; if departing from the forecasts, '
        'explicitly say why. Do not claim the table favors your action without checking its rows. '
        'No Nash equilibrium or recommended action is supplied; you make the decision.')
