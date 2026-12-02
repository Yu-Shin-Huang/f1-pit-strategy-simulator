# Revised v5 seed-0 experiment

Status: **COMPLETE**. 12/12 races, 732 shared laps. 1476 settled model calls.
Recorded API token charges: **$0.5289240**. Unresolved reservation: $0.0000000. Hard ceiling: $1.00.
Elapsed time: 26.8 minutes. Analysis adds $0 API cost.

Public nominal equations and coefficients, own pit progress and stop-rule clarification are retained in v5. Pit responses require four bounded justification fields. These are new results; original pilot files are preserved.

One environment seed, unseeded model responses; changed plans and interactions. Not a causal estimate or general controller ranking.

## Pi/game/fixed — unassisted

Each strategy starts twice at P1, P2 and P3. Results are within this matchup, not a common-opponent test of controller strength.

| Controller | P1 average | P2 average | P3 average | Overall | Wins / races | Mean gap (s) |
|---|---:|---:|---:|---:|---:|---:|
| fixed | 2.000 | 2.000 | 2.000 | 2.000 | 0/6 | 10.746 |
| game | 1.000 | 1.000 | 1.000 | 1.000 | 6/6 | 0.000 |
| pi | 3.000 | 3.000 | 3.000 | 3.000 | 0/6 | 58.075 |

## Pi/game/fixed — assisted

Each strategy starts twice at P1, P2 and P3. Results are within this matchup, not a common-opponent test of controller strength.

| Controller | P1 average | P2 average | P3 average | Overall | Wins / races | Mean gap (s) |
|---|---:|---:|---:|---:|---:|---:|
| fixed | 2.000 | 2.000 | 2.500 | 2.167 | 0/6 | 8.331 |
| game | 1.000 | 1.500 | 1.000 | 1.167 | 5/6 | 0.214 |
| pi | 2.000 | 3.000 | 3.000 | 2.667 | 1/6 | 27.599 |

## Original versus revised Pi

| Condition | Rotation | Grid | Original finish | Revised finish | Original gap (s) | Revised gap (s) | Revised minus original (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| unassisted | 1 | 1 | 3 | 3 | 134.453 | 65.285 | -69.169 |
| unassisted | 2 | 1 | 3 | 3 | 102.776 | 55.357 | -47.420 |
| unassisted | 3 | 2 | 3 | 3 | 121.409 | 56.168 | -65.241 |
| unassisted | 4 | 3 | 3 | 3 | 155.428 | 17.994 | -137.434 |
| unassisted | 5 | 2 | 3 | 3 | 89.323 | 79.413 | -9.910 |
| unassisted | 6 | 3 | 3 | 3 | 146.142 | 74.234 | -71.908 |
| assisted | 1 | 1 | 3 | 1 | 55.270 | 0.000 | -55.270 |
| assisted | 2 | 1 | 3 | 3 | 94.269 | 34.797 | -59.471 |
| assisted | 3 | 2 | 3 | 3 | 115.851 | 55.048 | -60.803 |
| assisted | 4 | 3 | 3 | 3 | 88.325 | 52.417 | -35.908 |
| assisted | 5 | 2 | 3 | 3 | 45.335 | 9.612 | -35.723 |
| assisted | 6 | 3 | 3 | 3 | 89.768 | 13.722 | -76.046 |

## Pit and tyre decisions

### unassisted, rotation 1, Pi starts P1

Starting set: H1; original advisory windows: [{'earliest_lap': 30, 'latest_lap': 40}]. Actual stints: Hard laps 1–27, Medium laps 28–31, Soft laps 32–61.
Total recorded degradation: 96.268 s.

Lap 27: H1 → M1, GREEN, pit loss 22.0 s; fallback: False.

> Pit now to avoid stretching heavily worn hard tyres across the remaining 35 laps; use the required medium compound.

- **why_now:** Lap 27 is within the planned 30–40 window only approximately; hard wear is already 26.3 age units.
- **why_this_tyre:** Medium gives a viable 34-lap final stint with lower degradation than soft.
- **benefit_vs_pit_loss:** Pit costs 22 seconds plus reaction and uncertain traffic; fresh medium reduces late-stint wear, but net gain is uncertain.
- **compound_rule_status:** Medium adds the required second distinct dry compound; one stop is sufficient.

Lap 31: M1 → S1, VSC, pit loss 13.2 s; fallback: False.

> Pit during VSC: reduced nominal loss and fresh Softs for the final 30 laps; the remaining stint is viable.

- **why_now:** VSC halves the pit-loss multiplier; pit now to use the neutralized window.
- **why_this_tyre:** Fresh Soft set is available and offers the quickest nominal pace for the final 30 laps.
- **benefit_vs_pit_loss:** Nominal pit loss is 13.2 seconds, plus 2 seconds reaction; net race-time benefit is uncertain.
- **compound_rule_status:** Hard and Medium already satisfy the two-compound rule; this additional stop is optional.

### unassisted, rotation 2, Pi starts P1

Starting set: M1; original advisory windows: [{'earliest_lap': 28, 'latest_lap': 40}]. Actual stints: Medium laps 1–22, Hard laps 23–31, Soft laps 32–61.
Total recorded degradation: 91.392 s.

Lap 22: M1 → H1, GREEN, pit loss 22.0 s; fallback: False.

> Pit now near the planned window: medium wear is 21 age units with 40 laps remaining. Hard offers lower degradation for the long final stint; this completes the two-compound requirement with one stop.

- **why_now:** At 21 wear-age units, medium degradation is rising; pitting now starts the long final stint.
- **why_this_tyre:** Hard has substantially lower nominal degradation than Medium and lasts the remaining 40 laps.
- **benefit_vs_pit_loss:** Pit costs 22 seconds plus uncertain traffic; lower Hard degradation may offset this, but exact net gain is unknown.
- **compound_rule_status:** Hard adds the required second dry compound; one stop satisfies the rule.

Lap 31: H1 → S1, VSC, pit loss 13.2 s; fallback: False.

> Pit under VSC for the final 31 laps: the current Hard has accumulated 9.2 age units, and the reduced pit loss makes a fresh Soft preferable despite uncertain degradation and traffic.

- **why_now:** VSC reduces pit loss to 60% of nominal; this is the final opportunity to stop.
- **why_this_tyre:** Fresh Soft is the only available set and has lower nominal pace offset than Hard.
- **benefit_vs_pit_loss:** VSC pit loss is nominally 13.2 seconds plus 2-second reaction; net advantage is uncertain.
- **compound_rule_status:** Hard and Medium already satisfy the two-compound requirement; this uses the sole remaining stop.

### unassisted, rotation 3, Pi starts P2

Starting set: H1; original advisory windows: [{'earliest_lap': 28, 'latest_lap': 42}]. Actual stints: Hard laps 1–22, Medium laps 23–31, Soft laps 32–61.
Total recorded degradation: 83.927 s.

Lap 22: H1 → M1, GREEN, pit loss 22.0 s; fallback: False.

> Pit now to switch compounds while 40 laps remain; Medium should provide a better long-stint balance than Soft. One stop completes the compound requirement.

- **why_now:** 21-lap Hard stint; pitting now leaves 40 laps for the required compound switch.
- **why_this_tyre:** Medium is the sensible long-stint choice; Soft longevity is uncertain.
- **benefit_vs_pit_loss:** Green pit costs 22 seconds plus possible traffic; net time benefit cannot be quantified from available evidence.
- **compound_rule_status:** Hard used; fitting Medium satisfies the two-distinct-compound rule after one stop.

Lap 31: M1 → S1, VSC, pit loss 13.2 s; fallback: False.

> Pit under VSC: reduced loss makes the final 31-lap stint on fresh Soft preferable to retaining the worn Medium; compound rule is already satisfied.

- **why_now:** VSC cuts nominal pit loss to 13.2s; this is the final lap to pit before the race ends.
- **why_this_tyre:** Fresh Soft has no initial age and offers lower warmup and pace offset than the available alternatives; degradation is higher.
- **benefit_vs_pit_loss:** Fresh tyres may recover the 13.2s VSC stop cost over 31 laps, but exact net gain is uncertain.
- **compound_rule_status:** Satisfied: Hard and Medium already used; this is the second and final permitted stop.

### unassisted, rotation 4, Pi starts P3

Starting set: M1; original advisory windows: [{'earliest_lap': 24, 'latest_lap': 34}]. Actual stints: Medium laps 1–21, Hard laps 22–61.
Total recorded degradation: 44.438 s.

Lap 21: M1 → H1, GREEN, pit loss 22.0 s; fallback: False.

> Switching now to Hard projects an efficient final stint and satisfies the distinct-compound rule with one stop.

- **why_now:** At lap 21, the advised window starts at 24, but pitting now begins the long final stint; no need to delay just to use the window.
- **why_this_tyre:** Hard has the lowest nominal degradation and is suitable for the remaining 40 laps; its warmup cost is brief.
- **benefit_vs_pit_loss:** Green pit loss is 22 seconds plus uncertain traffic; lower Hard degradation may offset some cost, but the net benefit is unquantified.
- **compound_rule_status:** Medium has been used; switching to Hard satisfies the two-distinct-compound requirement with one stop.

### unassisted, rotation 5, Pi starts P2

Starting set: M1; original advisory windows: [{'earliest_lap': 25, 'latest_lap': 40}]. Actual stints: Medium laps 1–19, Hard laps 20–28, Soft laps 29–61.
Total recorded degradation: 105.687 s.

Lap 19: M1 → H1, GREEN, pit loss 22.0 s; fallback: False.

> Pit now for a fresh Hard stint and satisfy the two-compound rule with one stop; continuing on worn Medium risks further degradation.

- **why_now:** Lap 19; one stop is enough, and pitting now leaves 42 laps for the fresh set.
- **why_this_tyre:** Hard avoids another Soft stint and has lower nominal degradation than Medium.
- **benefit_vs_pit_loss:** GREEN pit loss is 22 seconds plus 2-second reaction; fresh-tyre gain is uncertain and not quantified.
- **compound_rule_status:** Medium already used; fresh Hard satisfies the two-distinct-compound rule.

Lap 28: H1 → S1, GREEN, pit loss 22.0 s; fallback: False.

> Pit now on lap 28: 33 laps remain, and fresh Softs likely recover more pace than the 22-second green pit loss; track position is not immediately contested from behind.

- **why_now:** Lap 28 leaves 33 laps; delaying extends the Hard stint and reduces the useful fresh-tyre window.
- **why_this_tyre:** S1 is the only available set; fresh Softs offer the strongest nominal pace offset.
- **benefit_vs_pit_loss:** Green stop costs 22 seconds plus uncertain traffic/reaction effects; net time benefit cannot be quantified from available data.
- **compound_rule_status:** Hard and Medium already satisfy the two-compound requirement; this stop is optional, with one stop remaining.

### unassisted, rotation 6, Pi starts P3

Starting set: H1; original advisory windows: [{'earliest_lap': 28, 'latest_lap': 40}]. Actual stints: Hard laps 1–23, Medium laps 24–29, Soft laps 30–61.
Total recorded degradation: 93.086 s.

Lap 23: H1 → M1, GREEN, pit loss 22.0 s; fallback: False.

> Pit now to begin the required second-compound stint with 38 laps remaining. Medium offers a more durable stint than Soft; rivals remain out, but the nominal 22-second green pit loss makes timing uncertain.

- **why_now:** With 38 laps left, starting the required second compound now avoids extending the worn Hard stint.
- **why_this_tyre:** Medium's lower degradation than Soft is better suited to a long remaining stint.
- **benefit_vs_pit_loss:** Green pit loss is nominally 22 seconds plus uncertain traffic; future pace and rival strategies are unknown.
- **compound_rule_status:** Hard used; Medium will satisfy the two-distinct-dry-compound requirement after the stop.

Lap 29: M1 → S1, GREEN, pit loss 22.0 s; fallback: False.

> Pit for a fresh Soft stint over the remaining 33 laps; degradation and traffic make net benefit uncertain.

- **why_now:** Lap 29 begins the planned window; 33 laps remain, so delaying adds wear to the Medium stint.
- **why_this_tyre:** Soft is the only available set and supplies a fresh final stint; its faster pace offsets higher degradation initially.
- **benefit_vs_pit_loss:** Green pit loss is 22 seconds plus 2-second reaction time and uncertain traffic; expected net gain cannot be quantified from observations.
- **compound_rule_status:** Already satisfied with Hard and Medium; this stop is optional, not required.

### assisted, rotation 1, Pi starts P1

Starting set: H1; original advisory windows: [{'earliest_lap': 30, 'latest_lap': 40}]. Actual stints: Hard laps 1–31, Medium laps 32–61.
Total recorded degradation: 43.029 s.

Lap 31: H1 → M1, VSC, pit loss 13.2 s; fallback: False.

> Pit under VSC now: reduced pit loss and medium offers a plausible balance for 30 remaining laps. Forecasts favor this over staying, but are approximate.

- **why_now:** VSC cuts nominal pit loss from 22s to 13.2s; no visible pit traffic.
- **why_this_tyre:** Medium has lower degradation than Soft and is suitable for the remaining 30 laps, subject to uncertainty.
- **benefit_vs_pit_loss:** Approximate forecast favors Medium over staying by 7.879s; outcomes and future interactions remain uncertain.
- **compound_rule_status:** Hard already used; fitting Medium satisfies the two-distinct-compound requirement with one stop.

### assisted, rotation 2, Pi starts P1

Starting set: H1; original advisory windows: [{'earliest_lap': 35, 'latest_lap': 35}]. Actual stints: Hard laps 1–30, Medium laps 31–38, Soft laps 39–61.
Total recorded degradation: 54.976 s.

Lap 30: H1 → M1, GREEN, pit loss 22.0 s; fallback: False.

> Pit now for the required compound change, then run the remaining 31 laps on Medium. Staying out leaves no later advisory opportunity; Soft is faster on fresh tyres but has much higher degradation.

- **why_now:** Lap 30 starts a 31-lap final stint; the only advisory window is lap 35, so pit now rather than risk missing the compound change.
- **why_this_tyre:** Medium has lower degradation than Soft and is the more durable choice for 31 laps; set M1 is available.
- **benefit_vs_pit_loss:** Green pit loss is 22 seconds plus possible traffic; forecast favors staying now by 9.0 seconds, so net benefit is uncertain.
- **compound_rule_status:** Hard used so far; fitting Medium satisfies the two-distinct-compound rule with one stop.

Lap 38: M1 → S1, GREEN, pit loss 22.0 s; fallback: False.

> A fresh Soft set for the final 23 laps should recover enough pace to justify the 22-second nominal pit loss; traffic adds uncertainty. One stop is used and the two-compound requirement is already satisfied.

- **why_now:** With 24 laps including this one remaining, pitting now gives the fresh set 23 laps; delaying reduces its benefit.
- **why_this_tyre:** Soft is the only available set and has lower nominal degradation than Medium.
- **benefit_vs_pit_loss:** Nominal pit loss is 22 seconds, plus uncertain traffic; exact net gain is unknown, but Soft pace and fresh wear may offset it.
- **compound_rule_status:** Already satisfied with Hard and Medium; this would be the second and final stop.

### assisted, rotation 3, Pi starts P2

Starting set: M1; original advisory windows: [{'earliest_lap': 30, 'latest_lap': 40}]. Actual stints: Medium laps 1–25, Hard laps 26–31, Soft laps 32–61.
Total recorded degradation: 89.939 s.

Lap 25: M1 → H1, GREEN, pit loss 22.0 s; fallback: False.

> Take the conservative long-run compound now; prioritize maintaining position, though forecasted position benefits are uncertain.

- **why_now:** Lap 25 is early versus the advisory window, but the worn Medium has 2,631 wear units and degradation is accelerating.
- **why_this_tyre:** Hard has the lowest degradation coefficients and can cover the remaining 36 laps nominally; sampled pace and wear remain uncertain.
- **benefit_vs_pit_loss:** Pit costs 22 seconds in green conditions, with a 30% chance of 0.8 seconds traffic delay; net benefit versus staying is uncertain.
- **compound_rule_status:** This stop changes from Medium to Hard, satisfying the two-distinct-compound rule; no second stop is required.

Lap 31: H1 → S1, VSC, pit loss 13.2 s; fallback: False.

> Pit under VSC: reduced pit loss makes the remaining 30-lap stint on fresh Softs preferable to staying on worn Hards; forecasts favor pitting.

- **why_now:** VSC reduces pit-loss multiplier to 0.6; this is the available opportunity with 30 laps remaining.
- **why_this_tyre:** S1 is fresh Soft; it offers stronger nominal pace but higher degradation over the 30-lap stint.
- **benefit_vs_pit_loss:** VSC pit loss is nominally 13.2s, plus reaction time; forecasts favor pitting, but exact net saving is uncertain.
- **compound_rule_status:** Hard and Medium already used, so the two-compound requirement is satisfied; this uses the final stop.

### assisted, rotation 4, Pi starts P3

Starting set: M1; original advisory windows: [{'earliest_lap': 25, 'latest_lap': 35}]. Actual stints: Medium laps 1–24, Hard laps 25–35, Soft laps 36–61.
Total recorded degradation: 71.242 s.

Lap 24: M1 → H1, GREEN, pit loss 22.0 s; fallback: False.

> Pit now for the required compound change; hard is the best fit for the 37 remaining laps, avoiding another stop if its stint holds.

- **why_now:** Lap 24 is within the advisory window; pitting now starts the new tyre next lap and leaves 37 laps.
- **why_this_tyre:** Hard has the lowest nominal degradation; soft is costly over a long stint.
- **benefit_vs_pit_loss:** Green pit loss is 22 seconds plus possible traffic and reaction costs; net gain versus staying is uncertain.
- **compound_rule_status:** Hard adds a second distinct compound, satisfying the minimum; no further stop is required.

Lap 35: H1 → S1, GREEN, pit loss 22.0 s; fallback: False.

> Pit now for a fresh Soft stint over the final 26 laps. The nominal forecast favors pitting over staying by 23.4 seconds in race time, though it predicts the same finishing position; actual traffic and pace remain uncertain.

- **why_now:** With 26 laps left, a fresh set can offset the 22-second nominal pit loss; the forecast favors pitting in race time.
- **why_this_tyre:** S1 is the only remaining set and fresh Soft offers the best nominal pace for this stint.
- **benefit_vs_pit_loss:** Advisory forecast estimates 23.414 seconds faster than staying; outcomes are uncertain and position remains 3rd.
- **compound_rule_status:** Hard and Medium already satisfy the two-compound requirement; this is an optional second stop.

### assisted, rotation 5, Pi starts P2

Starting set: H1; original advisory windows: [{'earliest_lap': 30, 'latest_lap': 40}]. Actual stints: Hard laps 1–29, Medium laps 30–61.
Total recorded degradation: 44.656 s.

Lap 29: H1 → M1, GREEN, pit loss 22.0 s; fallback: False.

> Pit now for fresh medium and meet the compound rule; nominal pit loss is substantial, but extending the worn hard risks further degradation.

- **why_now:** Lap 29 is within the advisory window; 33 laps remain and hard wear is 3146 units.
- **why_this_tyre:** Medium provides a viable remaining stint with lower degradation than soft; set M1 is fresh.
- **benefit_vs_pit_loss:** Pit costs 22 seconds plus uncertain traffic risk; fresh medium may reduce wear losses, but net saving is uncertain.
- **compound_rule_status:** Hard used; changing to medium satisfies the two-compound requirement. One stop completed.

### assisted, rotation 6, Pi starts P3

Starting set: M1; original advisory windows: [{'earliest_lap': 24, 'latest_lap': 38}]. Actual stints: Medium laps 1–20, Hard laps 21–61.
Total recorded degradation: 43.012 s.

Lap 20: M1 → H1, GREEN, pit loss 22.0 s; fallback: False.

> Pit now for a fresh Hard stint: 42 laps remain, and this uses the required second compound. Hard is the more suitable durable choice; current position is close, so avoid extending worn Mediums.

- **why_now:** 42 laps remain; pitting now starts the fresh stint and avoids extending the current worn Mediums.
- **why_this_tyre:** Fresh Hard is the available durable compound for the long remaining distance.
- **benefit_vs_pit_loss:** Green pit loss is 22 seconds plus uncertain traffic; future pace benefit cannot be quantified reliably.
- **compound_rule_status:** Medium already used; Hard satisfies the two-distinct-compound requirement after the stop.


## Reliability and scope

Accepted public briefs: 1476; recorded decisions: 1476; fallback decisions: 52; accepted optional-memory updates: 0.
Fallbacks changed 19 model-proposed actions. Wins and positions belong to the implemented Pi-plus-fallback controller, not an isolated pure-model policy.
1 START responses failed validation and used the baseline starting-plan fallback. Those plans were not independently selected by Pi.
Most fallback errors are overlong reasons; two pit justifications exceed their field limit and some responses contain extra prose. These are recorded failures, not paid retries.
Action and recorded-response replays are checked by the runner. Pit justifications are model-provided statements, not verified proofs of benefit. No paid retries or configuration changes were made during the run.
The two assistance conditions and opponent results remain separate. Seed0 has VSC but no SC and disabled DNF; this run cannot establish all-scenario adaptation or between-seed uncertainty.
No further seeds or experiments are authorized by this completed run. See `completion.json`, `performance_by_grid.csv`, `original_vs_revised.csv`, `race_reviews.json` and the durable `budget.json`.
