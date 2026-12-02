# F1 Pit Strategy Simulator — Continuation Handoff

## Latest: Recovery safeguards implemented offline — December 2, 2026

See `reports/provider_recovery/summary.md`. Future live entry points now enable
per-decision request/response/action/memory checkpoints and environment/RNG
snapshots. Exact local replay checks configuration/code identity and observations
before any new dispatch; errors pause before applying a fallback lap. Durable
success receipts can recover a crash before settlement/checkpoint commit.
HTTP/stream diagnostics are bounded and credential-redacted. Transient HTTP
retries default to zero; enabling paid retries requires explicit authorization,
keeps unknown charges at full bounds, and preserves the same cumulative ledger.
Policy/auth/invalid/unknown errors stop. 89 focused Python tests and standalone
JavaScript diagnostic fixtures pass. No installation or environment writes.

No API call, prompt/model change, budget reset or experiment resume occurred.
The historical PIT26 race remains stopped with its original evidence. It predates
these checkpoints and would need offline cache migration. Next live work is only
a separately estimated, explicitly approved small diagnostic, not a full rerun.

## Current: Manual retry hit provider POLICY REJECTION at PIT26 — STOPPED

User said "try again". Exact replay reused31old responses without charges and
restored before failedPIT14; retry succeeded.2.5s live-call spacing. At PIT26,
provider rejected with "Invalid prompt: your prompt was flagged as potentially
violating our usage policy." It gave no exact triggering text. Do not assume
rate limits or actual harmful content; no further paid requests were made.

Output remains `reports/payoff_reading_rotation1/`, current26lap evidence under
`race/`, old14lap attempt under `attempt1/`, rejected payload in
`failed_provider_request.json`. Retry log `reports/payoff_reading_rotation1_retry.log`.
57confirmed responses, 59cumulative attempts. Confirmed cost$0.0311090;
retained unresolved allowances$0.017152; maximum accounted$0.0482610
under original$0.15cap. Budget STOPPED_UNCERTAIN. No paid process running.
Partial26lap physics replay passes; no finishing/performance result exists.

`LiveBudget.resume_after_user_retry` carries unknown charges at full upper
bounds; never clears them or resets spent money. Only explicit manual retry is
supported; no retry loop. Existing automated corrections remain content-only.
32Python-only tests passed plus exact offline snapshot reconstruction. No installs.

Next work may inspect the rejected payload offline. Do not repeatedly send the
policy-flagged payload or alter words to evade provider safeguards. Any permitted
future continuation needs deliberate diagnosis and user direction. Preserve both
failed-attempt charges and partial histories; do not claim the race completed.


## Current: Approved payoff-reading race STOPPED at lap14 — no paid work running

User approved the one61lap assisted rotation with$0.15cap. Execute attempted
`payoff_reading_assisted_rotation1_seed0_2026_12_01`, output
`reports/payoff_reading_rotation1/`, log `reports/payoff_reading_rotation1_run.log`.
Provider failed PIT14response with generic "Provider did not complete; cost
uncertain". Guard stopped further calls.32attempts,31confirmed responses.
Confirmed cost$0.0173252; unresolved maximum reservation$0.008576;
maximum accounted$0.0259012 below$0.15. Do not clear this reservation, reset
the ledger or automatically retry the failed request.

3bounded corrections succeeded and6local format repairs before transport error.
One legal fallback on failed PIT14; partial14lap action replay passes.
No finishing result. See completion.json and summary.md for limitations.
Detailed provider message/usage was lost by the prior generic SDK error wrapper;
logging was improved OFFLINE after stop to retain sanitized errorMessage in
future. No call was made to test that change. Exact cause/billing unknown.

Do not report this as a completed race or silently start another paid run.
Any continuation must explicitly address uncertain cost and the no-transport-
retry policy. Preserve partial evidence and both earlier completed pilots.

## Latest: Explicit payoff-reading prompt implemented; one-race rerun PENDING COST APPROVAL

User asked to make assisted Pi explicitly read/compare the table and rerun first
rotation. Interpreted as seed0 assisted rotation1: PiP1/gameP2/fixedP3,61laps.
Because the user previously required cost-before-permission for every paid task,
NO paid call has been made; present the fresh estimate/cap for approval first.

`AgentConfig(payoff_guidance=True)` (requires payoff assistance) adds explicit
car-index/column mapping, same-rival comparisons, position-then-time objective,
null/infeasible handling and forecast citation/departure explanation. PACE also
conditions on the same own pit choice; PIT pace stays committed. No equilibrium
or action selection is computed. Budget omissions remove the read-table prompt.
Legacy configurations defaultFalse and remain replayable.

51Python-only tests pass with network/subprocesses blocked; pure mock6lap runner
check/replays pass. All122historical tables retained. See
`reports/payoff_reading_rotation1/summary.md`, `proposal.json`, `preflight.json`,
examples, and `reports/payoff_reading_preflight_tests.log`.
Estimated **$0.06–$0.08**, proposed **$0.15hard cap**, notice$0.12, maximum246calls
(123primary plus at most one correction each). Correctors are scoped only to
new `PAYOFF_READ_RUN_ID`; existing paid scopes remain closed for corrections.
This code/registry/file is not conversational spending approval.

Only AFTER user approves the new estimate/cap:
`pi_agent/bin/python -B -m full_race.agent_payoff_first_rotation --execute`
(default output `reports/payoff_reading_rotation1`; log it inside project).
Without `--execute`, it only prepares/estimates and never calls Pi. Guard checks
existing budget.json exclusively to prevent accidental duplicate paid runs.
This test also enables local response repair; compare as a revised controller,
not isolated prompt causality. No more rotations/seeds authorized.


## Latest: Response repair + one correction implemented OFFLINE

User authorized code changes and explicitly said NOT to rerun Pi. No Pi/SDK
sessions or API calls were run.84Python-only regression tests passed with
network and subprocess launches blocked. Pure scripted fixtures and recorded
response classification only. No installs/shared-env writes.

`AgentConfig(response_recovery=True,max_correction_attempts=1)` opts into
`repair-then-one-correction-v1`; defaults preserve strict historical replay.
Legal actions survive reason>240chars or required pit-justification fields>140:
truncate only explanations, keep raw text and log warnings. Extract JSON from
prose only for one complete unambiguous top-level object; reject multiple
objects, broken wrappers, duplicate keys, arrays and nonfinite values.

Invalid/missing actions or required justification allow one correction with
identical observations/legal actions/context/history and bounded error feedback.
No environment advance or memory/plan commit while correcting. No third attempt;
no correction on transport failure/timeout or hard token/response limits.
All attempts and aggregate usage are saved; recorded-response replay handles
both attempts. Invalid optional memory still does not discard a legal action.

Both existing closed live authorizations have `correction_calls_authorized=False`.
Paid corrections need a new approved cost estimate/run/budget/call allowance;
this coding task grants no paid permission. Future revised live configuration
opts into local repair, but cannot add paid correction calls under old scopes.

`python -B -m full_race.agent_recovery_audit` is free, reads saved artifacts,
blocks network/subprocesses, and performs no historical race reruns. Of the
latest pilot's52fallback responses,50would be locally valid under the new
parser;2are ambiguous and need correction/fallback. This is response-validity
classification, NOT a revised performance result. All historical artifacts and
closed budget call counts are unchanged. See `reports/response_recovery/summary.md`,
`classification.json`, `cases.json`, `completion.json`, and
`reports/response_recovery_regression_tests.log`.


## Current: Revised v5 seed-0 live experiment COMPLETE

Authorized rerun ID `phase7_7_v5_seed0_authorized_2026_12_01` finished:
12×61laps=732sharedlaps,1476settled GPT-6-luna calls,26.8minutes.
Recorded API token cost **$0.528924**, within estimated$0.49–$0.71 and hard$1cap.
$0.80notice not reached; zero unresolved reservations. No paid work running.
Budget status COMPLETE. Do not reuse this authorization for further paid runs.

Results remain separate in `reports/phase7_7_context_revision_live/`:
`summary.md`, `completion.json`, `performance_by_grid.csv`,
`original_vs_revised.csv`, `race_reviews.json`, `budget.json`, `requests.jsonl`,
`manifest.json`, per-race compressed evidence. The original pilot is unchanged.
`full_race/agent_revision_report.py` regenerates this report without API calls.

Pi unassisted: P1/P2/P3/overall mean finish3/3/3/3; mean gap58.075s versus
old124.922s;0/6wins. Assisted: P1/P2/P3 means2/3/3, overall2.667; mean gap27.599s
versusold81.470s;1/6wins. Keep game/fixed results separate by assistance condition.
One environment seed and unseeded model responses; not population/causal evidence.

All action/response replays passed;474tests pass. 52/1476decisions used fallback,
19changed a parsable model-proposed action.45errors were overlong reasons,
2pit justifications over length,5JSON formatting failures. One START failure
used the existing baseline starting-plan fallback. These are Pi-plus-fallback
controller results, not pure-model performance. No paid retries or prompt edits
during run. V5 briefs appear in all1476requests; optional memory stillunused.

Next: discuss response-format handling/fallback influence before larger trials.
No new seed count, matchup expansion, paid validation or environment install is
authorized. Continue using pi_agent Python-B; keep code/files inside project.

## Latest: Post-7.7 context revision implemented OFFLINE — live rerun pending

New opt-in `AgentConfig(informed_context=True)` sends `pi-agent-v5` requests.
`full_race/agent_model_brief.py` retains public nominal equations, wear-units,
pace effects, pit/VSC/SC parameters and examples every call. It adds factual own
pit history, stops remaining, compound-rule status and next advisory window.
One stop is explicitly allowed; two compounds do not mean two stops.

PIT actions require four bounded `pit_justification` fields (140 characters
per field; target100–150 tokens total), in the SAME decision call. Stay-out
responses omit them. Old v1–v4 schemas/replays are preserved. No solved fixed
plan, Nash choice, hidden rival wear or future outcomes are supplied.
The live comparison configuration now opts into v5 for any FUTURE approved
rerun. Do not execute the old dated authorization command as permission for a
new run: a new approved budget/manifest is required.

473 tests passed. `python -B -m full_race.agent_context_revision` uses only
historical payload processing and real-SDK fake-provider smoke runs, API$0.
All1476 historical payload upgrades validate; all732 payoff tables retained.
Two6lap smokes have zero fallback and pass action/response replay.
No installation or shared-env writes. Use existing pi_agent Python-B.

See `reports/phase7_7_context_revision/summary.md`, `completion.json`,
`rerun_estimate.json`, examples and regression log. Same seed0 experiment:
12×61laps,1476maxcalls, Pi/game/fixed, six rotations, assistanceoff/on.
Estimated **$0.49–$0.71**, suggested budget$1. Approximate historical-byte/token
estimate, not a billing guarantee. Rerun is NOT authorized or started.
Old pilot remains separate development evidence. No final seed count selected.


## Latest: Phase 7.7 seed-0 analysis implemented, no paid calls

`full_race/agent_behavior_analysis.py` reads all 12 live pilot artifacts,
blocks network and subprocess dispatch, and writes `reports/phase7_7/`.
It does not change source races or prompts. API cost $0. The report separates
assistance conditions/opponent combinations and gives P1/P2/P3 plus equal-grid
overall finish averages, reconciled time accounting, paired grid differences,
12 readable lap reports, all 732 Pi lap timelines, forecast and reason audits.

Results: game first, fixed second, Pi third from every grid. Pi average gap
124.922 s unassisted vs 81.470 s assisted. Long Soft stints (30–42 laps) and
second stops account for major observed time losses. One example pits M→H at20
then H→S at22, leaving 39 Soft laps and 10.53228 s final-lap degradation.
Game pits under VSC31 for13.2 s versus fixed GREEN35 for22 s. One VSC lap/race,
no SC, DNF disabled: do not claim all-scenario coverage from this pilot.

There are 122 conditional forecast-dominance flags and four explicit
forecast-favors-stop explanation conflicts; these are diagnostic, not Nash or
proof of policy irrationality. All732 PIT visibility sets match the2s rule.
Public compound/pace models are not repeated in fresh lap requests, and Pi
never used optional memory. One malformed response fell back; no paid retries.

Next: discuss public static-model retention, bounded plan progress/history and
JSON enforcement. No changes to the Pi controller/prompt were made by this
audit. Decide seeds and common-opponent experiment design only after reviewing
findings and any agreed fixes; then obtain fresh permission before paid calls.
No final seed count chosen. Source seed0 remains development evidence if fixed.
466 regression tests passed; see `reports/phase7_7_regression_tests.log`.
See `reports/phase7_7/summary.md`, `analysis.json` and `completion.json`.


## Previous: Phase 7.6 live pilot completed

The authorized GPT-6-luna Pi/game/fixed pilot completed 12 races × 61 laps,
seed 0, six grid rotations with payoff assistance off/on. 1,476 live calls,
26.4 minutes, **$0.3193875** recorded token charges. No unresolved reservations,
no retries; neither the $2 notification nor $4 stop threshold was reached.
All action/response replays and matched race-control checks passed. 455 tests
pass in `pi_agent`. No packages installed or environment files changed.

Game theory won all races, fixed was second, Pi third. Pi mean gap was
124.922 s without payoff tables and 81.470 s with them. One malformed JSON
response used fallback. Optional memory was never updated. See
`reports/phase7_6_live/summary.md`, `completion.json`, `budget.json`, and
`reports/phase7_6_live_regression_tests.log`. Saved controller kind `pi_fake`
is legacy: actual provider metadata is `backend: live`.

No paid work remains running. Budget status is COMPLETE. This authorization
covered this one pilot only. More seeds, all-Pi and other live lineups require
new permission and estimates. Do not rerun the paid entry point automatically.
All project work remains in this folder; use `pi_agent` Python with `-B` and
never install or alter shared environments without permission.

Next 7.7: review early repeat stops, long Soft stints, JSON compliance, memory
use and retention of public static model parameters in fresh lap contexts.
Compound models/race parameters are currently sent at START, not repeated at
PACE/PIT. Treat pilot results as pipeline behavior, not isolated reasoning
ability. No prompts or settings were tuned during the live experiment.

## Latest: Phase 7.6 free comparison pipeline complete

The installed Pi SDK fake-provider matrix completed 114 races / 1,069 laps
(107 × 6 laps, seven × 61 laps), with zero network/API calls and $0 charges.
All 447 tests pass in `pi_agent`; action and recorded-response replays pass.
See `reports/phase7_6/summary.md`, `completion.json`, and the roadmap section 7.6.
This verifies integration, not actual model racing performance.

Proposed live pilot is NOT approved: 12 × 61-lap Pi/game/fixed races, six grid
rotations with payoff assistance off/on, seed 0, at most 1,476 calls. Estimated
$0.38–$0.81; proposed ceiling $2. Live dispatch remains disabled. Implement and
verify token-aware spending guards, recheck pricing, then obtain fresh explicit
permission before any paid task. No installation or environment edits authorized.


## Latest: Phase 7.5 optional unsolved payoff assistance

`full_race/agent_payoffs.py` builds team-scoped tables using public state
estimation and `JointActionEvaluator`, without any response-tree/equilibrium
selection. `AgentConfig(...,payoff_assistance=True)` requires planning+memory,
uses `pi-agent-v4` (`schemas/pi_agent_v4.json`), and preserves earlier versions.
No START table. PACE varies own enabled modes; PIT fixes committed own mode and
conditions only on visible pit commitments. All rival current paces are assumed
Normal. Own wear is exact; rival wear/inventory derive only from public age and
observed compounds. No private opponent plans/actions/physics or future draws.

Rows use compact compound/mode labels and expected position/time vectors in
active public field order, action-based sorting, 6/3 decimal precision and an
explicit legal-finish flag. Infeasible terminal continuations remain as null
rows. Per-car action menus + Cartesian product validation enforce coverage.
No recommendations, best-response path, highlighted winner or Nash result.
Forecast limitations are explicit: current full dynamics, limited next-lap
interaction correction, independent optimized tails; not full future battles.

Controller logs `payoff_info` sizes/status/counts and the computed `payoff_table`
separately from the request actually sent. Table or request budget overflow
omits the whole table and proceeds with an agent action-only request; no row
trimming or forced planner action solely because a table was too large. Default
table/request budgets 12k/16k bytes; SDK protocol bound increased to 65,536 bytes
and direct transport input capped at 60k. Smoke uses explicit 24k/32k limits.
Paid backend stays disabled; larger inputs require a new estimate + user permit.

`python -B -m full_race.agent_payoff_smoke` in `pi_agent` writes
`reports/phase7_5/`: assisted/unassisted/tiny-budget SDK fake-provider runs, each
six laps/three teams/39 decisions with legal finish and exact/fresh-controller
replay. Assisted sends 36 lap tables, control none, budget case omits 36 without
action fallback. Saved table/memory audits pass. Tests cover numerical agreement,
full combinations, public-only rivals, seed/schedule independence, fixed own
pace, visible filters, request-budget omission and terminal-infeasible rows.
No real model benefit claim, no paid/API/network work or environment installs.
Next: 7.6 comparison design, keeping matchup labels and assistance controls clear.
All 441 tests pass in `pi_agent`; `reports/phase7_5/completion.json` and
`reports/phase7_5_regression_tests.log` record completion. Actual assisted maximum
request/table sizes are 14,246/9,465 bytes (control max 4,974). Future paid
estimates require actual token accounting and fresh user permission.

## Latest: Phase 7.4 bounded private strategy memory (2026-11-29)

`full_race/agent_memory.py` validates owner-bound replacement notes (intention,
uncertainties, lessons, reconsideration conditions; 1,536-byte total limit).
Enable with `AgentConfig(pre_race_planning=True,memory_enabled=True)`; v3 schema
at `schemas/pi_agent_v3.json`; v1/v2 remain compatible. Optional memory updates
share existing START/PACE/PIT responses, so no extra calls/compaction. Host keeps
only the current memory snapshot in model context plus two recent own actions;
full raw histories and memory transitions remain local for research/replay.

`OfflineAgentController` stores defensive copies, makes accepted PACE memory
available at PIT, and logs before/proposal/after/revision/status/error. Invalid
memory in a parseable bounded response retains a legal action and old notes.
Bad actions/responses or timeout use legal fallback and retain memory. Omitted
or null updates retain it. Only main-thread validated responses can commit;
late responses cannot. Race start clears memory/revisions. Identity/profile,
plans and environment facts are separate and cannot be updated by notes.

`python -B -m full_race.agent_memory_smoke` using `pi_agent` runs actual Pi SDK
fake-provider six-lap cases (39 decisions each). Normal: 39 accepted updates,
no fallback. Faults: 34 accepted, two rejected memories, three action fallbacks.
Legal finishes, exact actions/fresh-controller replay and reloaded transition
audits pass. Max observed memory 205 bytes. Evidence: `reports/phase7_4/` and
`reports/phase7_4_regression_tests.log`. All 433 tests pass, including owner
canaries, fact overwrite rejection, reset, omitted updates and a 100-decision
bounded-history check. Zero network/API requests, $0 usage, no environment edits.

Output allowance is START 1,024 and memory-enabled lap 768 (rather than prior
256); future live estimates must include both limits and new context sizes.
Paid backend remains disabled; user requires fresh cost/limit estimate and
explicit permission before each paid task. Next: 7.5 optional unsolved payoff
tables and live decision wiring only when separately authorized. No live-model
memory-quality claim follows from this offline mock.

## Latest: Phase 7.3 private pre-race plans and fictional profiles

Implemented `full_race/agent_planning.py` and `agent_planning_smoke.py`.
`AgentConfig(pre_race_planning=True,profile=...)` enables optional v2 requests;
v1 neutral mocks and SDK tests remain supported. Profiles: redbull assertive,
mercedes measured, ferrari flexible/creative, neutral control, same objective
and rules. They are fictional preferences, never forced actions or poor calls.

START v2 returns a set ID plus owner-bound private plan: physical set sequence,
ordered pit windows, pace approach and SC/VSC/traffic contingencies. Validate
shape, identity, inventory/reuse, compound/stop rules, bounds/order and legal
finish existence via transitions (not optimality). Start+plan fallback is atomic
and uses a legal nominal planner plan. Validated plan is private, defensively
copied into only its owner's subsequent prompts, and advisory. Later decisions
can revise it; no forced pit execution. Profile and environment facts remain
host-controlled. START output cap is 1,024; lap defaults remain 256, so account
for separate caps in any future paid-run estimate. Live backend stays disabled.

Evidence: `schemas/pi_agent_v2.json`, `reports/phase7_3/` (valid/invalid-plan
private plans and decisions, smoke report). Real Pi SDK/fake provider, no user
credentials/network/API cost. Each six-lap three-team case has 39 decisions;
zero fallbacks for valid case, one for invalid plan; legal finishes, exact action
and fresh-controller replay. No live model/personality performance claim.
Phase 7.4 adds validated compact strategy memory; payoff assistance stays 7.5.
All 424 regression tests pass in `pi_agent`; completion evidence is
`reports/phase7_3/completion.json` and `reports/phase7_3_regression_tests.log`.

## Latest: Phase 7.2 offline Pi SDK bridge and versioned contract

`agent_contract.py` now defines strict `pi-agent-v1` START/PACE/PIT envelopes,
observation allowlists, identity/stage/visibility validation, and machine-readable
schemas at `schemas/pi_agent_v1.json`. Pre-race public physics/control beliefs
are included without execution seeds or schedules. Future personality, plan,
compact memory and payoff fields are reserved/null (not implemented yet).

`full_race/pi_transport.py` runs one bounded JSONL Node worker per team;
`scripts/pi_agent_bridge.mjs` uses the actual installed Pi SDK but a fake provider
only. Real credentials are not loaded, network connections are blocked, tools
and discovery disabled, fresh in-memory SDK context per call, one provider turn,
bounded output, no retries/compaction. Python kills a stalled worker and permits
safe restart, validates request/response identity and rejects cross-team reuse.
`agent_budget.py` builds hashed run-specific spending previews. Live dispatch
remains unconditionally disabled; a preview/flag/model output cannot authorize
spending. User requires a fresh estimate and explicit permission per paid task.

Run `python -B -m full_race.pi_bridge_smoke` using `pi_agent`. Evidence under
`reports/phase7_2`: schemas/examples, valid/fault decisions, SDK-call metadata,
unapproved example manifest and smoke report. Both six-lap three-team cases
finish legally, action-replay exactly and reproduce with fresh controllers;
valid case has no fallbacks, injected malformed/illegal/timeout case has three.
No paid calls or environment/package modifications. This proves offline SDK
wiring, not real Luna racing behavior. Next is Phase 7.3 pre-race planning and
fictional competent profiles, followed by compact memory and payoff assistance.
All 417 tests passed in `pi_agent`; final completion evidence is
`reports/phase7_2/completion.json` and `reports/phase7_2_regression_tests.log`.

## Latest: Phase 7.1 offline foundation

Implemented `full_race/agent_contract.py` (strict JSON, limits, no-I/O mock),
`agent_controller.py` (scoped views, per-team recent actions, private pace and
2-second visible-pit stages, bounded calls/bytes/deadlines, no retries, legal
race-control planner fallback), and `agent_smoke.py` (three neutral mock teams).
No live Pi race adapter exists. Paid/unknown transports are refused before
dispatch, with a logged legal fallback. Transport input is an immutable JSON
string, never a reference to the environment or another team's controller.
Legally finishable actions are advertised without recommended actions/payoffs.

Run only offline in `pi_agent`: `python -B -m full_race.agent_smoke` and
`python -B -m unittest discover -s tests`. Existing Pi SDK can also be checked
with environment Node running `scripts/pi_preflight.mjs` WITHOUT `--live`.
The smoke passes normal and malformed/illegal/timeout fault cases: six laps,
39 decisions each, 0 and 3 fallbacks respectively, legal finishes, exact action
replay and deterministic fresh-controller replay. Socket connections are
blocked/asserted zero. Evidence is under `reports/phase7_1/`; full regression
log is `reports/phase7_1_regression_tests.log`. No new packages or environment
files were installed/modified, and no paid calls were made for Phase 7.1.
All 409 regression tests pass in `pi_agent`; completion record:
`reports/phase7_1/completion.json`. Next is Phase 7.2, finalizing the contract
and a future Pi transport behind explicit user-approved live spending.

User explicitly requires a new cost/call/limit estimate and their permission
before EVERY future paid task. Prior live preflight approval does not carry
forward. Do not run `scripts/pi_preflight.mjs --live` without fresh permission.

Discussion scheduled in roadmap: 7.3 fictional competent profiles (Red Bull
assertive, Mercedes measured, Ferrari flexible/creative); 7.4 persistent logical
team identities with host-managed compact private memory and fresh bounded
model context each call; 7.5 optional own-observation-derived joint payoff tables
without recommendations/equilibria/best-response paths, respecting private pace
and pit visibility; 7.6 neutral-personality and with/without-payoff controls,
rotations, current baseline-adaptive and original-game comparisons. These are
future features, not claimed as implemented by the neutral offline mock.

## Pi readiness check (2026-11-25)

User authorized checking the existing `pi_agent` environment and one low-cost
gpt-6-luna API test. Environment has Python 3.11.18, Node 26.13.1 and
@earendil-works/pi-coding-agent 1.6.0. All 400 simulator tests pass there.
Credentials are saved as an OpenAI API key, not a ChatGPT OAuth login; key was
verified by exactly one successful Luna completion. Do not print credentials.
Global Pi settings remain gpt-6.2-sol; preflight selects gpt-6-luna explicitly.
No installations, environment edits or global Pi changes were made.

`scripts/pi_preflight.mjs` uses the installed SDK by absolute environment path,
in-memory credentials/catalog/settings/sessions, custom resource loader with
no project context, tools or extensions. Default mode is offline (zero HTTP).
`--live` allows one HTTP Responses request, 128 output-token cap, no reasoning,
retries or compaction, 15-second provider timeout/20-second abort. Live test
used 71 input/17 output tokens, estimated $0.0000156 at current rates. Three
sessions have separate agents/memory; the two unprompted sessions stayed empty.
Evidence: `reports/pi_preflight/checklist.json`, `offline_sessions.json`,
`live_smoke_test.json`; compatibility log: `reports/pi_agent_compatibility_tests.log`.

Not a completed simulator agent adapter: observation filtering, strict action
schemas, legality, adversarial isolation, fallback and race call/token budgets
remain Phase 7.2+ work. Use explicit project model settings rather than changing
global Pi. The previous proposal budget assumes one combined lap call; current
two-stage pace/pit protocol needs 369 calls per three-agent 61-lap race including
3 pre-race calls. At 1,000 input/150 output tokens per call, list-price example
is ~$0.0646/race, before added history/reasoning/retries/tools. No further paid
race runs were performed or authorized by this preflight request.

## Latest change: 2-second pit visibility default

Completed both 72-race reruns (144 new races). Their average-position tables
are identical to the corresponding 1-second runs. Paired audit confirms only
the threshold differs in configuration; all starting choices and control
timelines match, and zero executed car-lap actions changed in either matchup.
The threshold changes the information rule, but did not change actual choices
for these sampled seeds. Both new batches passed reload/audit/action replay.

The default reaction threshold is now 2 seconds in `FullRaceConfig` and the
game-team example helpers. Pairwise visibility remains hidden below threshold
and visible at/above it; simultaneous private pace is unchanged. Prior sections
describing the 1-second rule and archived race evidence refer to the old
configuration. The rotation CLI supports `--reaction-time` overrides (including
1 and 3 seconds). 400 regression tests pass, including exact 2/3-second
boundary tests and hidden-information tests.

Matched 2-second reruns use seeds 0–11, six rotations, stochastic-only control,
61 laps, in `reports/baseline_adaptive_reaction_2s` and
`reports/game_reaction_2s`. Old 1-second evidence is retained separately.
`full_race/reaction_comparison.py` audits configuration differences, starting
choices and control timelines against the archived 1-second runs, and writes
`reports/reaction_comparison/summary.md` and `paired_audit.json`.

## Baseline-adaptive controller follow-up

Completed fair 72-race seed 0–11 stochastic-only six-rotation run. Results at
`reports/baseline_adaptive_seeds_0_11/summary.md`: baseline-adaptive overall mean
position 1.736 versus fixed 2.167 and reactive 2.097. Its grid P1/P2/P3 means
are 1.375/1.750/2.083. Follow-reference 4208/4392 laps (95.8%), deviations
184 (2.56/race, range 0–7); differs from original fixed on 710 laps. All saved
races passed reload/audit/action replay and matched race-control timelines;
final strict adaptation log/gate audits also passed. Readable per-lap traces
show PACE costs separately from PIT costs conditional on committed pace.
`adaptation_totals.json` saves counts; `adaptation_decisions.json` saves full
stage evidence. A six-rotation seed-0 pilot is saved separately too.

`full_race/baseline_adaptive.py` adds a separate `baseline` strategy; the existing
`game` strategy is preserved. Starts on fastest nominal fixed plan. Its fallback
uses that plan's actual remaining actions from current own state, under the
same public race-control beliefs and joint current physics used by deviations.
Reference continuations use a constrained `RaceControlContinuationSolver`
subclass (new overridable `candidate_actions` hook), plus scheduled GREEN tail.
Deviation candidates use existing game responses and optimized continuations.
Gate requires >0.05 expected-position gain, or >0.5 seconds when positions tie.
After an executed pace/pit deviation the next observed actual state is used to
rebuild a legal deterministic remaining reference schedule. It does not blindly
execute the original pit stop again. Normal opponent-pace belief and limited
future interaction forecasts remain.

Batch evidence now includes `adaptation_histories`; audits check the gate,
two stage records per active lap, and executed PIT-stage action agreement.
Logs distinguish following the rolling reference from matching the original
fixed schedule. Reproduce the full fair test with research Python:
`-B -m full_race.rotated_starting_examples --baseline --stochastic-only --seeds
12 --output reports/baseline_adaptive_seeds_0_11`. It saves per-race Markdown
decision tables, all stage payoffs/visibility assumptions in
`adaptation_decisions.json`, and aggregate follow/deviation counts.

Reaction rule verified unchanged: gap <1 second hides a prior current-lap pit
commitment; >=1 second reveals it (configurable threshold, timing tolerance).
Visibility is pairwise, not transitive grouping. All pace choices are private
and simultaneous. Hidden pit commitments use beliefs, not private actual
choices; this is not a simultaneous Nash solver for close-car subgames.
398 regression tests plus 10 final focused tests passed.

## Latest follow-up: starting strategies (2026-11-23)

Latest result supersedes the small-demo ranking: stochastic-only seeds 0–11,
all six rotations, current starting policies, unchanged tyre parameters,
72 full 61-lap races. Game mean position 2.153, fixed 1.931, reactive 1.917.
Grid P1/P2/P3 means are game 2.208/2.000/2.250; fixed 1.625/2.000/2.167;
reactive 1.708/1.875/2.167. Each cell has 24 observations from 12 seed groups.
All saved evidence passed reload/audit/action replay and matched event timeline
checks. Output: `reports/starting_strategy_seeds_0_11/summary.md`. Run with
`full_race.rotated_starting_examples --stochastic-only --seeds 12 --output
reports/starting_strategy_seeds_0_11` using research Python. Random SC/VSC
remain enabled, with no scripted schedules. The CLI now supports output and
seed-count options in addition to the original seeds 42/43 two-scenario run.

After the initial unrotated demonstrations, ran 24 full-distance mixed races
with all six strategy/grid permutations, seeds 42/43, stochastic and scripted
multiple-event scenarios. Reproduce with `full_race/rotated_starting_examples.py`.
Results: `reports/rotated_starting_strategy/summary.md`; eight observations per
strategy/grid cell. Combined mean P1/P2/P3 results: game 1.125/1.125/1.250,
fixed 2.000/2.250/2.750, reactive 2.250/2.500/2.750. All 24 saved races
passed reload/audit/action replay, with matching race-control timelines per
seed across rotations. Only two seed groups per scenario: exploratory results.

Game teams now solve a simultaneous 27-profile starting-tyre game from public
grid data provided in pre-race observations. Fixed batch teams retain fastest
nominal starts. Reactive teams uniformly sample nominal starts within 2 seconds
of fastest (configurable), then rebuild pit windows for that plan. Their random
stream is derived by identity under `controller/reactive_start/{car_id}` and
stored with eligibility/threshold/seed metadata in batch evidence. Starting
decisions are still collected atomically without revealing other selections.

Implementation: `full_race/starting_game.py`; examples:
`full_race/starting_strategy_examples.py`; output:
`reports/starting_strategy/summary.md`. Starting-game rows and pure equilibrium
checks are saved per game car. No pure equilibrium uses an explicitly labeled
minimum-maximum-regret fallback, not a mixed-equilibrium solver. Public
lexicographic tie selection among pure equilibria is a modeling convention.
Payoffs use nominal strategic rivals, Normal opening pace, one joint opening
lap plus existing continuation, without knowing opponent controller types.
Original tyre parameters are unchanged: current full-distance examples still
select Hard for all game teams. Eight 61-lap mixed/all-game runs (seeds 42/43,
stochastic/multiple scripted events) passed audits and action replay. Earlier
Phase 6.6 evidence intentionally remains unchanged.

The opt-in `full_race/joint_payoff_report.py` added previously exposes all joint
pit/tyre rows, public-belief response nodes, visible commitments and selected
paths. Its reports predate the new starting policy unless regenerated.

Use this file when continuing the project in a new Codex/chat session. Start
the new session from the repository root and ask it to read this file,
`README.md`, and the relevant section of `NEXT_STEPS.md` before editing.

## Quick continuation prompt

Copy this into the new chat:

> Continue the F1 pit strategy simulator in this repository. First read
> `CONTINUATION_HANDOFF.md`, `README.md`, and `NEXT_STEPS.md`. Inspect the git
> status and existing tests before changing anything. Phases 1–4 are complete,
> Phases 1–6 are implemented and validated for the declared model; next is Phase 7.2.
> Preserve the modeling decisions and information boundaries documented in
> those files. Propose Phase 7.2 before implementing it unless I explicitly ask
> you to implement it.

## Repository and current Git state

- Repository: `https://github.com/Yu-Shin-Huang/f1-pit-strategy-simulator.git`
- Branch: `main`
- Phases 5.1 and 5.2, laptop setup, and this handoff were committed in
  `f2f6a55 Complete phase 5.2 dirty-air interactions and laptop setup`.
  The user confirmed pushing that commit to GitHub.
- Phases 5.4--5.8 were pushed in commit `2e1f7fe`; Phases 5.9--5.10 were pushed in `d132360`; the defender-friendly adjustment
  and Phases 5.11--5.12 are local.
  Phase 6.1 is the next planned task; preserve pending implementation files.
- Run `git status --short` when resuming and preserve any newer local changes.

## Setup on the new laptop

The project requires Python 3.10 or newer and currently uses only the Python
standard library.

```bash
git clone https://github.com/Yu-Shin-Huang/f1-pit-strategy-simulator.git
cd f1-pit-strategy-simulator
python3 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m unittest discover -s tests
```

Run commands from the repository root because the code intentionally imports
both the top-level tactical model and the `full_race` package.

Optional: a TeX distribution containing `pdflatex` is needed only to compile
`COURSE_PROJECT_PROPOSAL.tex`; it is not a Python dependency.

### Verified environment on the new laptop

- Use the existing Conda environment `research`; no additional venv is needed.
- Interpreter: `/Users/emilysmart/miniforge3/envs/research/bin/python`
- Verified Python version: **3.11.18**, compatible with this project's Python
  3.10+ requirement.
- `requirements.txt` contains no third-party dependencies, so no package
  installation or version changes were needed. `pip check` passed.
- All **232 tests passed** using this interpreter.

From the repository root:

```bash
conda activate research
python -m unittest discover -s tests
```

For IDE runs, select the interpreter path above. Commands can also use that
absolute path directly when the environment is not activated.

## Project objective

The course project is evolving into a multi-agent Formula 1 race simulator.
Each team will eventually be an independent AI agent. Before the race, teams
create a base strategy; during the race, they receive only permitted public
and private observations and revise decisions lap by lap. The environment owns
physics, classification, race control, stochastic events, and later traffic
and overtaking. Non-LLM baseline controllers and game-theory logic are built
first; AI agents are intentionally deferred until the environment is stable.

## Current architecture

- Top-level `models.py`, `physics.py`, `solver.py`, `scenarios.py`, `main.py`:
  original two-car final-stint tactical simulator.
- `full_race/models.py`: immutable full-race configuration, tires, pace modes,
  race-control states, strategy state, and legal actions.
- `full_race/physics.py` and `full_race/transitions.py`: authoritative lap
  timing and state transitions.
- `full_race/solver.py`, `optimizer.py`, and `plan.py`: Bellman dynamic
  programming, starting-tire optimization, plan recovery, and strategy-family
  alternatives.
- `full_race/environment.py`: authoritative single-car execution.
- `full_race/multi_car_environment.py`: synchronized three-car environment,
  public classification, filtered team observations, and race-control gap
  transformations.
- `full_race/controllers.py`: fixed, reactive, sequential strategic, and
  race-control adaptive controllers plus the common controller contract.
- `full_race/race_control.py`: scripted and seeded-Markov GREEN/VSC/SC
  lifecycle.
- `full_race/race_control_strategy.py`: independent car-versus-nature
  continuation solver under active race control.
- `full_race/race_control_validation.py`: executable 50-lap Phase 4 gate.
- `NEXT_STEPS.md`: authoritative phased roadmap and completion record.
- `README.md`: high-level model structure and assumptions.
- `COURSE_PROJECT_PROPOSAL.tex`: course proposal, including attribution to
  Codex and distinction from cited prior work.

## Completed work

### Phase 1 — Full-race pre-race planner

Complete. Includes tire inventory, compound-specific pace/degradation/warm-up,
simple shared fuel effect, lap physics, legal pit transitions, Bellman
recursion, starting-tire comparison, plan recovery, K-best/family strategies,
pit windows, and exhaustive small-race verification.

### Phase 2 — Deterministic environment

Complete. The Bellman plan can execute lap by lap in the authoritative
environment. It includes effective tire wear separate from physical tire age,
driver pace modes, alternate strategy families, plan checking, and phase
completion validation.

### Phase 3 — Three-car controller framework

Complete. Three cars receive filtered observations and act through the same
controller interface. Public information includes classification, gaps,
compound, stint age, stops, and opponent last-lap time. Pit commitments are
sequential subject to a configurable reaction time. Decision evaluation stores
expected position and time lexicographically where the strategic controller
uses them. This is still an early strategic layer, not the final full game.

### Phase 4 — Race control

Complete and pushed. Includes GREEN/VSC/SAFETY_CAR, scripted and seeded-Markov
events, reduced wear and pit loss, Safety Car gap compression, final queue,
restart state, and independent continuation replanning. Run:

```bash
python -m full_race --validate-phase-4
```

The gate runs five deterministic 50-lap scenarios plus three seeded Markov
replays. The green base plan is Hard -> Soft -> Medium with stops on laps 20
and 33. The full suite had 230 tests after Phase 4.

Important limitation: `RaceControlAdaptiveController` strictly minimizes its
own expected remaining time. In the early Safety Car validation it waits until
the announced final SC lap because it does not predict rivals pitting and the
track-position loss from a compressed field. Do not add an arbitrary cover
heuristic. Rival response and position protection must be derived in the later
game-theory layer.

### Phase 5.1 — Track interaction parameters

Implemented locally and tested, but not yet committed/pushed at the time this
file was written. It adds immutable public `TrackInteractionParameters` to
`FullRaceConfig`, exposes the same profile to every team before the race, and
provides disabled, balanced, attacker-friendly, and defender-friendly
profiles. The disabled default preserves all earlier behavior.

The balanced synthetic profile currently defines:

- following threshold: 2.0 seconds;
- automatic close-range threshold: 0.5 seconds (revised in Phase 5.3);
- maximum aggregate whole-lap dirty-air loss: 0.30 seconds;
- maximum dirty-air effective-wear increase: 10%;
- attack gain: 0.25 seconds;
- failed-attack loss: 0.10 seconds;
- minimum failed-pass gap: 0.15 seconds;
- normalized circuit difficulty, defending advantage, and passing opportunity;
- representative overtake point and pass-exit gap for later phases.

Phase 5.1 only defines, validates, and publishes these values. It must not yet
change lap time, wear, gaps, or positions. After Phase 5.1, the complete suite
has 232 passing tests.

## Phase 5.2 — Complete locally

Implemented with user approval. `full_race/interactions.py` calculates immutable
`FollowingEffect` records from the start-of-lap adjacent car and gap. Strength
is `max(0, 1 - gap / following_threshold)` on GREEN only. The shared transition
adds the temporary loss to `LapTimeBreakdown.dirty_air_loss` and scales the
mode's wear increment, rounding the total once with Python `round` (ties to
even). Lap records retain the effect, including the starting context for
enabled profiles with zero effect. Disabled profiles retain neutral records.
Single-car execution and pre-race planning remain clean-air calculations.

Pit laps use whole-lap starting-gap exposure; extra wear belongs to the outgoing
tire, while replacement tire age and wear reset normally. Physical age still
advances by one on stay-out laps. Terminal consistency permits the configured
maximum dirty-air wear. All 241 tests pass under the research interpreter.

No new passing or ordering logic was added: existing timing crossovers still
change classification until the later pass model replaces that behavior.

## Phase 5.3 — Complete locally

User chose to remove the proposed separate Attack mode. The environment now
applies an automatic synthetic close-range benefit on GREEN, using only the
starting gap to the adjacent car ahead. Existing `attack_threshold_seconds`
now defaults to 0.5 seconds; `attack_time_gain` remains the maximum gain.
Strength is `max(0, 1 - gap / threshold)`. The gain is subtracted alongside
dirty-air loss, with no additional wear cost or new team action. Both strength
and gain are logged in `FollowingEffect`; `LapTimeBreakdown` records the gain.
Whole-lap exposure applies on pit laps too. Disabled profiles, leaders, VSC,
and Safety Car receive zero benefit. Future traffic/wear prediction is deferred;
existing pace and accumulated-wear mechanics remain. All 245 tests pass.

## Phase 5.4 — Complete locally

Background cars are abstract probability events, distinct from the three
explicitly simulated competitors. `BackgroundTrafficParameters` defaults to
disabled; enabled synthetic defaults are 30% probability and a 0.8-second
conditional delay. Use a separate configurable traffic seed. Every team sees
`shared.pit_traffic_forecast` (also `own.public.pit_traffic_forecast`). The
forecast is conditional on pitting on the current GREEN lap and the out-lap
also being GREEN. It is neutral on controlled and final laps.

Legal GREEN stops sample independent events after joint-action validation,
in stable car-ID order. Events apply once on the following GREEN lap; a
controlled out-lap cancels them. They add time, not wear. Background delay
adds to explicit dirty-air loss; proximity gain remains subtracted. Teams
see pending forecast probabilities only and their own experienced delay after
the lap; hidden draws are confined to authoritative event logs. Both single-
and multi-car environments support reset/replay and out-lap execution.

The sequential game controller projects rejoin order/gaps for each leaf and
adds one next-lap explicit traffic-time adjustment, including stay-out options.
It branches on background events (including current pending risk), weights
positions separately from times, and logs branch projections. The clean-air
continuation already includes warm-up. Future traffic wear and later-stop
traffic forecasting are deferred. GREEN continuation is an explicit forecast
assumption; private race-control schedules remain hidden. Other baseline
controllers do not newly optimize background risk. All 262 tests pass.

## Phase 5.5 — Complete locally

`full_race/passing.py` implements eligibility, an inspectable synthetic score,
a numerically stable logistic probability, and deterministic/seeded branch
selection. `FullRaceConfig.passing` defaults to `PassingParameters()` (DISABLED).
Enable DETERMINISTIC or STOCHASTIC explicitly. Eligible cars are adjacent in
the starting classification, within the 0.5-second default threshold, on GREEN,
with enabled interactions and neither pitting. Zero passing opportunity also
excludes attempts. Ineligible pairs consume no random draws.

Driver ratings remain equal; the three track factors are collapsed into one
mean difficulty. The score is relative clean-air lap time plus the follower's
proximity gain minus its dirty-air loss minus weighted difficulty. Clean-air
timing already includes tire wear, compound, warm-up, car performance, and pace.
The logistic threshold is 0, scale 0.2, and difficulty weight 0.5 seconds by
default. These values are synthetic. Deterministic selection requires score
strictly above the threshold. Stochastic mode draws from a separate seeded
passing stream. Reset and rejected-action behavior are reproducible.

`MultiCarLapResult.passing_outcomes` retains eligibility, exclusion reason,
pair, gap, score components, probability, mode/seed, draw, and selected branch.
These are authoritative diagnostics, not team observations. Crucially,
`applied_to_classification` was false in 5.5; 5.6 now applies isolated
successful outcomes as described below. Existing timing crossovers can disagree with these diagnostics
until 5.6--5.8 implement physical branch resolution. No new actions or wear
costs are added. The payoff controller's passing integration remains in 5.11.
All 278 tests pass, including 16 focused passing tests.

## Phase 5.6 — Complete locally

`full_race/successful_pass.py` applies isolated successes with proportional
pre/post-pass timing and dirty-air wear. The later pre-pass arrival anchors
pass completion, the former leader exits behind by `pass_exit_gap_seconds`,
and post-pass timing determines the finishing gap. Timing synchronization
and any 0.01-second minimum successful-gap clamp are logged in
`LapTimeBreakdown.passing_timing_adjustment`. Cumulative times, lap records,
wear, and classification remain consistent; age advances once and total wear
is rounded once. Background delay is prorated and charged once.

The snapshot `following_effect` is retained for inspection; actual segment
following effects and timing are in `PassingOutcome.successful_timing`.
Applied successes set `applied_to_classification=True`. Set
`PassingParameters.apply_successful_passes=False` for 5.5 diagnostic-only
comparison. Passing remains DISABLED by default.

Only one eligible pair with a distant third car and no projected third-car
order conflict is applied. Multiple eligible pairs or third-car following
are deferred with explicit reasons until 5.8. Isolated No Pass timing is now implemented in 5.7. There is no cooldown: next-lap counterattacks are eligible normally.
The score and random draw select a branch, never the finishing gap. Future
payoff integration remains in 5.11.

Run `python -m full_race.passing_examples`: with seed 4 and a 0.20-second
clean-air advantage, passing at 50%, 60%, and 90% gives measured finishing gaps
0.360, 0.328, and 0.232 seconds. A next-lap Push-versus-Conserve response in
the 90% example successfully counterpasses with a 0.237-second new gap.
All 291 tests pass, including 13 focused successful-pass tests.

## Phase 5.7 — Complete locally

`full_race/failed_pass.py` applies eligible isolated No Pass outcomes. The
follower pays the configured failed-attack loss (balanced 0.10 seconds), plus
any blocking delay required to keep the end gap at or above the existing
0.15-second failed-pass minimum. These costs are added once to
`passing_timing_adjustment`; the leader's timing and both cars' existing wear
are unchanged. Baseline traffic, proximity, tire, and pace effects are not
charged twice. There is no additional failure wear or cooldown.

`PassingOutcome.failed_timing` records projected gap, attempt loss, raw gap,
blocking delay, and final gap. Applied failures set
`applied_to_classification=True`. The 5.6 isolated-pair guards now cover both
branches; multiple eligible pairs, nearby third-car following, and third-car
order conflicts remain deferred to 5.8. `apply_failed_passes=False` disables
failure application for comparison; set both application flags false for
5.5 diagnostic-only behavior. Passing remains DISABLED by default.

Run `python -m full_race.passing_examples`. Seeded failed-pass examples turn
projected gaps 0.400, 0.060, and -0.300 seconds into final gaps 0.500, 0.160,
and 0.150 seconds. The last case includes 0.350 seconds of blocking delay.
All 302 tests pass, including 11 focused failed-pass tests.

## Phase 5.8 — Complete locally

`full_race/field_interactions.py` replaces isolated-pair deferral with front-
to-back resolution at a shared segment boundary for all non-pitting cars.
One battle per car per lap gives at most one actual battle in the three-car
field. A front battle suppresses overlapping attempts without extra draws;
a success updates adjacency before computing all post-event following effects.
Eligibility can resume normally next lap; there is no cooldown.

A resolved failed attempt now slows both participants: balanced synthetic
attacker and defending losses are each 0.10 seconds. Third Car gains through
ordinary cumulative timing, not a bonus. Successes and ineligible pairs receive
no defending loss. There is no additional battle-wear cost; following wear
uses actual pre/post exposure and rounds once. Background delay is counted once.

Projected catches without selected passes are blocked at the segment boundary
and finish. Passive queues use the 0.01-second positive separation; failed pairs
retain the 0.15-second minimum at the finish. A successful pair caught behind a
third car is delayed together where necessary. Pit transitions remain separate
and may change classification; controlled laps retain prior behavior.
`interaction_timings` logs actual segment context, total point adjustment,
point obstruction, final obstruction, and wear. Timing costs are in
`passing_timing_adjustment`; failed diagnostics also log `defending_loss`.
The projected failed gap now reflects segment/queue context and excludes the
explicit attacker-minus-defender losses; final blocking is logged separately.

`resolve_three_car_interactions=False` selects the legacy 5.6/5.7 isolated path
for comparison, including the former attacker-only failure cost. Default true
uses the new model when passing is enabled; passing remains DISABLED by default.
Full strategic integration remains assigned to 5.11. Shared segment boundaries
and fixed post-event following strength remain documented approximations.

Run `python -m full_race.field_examples`: both front participants lose 0.100
seconds while an unaffected Third Car closes from 4.000 to 3.900 seconds behind
the leader. Front and rear success examples also show changed adjacency and
no second simultaneous pass. The current passing_examples failed-gap outputs
supersede the earlier historical 5.7 table. All 316 tests pass, including 14
focused field tests and a 40-scenario field-invariant sweep.

## Phase 5.9 — Complete locally

This phase verifies and reports the probability model already implemented in
5.5; it does not add a new mapping or change physics/controller decisions.
`full_race/passing_report.py` provides:

- `validate_passing_probabilities`: audits recorded score-to-probability mapping,
  stochastic draw/branch agreement, deterministic threshold decisions, and
  excluded-pair zero probability/no draw.
- `format_passing_lap`: readable authoritative logs of score, probability, draw,
  branch, application status, exclusion, segment/battle/obstruction costs, wear,
  actual times, and finishing order/gaps. Teams do not receive extra observations.
- `verify_passing_replay`: fresh-environment replay of recorded joint actions,
  comparing every lap field exactly. Inputs are config, entrants, starting tires,
  and in-memory history. It distinguishes a verified prefix from a full race.
  It does not replay controller reasoning, mutate the original environment, or
  provide persistent/versioned JSON artifact export.

Run `python -m full_race.passing_log_examples`. Success example: score -0.120833,
P(pass)=35.339%, draw 0.236048, applied Pass, final gap 0.328 seconds. Failure
example: score +0.366667, P(pass)=86.216%, draw 0.956034, applied No Pass,
final gap 0.150 seconds. Both two-lap executions replay exactly. Suppressed
attempts consume no draw; point obstruction and final blocking are shown
separately. All 326 tests pass, including 10 focused report/replay tests.

Deterministic threshold mode is not expected-value evaluation. Pure weighted
branch evaluation is explicitly assigned to 5.11; large distributions remain
in Phase 6.

## Phase 5.10 — Complete locally

Run `python -m full_race.passing_sensitivity` to compare suggested synthetic
profiles and one-factor sweeps. The report itself does not retune parameters. A subsequent user-requested
profile adjustment targets about 20% defender-friendly baseline probability. Historical fitting remains deferred; this validates synthetic
behavior, not telemetry calibration.

The user's proposed 30--50% success rate is a provisional design reference
for eligible attempts, not a per-attempt clamp or a realism guarantee. The
explicit reference grid uses three gaps (0.10/0.25/0.40 seconds) and three
advantages (0/0.20/0.40 seconds/lap), equally weighted. Expected means are
37.4% balanced, 66.1% attacker-friendly, and 22.9% defender-friendly; their
uniform combined mean is 42.1%. These are mean probabilities, not observed
race success. Other scenario weights change the result; do not fit to this
small grid. Phase 6 will assess sampled rates, excluding ineligible and
suppressed attempts from the denominator.

Sweeps cover gap, pace advantage, difficulty, scale, passing point, and equal
battle losses. Reported caveats include the eligibility discontinuity beyond
0.5 seconds and scale moving probabilities toward 50% rather than always
raising them. Matched seeds 4/2/31 yield comparable full replay-verified
executions, with both successful and failed outcomes on every profile.
All 335 tests pass, including nine focused sensitivity tests.

## Phase 5.11 — Complete locally

`GameTheoryTeamController` now selects pace and pit actions independently for
each team, minimizing (expected finishing position, expected total race time).
Pace is a private best response to a fixed rival-pace belief (default Normal);
pit choices follow sequential visibility rules. This is not a Nash equilibrium.
Hidden earlier commitments use an independent legal DP-action belief while
still evaluating all own choices. Rival responses use public-only state and
pace estimates, never the team's exact private wear or chosen pace.

`game_evaluation.py` enumerates current passing and pending/new background
traffic branches with no random draws, reusing authoritative transition/field
physics. `field_timing.py` shares ordering/SC compression with execution.
Positions are weighted across branches separately from time. Current wear is
included; one next-lap traffic-time correction and clean-air/public-belief RC
continuation approximate the rest of the race. Future traffic wear and repeated
future battles remain deferred. Finish-position estimates do not integrate
all future race-control outcome distributions.

Own wear/performance are exact, rivals use public stint-based Normal wear,
visible compound history, and neutral performance estimates. No private future
schedule or environment RNG is consulted. Public-policy estimates conceal own
private pace/wear from modeled rivals as well. Pure solver caches are separate
from race execution. `payoff_history` logs both stages, candidate costs,
responses/chance branches, observations/estimates, and the selected minimum.

Run `python -m full_race.game_team_examples`: three independently instantiated
teams complete an eight-lap race with all pace modes, background traffic,
passing, and a VSC. All pit on lap 4; final gaps are 1.333 and 2.219 seconds.
`python -m full_race --three-car-game` now uses the new controller and also
completes the existing default 61-lap case (Normal-only, interactions disabled).
The legacy Phase 3 controller remains for historical baseline validation.
All 349 tests pass, including 14 focused strategic validation tests.

Defender-friendly follow-up: maximum dirty-air loss is now 0.245 seconds,
producing about 19.9% P(pass) in the 0.25-second/0.20-second-advantage baseline.
Reference-grid expected rates are now 37.4%, 66.1%, and 22.9% (42.1% combined),
not the original defender-friendly numbers. This is synthetic design tuning.

## Phase 5.12 — Completion gate implemented locally

Run `python -m full_race --validate-phase-5` (or
`python -m full_race.phase_five_validation`). Seven full team races cover
GREEN, VSC, Safety Car, partial/full commitment visibility, defender-friendly
track, Push/Conserve tradeoffs, and the default 61-lap regression. First runs
total 97 laps and 582 team decision stages. Each is repeated with fresh teams
and exactly compared, and recorded actions are separately replay-verified.

The gate audits independent team instances, legal finishes/actions, every
pace/pit table and selected minimum (expected position, expected total time),
branch probability and weighted-payoff arithmetic, exact own wear/public rival
beliefs, commitment visibility/hidden assumptions, chosen versus executed
actions, lap/time/classification/gap consistency, and battle participation.
Five physics probes cover front/rear success, failed battles slowing both cars,
Third Car's natural gain, overlap suppression, outside-range catching, and
track-profile directionality. The formatter prints evidence counts, paces,
final order/gaps, and replay results. Failures raise PhaseFiveValidationError.
The objective has not changed to gap minimization.

All 355 tests pass, including six gate tests with deliberate corrupted evidence.
This is a deterministic completion gate, not a Monte Carlo performance study
or a Nash-equilibrium/calibration claim. Phase 6.1 is the next task.

## Phase 6.6 completed for declared model; next task Phase 7.2

Full evaluator: `python -B -m full_race.phase_six_evaluation`. Saved reports in
`reports/phase6_6/summary.md`, `gate.json`, invariant matrix, per-scenario tagged
JSON/gzip full race evidence and all-lap Markdown. `python -B
verify_phase_six_evidence.py` reloads, independently audits physics/wear/payoffs,
recomputes statistics and exactly replays every saved race. `evaluation_summary`
finalizes saved audit requirements and chooses a sample with successful passes.

Completed158 saved61-lap races (9638laps): feasibility1 + ten scripted groups
x6assignments + stochastic12seedsx6 + robustness4seedsx6 + counterfactual1.
No failures/audit errors. All391tests passed plus12matrix rows. Stochastic actual
coverage:54VSCstarts30SCstarts768attempts104passes664failures4478dirtyaircar-laps.
Robustness has12retirements, no later decisions; all pace modes exercised.
Primary outcomes: game18wins/72starts meanP2.333; fixed/reactive27wins meanP1.833.
Paired game-fixed meanpositionCI[-.25,1.167] crosses0. Negative results preserved.
Seed1car1gameP3 vs fixedreplacementP1; saved payoff traces/rivalpace mismatches
are diagnostic, not unique causal proof. Full sample race61laps is printed and
saved; summary links every artifact. No commits/push performed this task.

Important practical approximation: unrestricted full Markov forecasting timed
out before lap1 under120s budget. Exact scalar GREEN DP kernel and age-free
cost caching improve speed; equivalence tests compare original Bellman values.
61-lap evaluation explicitly sets config.markov_forecast_laps=1: forecast new
events one lap ahead, then exact deterministic GREEN tyre/pace/pit tail. Active
controlled periods still modeled through duration; ACTUAL full-race physics and
events/allpace remain enabled. DefaultNone retains unrestricted forecast mode.
Full-distance tyre/pit/fuel inputs come from the documented61-lap scenario;
interactions/events remain synthetic. Sample size and horizon limitations must
remain visible; do not claim equilibrium, calibration or strategy superiority.
ResearchPython only -B, no installs/env writes. Suite~767s, feasibility~3.74s,
profile11.82swithoverhead peakRSS~495MB. Full details NEXT_STEPS6.6.

## Earlier Phase 6.1–6.5 implementation history

6.5 adds `full_race.monte_carlo`: BatchExperiment/config/identity/seed/assignment
validation, fresh independent game/fixed/reactive teams, all six permutations
and optional homogeneous matchups. Equal nominal physics/risk, same best nominal
starting compound. Default eight-lap Markov race control, seeded traffic/passing,
physics uncertainty off and retirement0. Configurable robustness variations.
Immutable in-memory race records retain configs/entries/starting choices/actions,
laps/payoff histories/final samples/retirements/errors and replay evidence.
Errors are explicit, summaries use successful-run denominators, all-DNF gives
no winner. Fixed-plan strict_wear=False only in batch tolerates physical wear
differences while keeping its schedule; historical strict default unchanged.
Reactive controller ignores retired undercut rivals. Full suite384testsPASS.
Six-race pilot passed ~8–9s/race. Complete60-race demo (seeds0–9 x6assignments,
eight laps each) passed with no failures and exact replay for every race.
Eachcontroller60starts20wins; averagepositions game2.067/fixed1.967/reactive1.967;
meantimes811.427/811.339/811.339s. ZeroDNFs because primaryrisk0. Ten matched
seed groups, not60independent seeds; no statistical superiority claim. Long61-lap
runtime not established. No dependencies installed, research Python only -B.

Before 6.5, user agreed identical nominal pace AND degradation/warmup across
cars for fair comparison. `full_race.equal_car_examples` uses equal car physics,
zero/equal retirement risk, uncertainty off, and each game team receives the
same optimal nominal starting compound rather than assigned S/M/H. Shared tyre
models remain compound-specific. Grid gaps differ; later rotate controllers.
This preliminary eight-lap module remains available alongside the 6.5 runner.

6.4 adds opt-in config.physics_uncertainty with uniform race-constant factors
degradation[.95,1.05], replacementwarmup[.9,1.1], pace[-.1,.1]s/lap.
Independent physics root/identity/factor seeds; samples are private execution
metadata in car/shared results. Environments apply sampled performance to all
transitions/passing; teams retain nominal physics and observe normal wear/timing,
without sample disclosure or automated learning. No extra wear or retirement
risk modulation. Single/multi-car reset replay supported. Example42/42/43 fresh
teams and eight-lap action replay match exactly. Research interpreter only -B,
no dependencies installed. Detailed assumptions in NEXT_STEPS6.4.
All 377 tests passed, plus six uncertainty tests rechecked after adding explicit
warm-up and passing-score assertions. No changes committed or pushed this phase.

6.3 adds opt-in all-cause retirement risk on CarEntry, 2024 presets Red Bull
6/48, Mercedes4/48, Ferrari4/48 from GP Racing Stats. Per active lap probability
is 1-(1-R)**(1/race_laps), including VSC/SC. Master-derived per-car incident
streams and all draws are recorded. A resolved-lap-boundary DNF freezes the
car and stops all subsequent pace/pit requests. Remaining field physics and
GameTheoryTeamController trees exclude it; all-DNF ends early. Payoffs remain
conditional on future survival; no incident-triggered neutralization is added.
All 371 tests passed, including late-DNF replay and SC survivor checks. Example seed2
Ferrari DNF lap6:12decision stages, none on laps7–8. Details in NEXT_STEPS6.3.

6.2 adds distribution-to-survival conversion, named/provenance circuit profile
inputs, generic GREEN hazards VSC .01/SC .015 and bounded synthetic durations
VSC (.7,.3), SC (.1,.4,.35,.15). Generic escalation disabled; legacy explicit
Markov escalation remains supported. `full_race.event_examples` prints repeated
and different seed timelines and a 2,000-race lightweight check (VSC1.006%,
SC1.582% per eligible GREEN transition). Markov continuation now accounts for
future starts; scripted forecast approximation unchanged. Fixed zero-weight
infinite-cost NaNs. 362 regression tests passed plus all four distribution tests
after adding one more forecast test. Research Python only, -B, no installations.

Phase 6.1 code has now been added directly in the project: named SHA-256 master
seed derivation, environment stream wiring, result metadata, updated passing-log
validation, reproducibility tests and `full_race.seed_examples`. Validation now
passes under the research interpreter with `-B`: 359 tests, repeated seed 42
results/payoff histories identical, and all 42/42/43 eight-lap action replays
exact. Both seeds happen to produce the same final gaps. No package installation
or environment modification was attempted. All project code/helpers
must stay in this folder. The shared research environment must not be modified
without explicit permission.

Propose unified seeded evaluation infrastructure, reusing the separate passing,
background-traffic, and race-control streams, before implementation. Preserve
matched-seed comparisons for game-theory and later AI teams, logs and replay,
and information boundaries. Phase 7 adds AI agents through the same interface;
the game-theory baseline now runs independently of those future agents.

### Original Phase 5.2 design (implemented)

The agreed direction was:

1. Evaluate only the car directly ahead; no car can follow through another.
2. Apply effects only on GREEN laps and only inside the configured following
   threshold.
3. Scale the aggregate effect continuously with gap rather than switching it
   fully on at one boundary.
4. Add temporary dirty-air time loss to the following car's current lap.
5. Increase effective wear without changing physical tire age.
6. Recalculate the end-of-lap gap from actual lap times, allowing the follower
   to drop back naturally and receive a weaker effect next lap.
7. Log the starting gap, strength, time loss, and added wear for inspection.
8. Do not introduce new position resolution or sample a pass in 5.2; existing
   timing crossovers remain temporarily supported.

The discussion about overtaking goes beyond 5.2:

- A smaller gap should later increase pass probability continuously.
- Do not wait for a raw gap to become negative before allowing a pass. A
  positive gap inside attack range can trigger a passing attempt at a passing
  opportunity.
- A negative raw projected gap means the follower caught the leader; it does
  not guarantee a pass.
- Successful and failed pass branches belong to Phases 5.5–5.7.
- On a failed pass, preserve order and use at least the configured 0.15-second
  separation rather than an impossible 0.06-second gap.
- If a pass happens partway through a lap, dirty-air exposure applies only to
  the pre-pass portion; that split-lap calculation is implemented for isolated successes in Phase 5.6.

## Modeling decisions that must be preserved

- Use “First Car” and “Second Car” in explanations unless a historical
  scenario specifically requires driver names.
- Pit on lap N means the pit loss is charged to lap N; the new tire begins lap
  N+1. Classification at the start of lap N+1 includes the completed pit.
- Physical tire age is integer laps. Effective wear is the degradation input
  and can change by pace mode, race control, and later dirty air.
- Starting tires have no warm-up penalty because the formation lap warms them.
  Replacement tires use compound-specific warm-up profiles.
- Fuel is deliberately simplified: all cars carry enough fuel and receive the
  same deterministic lap-one penalty that decreases across the race.
- Start with one new set of each compound. Same-compound pit changes remain
  disallowed in the simplified version; the roadmap records future expansion.
- Pre-race Bellman planning does not predict hidden future incidents.
  Receding-horizon controllers replan only when public events occur.
- Scripted event schedules are environment-private. Teams see only the active
  public race-control state and announcements.
- Track interaction parameters are synthetic, public, and disabled by default.
  Do not describe them as calibrated telemetry.
- No overtake should be guaranteed merely because the follower is faster or
  within one second. Catching, attacking, and passing are separate processes.
- Do not mix a position-protection heuristic into a controller whose declared
  objective is independent shortest time.

## Verification commands

Run the focused Phase 5.1 tests:

```bash
python -m unittest tests.test_full_race_models \
  tests.test_full_race_controller_runner
```

Run the full suite:

```bash
python -m unittest discover -s tests
```

Run phase gates and demonstrations:

```bash
python -m full_race --validate-phase-2
python -m full_race --validate-phase-3
python -m full_race --validate-phase-4
python -m full_race --scenario singapore-2019-full-race
```

Before committing:

```bash
git diff --check
git status --short
```

Do not discard unrelated or uncommitted user work. Use targeted edits and keep
tests deterministic.
