# F1 Pit Strategy Simulator — Continuation Handoff

## Latest: Complete offline error/formatting register prepared for final report

User requested recording ALL encountered errors including formatting. Built
scripts/build_experiment_error_register.py plus render_experiment_error_report.py.
Read-only audit covers all seven canonical live ledgers:4413unique attempts,
4406returned responses,7provider/transport failures. Categories:4policyflags
(3historical message-only,1rawinvalid_prompt),1HTTP503,1streaminterruption,
1olderunclassified. Formatting/validation:167affected returnedresponses (3.79%),
148overlongreasons,6overlongpitbenefitfields,12JSONsyntax/wrapping/incomplete/
multiobject cases,2missingrequiredpitjustification. Categoriesoverlap (168field
occurrences in167responses). Every settled receipt matches a retained history.

Artifacts reports/experiment_error_register/summary.md, final_report_excerpt.md,
events.json, provider_failures.csv, formatting_and_validation_errors.csv,
all_live_calls_index.csv, experiment_totals.csv, retained_decision_handling.csv,
superseded_fallback_records.csv, decision_quality_cases.json, offline_evidence_index.json.
Stable eventIDs runID+callID avoid counting replays/archives as newcalls. Retained
histories:106free-repairdecisions,7correctiondecisions (6successful/1fallback),
54fallbackdecisions. Two earlier provider-error fallbacks were superseded on
resume and keptseparate. Four selected strategy-quality case studies are NOT
API/formaterrors and NOT an exhaustive strategy audit. Injected offline faults
indexed separately, excluded fromlivecounts. Prompt/recovery versions keptdistinct.

Six new classification tests PASS; validation.json reconciles4413calls/174unique
error events and55originalsourcehashes. No APIcalls/spending/installation/source
recordchanges. Calculated charges across canonicalledgers$1.4874220; unknown
allowances$0.060032 retained, notconfirmedlosses. No cause/false-positive claim
forpolicyflags; no inflated errorrate frominjectedtests or failedpartialoutputs.

## Latest: Seed0 all-Pi profiles stopped on confirmed raw invalid_prompt flag

User approved six all-Pi seed0 profile rotations under $1.50, requested minimal
analysis while running and automatic recovery until policy/unknown flag. Ran
scripts/run_seed0_all_pi_profiles.py. Rotation1 had HTTP200 stream interruption
at PIT52 (call314, request req_6c10a278fa3d44e88867d8e9d1cf3b69). Automatically
resumed using scripts/resume_seed0_all_pi_stream.py, retaining full unknown
allowance, replaying cached decisions. Stream interruptions/timeouts now have
bounded2-retry handling in that transport subclass; no model/prompt change.

Rotation1 RedBullP1/MercedesP2/FerrariP3 completed61laps, audits/replaysPASS:
RedBull won,Mercedes+1.669s,Ferrari+4.960s; pits24/24/24,44 respectively.
One format correction/one marked legal fallback. Rotation2 grid RedBull/
Ferrari/Mercedes completed25laps then RedBull PIT26 (call528) got policy flag.
STOPPED immediately, no retry; rotations3–6 not started. No active paidprocess.

Boundary logger captured UNTRUNCATED top-level error AND response.failed:
code invalid_prompt, type invalid_request_error, policy-flag message. Request
req_7d0a8bab513a496594e84d439ed28c02; response
resp_0b7925cf83b4e252016b139e6ec30c87d1bb78620b6b8e771c. HTTP200; UTCclientstart
2026-12-05T05:17:34.603Z; rawerrorobserved05:17:35.928Z. SDKexception original
code/type/requestID retained beforePi. APIcategory nowconfirmed; internal
trigger/false-positive status still unknown. No validated action at failedcall.

See reports/seed0_all_pi_profiles/summary.md, failure_528.json, failure_314.json,
stream_resume/completion.json and rotation1/2 race/checkpoints. Originalpartial
evidence preserved. Budget528attempts/526successes/2uncertain, calculated
$0.2311360, unknownallowances$0.017152, maximumaccounted$0.2482880 <$1.50.
Ledger STOPPED_UNCERTAIN. Other ledgers untouched. Do not continue or retry
flag automatically; user specifically requested stopping on this category.

## Latest: Seed0 all-Pi team-profile rotations prepared; $1.50 cap approval pending

User steered next experiment to seed0 Pi/Pi/Pi with different team positions.
They explicitly selected RedBull/Mercedes/Ferrari profiles (not neutral). Prepared
scripts/prepare_seed0_all_pi_profiles.py and
reports/seed0_all_pi_profiles_proposal/proposal.json: six permutations,61laps
each,366sharedlaps,2214primarycalls max. Team names/profile preferences follow
each team through the grid; every profile starts twice fromP1/P2/P3. Equal
nominal car physics and information/payoff access; isolatedcontexts; restored
prompt with competent fictional profiles, not historicperformanceclaims.

Six six-lap offline fixtures (234mock decisions) pass physics/agent/action/
response audits and explicit name/personality alignment. No API calls or live
budgets created. Estimate$0.80–$1.30 (central$0.95633), proposed sharedcap$1.50.
With current2.5s call pacing, roughly1.5–2h for all six if uninterrupted.
Bounded recovery stays2transientHTTP retries/1formatcorrection/markedfallback;
policyflags and cap/unrecoverable failures stop. Await approval of new cap
before paid execution. This supersedes the prior proposed seed1 seven-race
Pi-involving batch, which was not started. Do not run that older proposal.

## Latest: New Pi-involving matchups prepared; spending-cap approval pending

User requested prioritizing Pi-involving games; they will run non-Pi games.
Prepared scripts/prepare_pi_matchup_batch.py and
reports/pi_matchup_batch_proposal/proposal.json. Proposed seed1 only: one
Pi/Pi/Pi61-lap race (369primarycalls), plus six grid rotations of Pi/game/
baseline-adaptive (738calls). Reuse existing six Pi/game/fixed results. Total
7newraces/427sharedlaps/1107primarycalls, estimate$0.40–$0.70 (central$0.4782),
proposedsharedcap$0.80 ($0.30allPi+$0.50mixed). Same restored prompt/model,
payoffassistance, equal nominal cars, neutralprofiles and isolated teamcontexts.
Bounded automatic recovery retained:2transientHTTP retries,1format correction,
marked legal fallback; policy/cap/unrecoverable errors stop.

Seven six-lap offline fixtures pass physics/agent/action/response audits
(117mock decisions), no API calls or spending. No live budgets created. Await
approval of displayed new batch cost/cap under user's standing spending rule.
Do not infer authorization for additional seeds/lineups or change team profiles.

## Latest: All six seed1 rotations COMPLETE with bounded automatic recovery

User explicitly authorized automatic recovery for handleable stops, keeping
the existing$0.50 cap. Added opt-in checkpoint validation fallback after one
failed correction in full_race/agent_controller.py (strict behavior remains
default); policy/transport/budget failures never silently become that fallback.
AutomaticTransport in scripts/finish_seed1_with_automatic_recovery.py permits
one paid correction and up to2 confirmed temporaryHTTP retries; policy flags
stop immediately, as do cap/auth/persistent unknown failures. 41 focusedtests
PASS, including3 new fallback/policy-isolation tests. Old controller snapshot
and explicit CP identity migration preserved under reports/seed1_automatic_recovery/.

Live run reused cached malformed PIT31, corrected it once, and completed
rotations5 and6. No subsequent provider error, automatic backend retry or
fallback. Both races passed physics/agent/action/response audits. Results
Pi/game/fixed for rot5=1/3/2, rot6=3/2/1. Existing rotations1–4 untouched.
All six seed1 races now61laps (366sharedlaps,738 primarydecisions). Source
hashes, balanced-grid statistics and pit justifications are saved under
reports/seed1_all_rotations/summary.md, completion.json, car_results.csv,
grid_statistics.csv and pi_pit_decisions.json. Overall finishes Pi2.167,
game2.500,fixed1.333; wins Pi2/6,game0/6,fixed4/6. Each starts twice at each
grid spot against the same opponents. One seed only; no broad superiorityclaim.
Recovery-policy switch in rotations5–6 disclosed; primary prompt unchanged.

This continuation added$0.0744129; five-race batchcharges$0.2657399,
historical uncertainallowances$0.017152 retained, maxaccounted$0.2828919 <$0.50.
Batch618 attempts/616settled/2historical uncertain (615 primary successes plus
one correction). Ledger COMPLETE_WITH_HISTORICAL_UNCERTAINTY; no paidprocess.
Includingpilot calculated seed1cost$0.3187767, maxwithuncertain$0.3359287.
See reports/seed1_automatic_recovery/summary.md for execution policy and evidence.
No new races or seeds are authorized by the completed continuation.

## Latest: Manual503 retry recovered; rotation5 now30laps, stopped on invalidJSON

User said "please retry". scripts/retry_seed1_after503.py --execute-approved
replayed5 saved responses, retried PACE3 successfully, then made58 successful
calls through PIT31. No new provider error/flag. PIT31 raw output contains
destination_set_id:null and an unterminated reason string/no object closure.
SDK stop_reason stop, HTTP200; parser refuses ambiguous incomplete JSON,
so no action applied/lap31 advanced. No paid correction/retry. Rotation6 not
started. Four of six seed1 races complete; rot5 has30complete laps. No paid
process remains. Pilot ledger hash unchanged.

Evidence reports/seed1_retry_after503/summary.md, completion.json and rotation_5/
race/. CP remains stream_boundary_logging/remaining_seed1_rotations/rotation_5/
checkpoints/. Invalid raw response durable as call434 but NOT validated; replay
as-is would stop again. Do not silently infer a missing JSON ending or repurchase
it without deliberate authorization. Native Structured Outputs is not enabled.

New requestID req_dce92bb3d6b7460cb1a9c6aa0b2c1a97; UTC2026-12-05T00:34:13.507Z
start, streamended00:34:14.311Z (Dec4CST). HTTP200, stop, 3054input/46output,
calculated$0.0003284. New issue is malformed model JSON, not503/policy/max tokens.
Continuation$0.0275005; batchcharges$0.1913270, olduncertain$0.017152 retained,
maxaccounted$0.2084790 under$0.50. Attempts434/settled432/uncertain2. Ledger
STOPPED_DECISION_OR_AUDIT_ERROR. Maxcalls616->617 records explicitly approved
replacement of503; shared cap unchanged. Seed1includingpilot max$0.2615158.

## Latest: Logged seed1 resume + rotations3/4 complete; rotation5 stopped on503

User approved rotation2 resume under extra$0.10, then completion of remaining
rotations if no error under existing$0.50 shared cap. scripts/resume_seed1_logged_race.py
completed61laps with120new primarycalls, $0.052619 calculated, all physics/
agent/action/response audits PASS. Then scripts/finish_seed1_logged_rotations.py
completed rotations3 and4 with all audits, zero fallbacks/paid corrections.
Rotation5 fixedP1/PiP2/gameP3 stopped before PACE3 after two laps. Rotation6
not started. No automatic retry or active paid process. First pilot ledger intact.

Current failure is NOT a policy flag: HTTP503, type service_unavailable_error,
code null, "Unable to verify model access right now. Please retry."
RequestID req_6136c9c25e8143ed9d1f02ce1c6820bd; exact captured UTC client
request start 2026-12-04T22:40:51.995Z and headers22:40:52.263Z; server Date
22:40:52GMT, processing178ms, one network attempt. Raw JSONbody/HTTP fields
captured in reports/seed1_remaining_rotations/failure_376.json. No SSE on this
HTTP failure; earlier policy flags remain unexplained.

Four of six seed1 races complete (pilot+rotations2/3/4); three of requestedfive
new races completed. Finishes Pi/game/fixed: rot1=3/2/1, rot2=2/3/1,
rot3=1/3/2, rot4=3/2/1. Do not claim full balanced-grid statistics yet.
See reports/stream_boundary_logging/seed1_progress_summary.md and
seed1_combined_progress.json; resumed race under live_resume/race/ and rotations
3–5 under remaining_seed1_rotations/. Cached5 calls +2laps preserved for rot5.

Batchledger376 attempts/374 successes/2uncertain: calculated$0.1638265,
uncertainallowances$0.017152, maximumaccounted$0.1809785 below$0.50. Addedthis
continuation$0.1624111; pilotseparate$0.0530368 => seed1maxaccounted$0.2340153.
maxcalls raised615->616 with explicit conditional authorization for the already
approved replacement of the one earlier failed call; cap unchanged. Batch
STOPPED_UNCERTAIN; any next manual retry must preserve all charges and allowances.

## Latest: Raw HTTP/SSE diagnostics implemented offline; paid resume pending

User requested offline logging plus a race rerun. Implemented passive bounded
SSE observer before SDK parsing in scripts/provider_diagnostics.mjs and live
bridge integration. Captures failed.code/message, incomplete.reason,
top-level errors, UTC request/header/event times, request/response IDs, redacted
raw events, SDK exceptions BEFORE Pi normalization (same exception rethrown).
No installed SDK files edited, prompt/model/wire sampling options unchanged.
Seven synthetic installed-SDK cases and bounds/redaction/UTF8/byte-preservation
checks pass; HTTP fixture, bridge syntax and41 Python tests pass. No API calls.

See reports/stream_boundary_logging/summary.md and completion.json. Explicit
logging-only checkpoint migration verifies original identity using pre-change
git-index blobs for just two modified.mjs files, preserves originalCP/ledger,
and replays3 successful calls + one physical lap to exact failed seed1 rotation2
PACE2. Migrated checkpoint under stream_boundary_logging/seed1_rotation2_resume/.
Remaining single race: max120 new calls, estimated$0.04–$0.07, proposed$0.10
additional accounted allowance within existing$0.50 batch cap. Zero retries/
paid corrections, stop on error, no other rotations. Paid execution entry
scripts/resume_seed1_logged_race.py is ready but NOT invoked; approval of this
displayed resume cost/cap is pending per user standing rule. No blind retry.

## Latest: Seed-1 remaining batch STOPPED — restored prompt also flagged

User approved $0.50 additional cap for five remaining seed1 rotations. Executed
scripts/run_seed1_remaining_rotations.py --execute-approved. Offline five6-lap
fixtures/audits passed. Rotation2 PiP1/fixedP2/gameP3 completed ONE lap, then
PACE2 (call4) received the same policy-flag error. Restored instruction has NO
READ paragraph or added length sentence. Batch stopped immediately, no retries,
paid corrections or fallback. Rotations3–6 not started; zero new races finished.
No live process running; prior completed pilot and ledger hash unchanged.

RequestID req_5f9f13cfded04870ae5caeecdc3e5dc0, HTTP200 then model error,
/v1/responses, gpt-6-luna, one networkattempt, processing331ms. Raw SSE code/event
not available in current logger. Evidence under reports/seed1_remaining_rotations/
summary.md, completion.json, failure_4.json, rotation_2/race/ and checkpoints/.
Three successful calls cost $0.0014154; failed allowance $0.008576 retained;
new-batch maximum accounted $0.0099914 (<$0.50). Seed1 including pilot maximum
accounted $0.0630282. Ledger STOPPED_UNCERTAIN. Rollback demonstrably does not
prevent all flags; cause still unknown. Do not automatically retry or blame the
READ paragraph as sole cause. Follow agreed stop policy; await user direction.

## Latest: Remaining five seed-1 rotations prepared — new cap approval pending

User requested the remaining five seed1 races. Prepared runnable entry point
scripts/run_seed1_remaining_rotations.py and proposal under
reports/seed1_remaining_rotations/proposal.json. Same restored prompt/model/
physics, rotations2–6, five61-lap races (305laps, max615primary calls). All five
six-lap offline fixtures pass physics/agent/action/response audits. No API call
or live budget created. Pilot ledger hash unchanged. Estimated extra $0.25–$0.40
(central $0.265184 from pilot usage); proposed shared additional cap $0.50,
maximum seed1 accounted including pilot $0.5530368. Zero retries/paid corrections;
checkpoint and stop entire batch on provider/unrepairable response error.
Per the user's standing requirement to approve a displayed cost/cap before
paid tasks, execution waits for approval of this new five-race batch's $0.50 cap.

## Latest: Seed-1 restored-prompt pilot COMPLETE — December 4, 2026

User approved one61-lap seed1 Pi/game/fixed race after $0.04–$0.07 estimate and
$0.10 cap. `scripts/run_seed1_previous_prompt.py --execute-approved` completed
all61laps with baseline_agent_settings(), profile previous-v5-prompt-local-
repair-v1. All123 primary calls succeeded; zero provider flags/errors, retries,
paid corrections or fallbacks. Ten decisions repaired locally for free.
Calculated cost $0.0530368; no uncertain new charges. Ledger COMPLETE; no paid
process running. Earlier seed0 ledgers preserve hashes. Runtime ~320seconds
including final offline physics/agent audits and action/response replay, all PASS.

Results: fixed fromP3 won (pit35); game fromP2 P2 +0.860s (pit39); Pi fromP1
P3 +18.599s (pits24,39). See reports/seed1_previous_prompt_pilot/summary.md,
completion.json, requests.jsonl, race/races.json.gz and checkpoints/. This is
one development race, not evidence of general strategy superiority or proof
that rollback cured the intermittent flags. No additional race is authorized.

## Latest: Previous v5 prompt restored offline — December 4, 2026

User requested returning to the earlier prompt for the Sunday deadline.
`full_race.agent_baseline.baseline_agent_settings()` is the standard informed
live-run configuration, profile previous-v5-prompt-local-repair-v1. No READ
paragraph or newer appended length sentence; payoff tables, tyre equations,
observations/plans/memory and gpt-6-luna retained. Free local response repair
remains enabled via separate response_recovery_instruction=False, with zero
paid corrections. Default True preserves historical config/replay behavior.

46 focused tests pass. All738 recorded old assisted instructions match restored
wording;39 complete valid mock request envelopes match the old strict profile
byte-for-byte. Long explanations repair locally with no extra calls. See
reports/previous_prompt_restored/summary.md and completion.json. No paid call,
installation, environment write or ledger/race modification. Existing old six
assisted seed0 rotations can be used for deadline analysis, disclosing34 format
fallbacks/738 decisions. They remain strict-parser historical results; the new
local-repair execution profile is separate. Do not merge prompt conditions or
resume stopped flagged checkpoints with changed code/configuration. No new
live work is authorized by this rollback; support diagnosis remains unresolved.

## Latest: Support email draft and sanitized attachment bundle prepared offline

User requested affected IDs/timestamps/payloads/logs to contact support.
`reports/provider_support_bundle/support_email.txt` is ready to edit; fill in
account email/org/project/name. `provider_support_attachments.zip` (~34KB)
contains16files including sanitized application/wire payloads, diagnostics,
historical logs, timestamp provenance, client configuration and SHA256manifest.
No credentials were read, API calls made, original evidence changed or email sent.

Latest failedID req_3d28a1c4650545f0a5747aaada341f68, approximate client artifact
time 2026-12-02 22:01:27UTC /16:01:27CST. Earlier PIT26 failure has NO captured
providerID; approximate run-log completion 2026-12-01 23:01:47UTC /17:01:47CST.
Successful unchangedPIT26 comparisonID req_98399845b7c246fca1db77cc62953dd2,
approximate artifacttime 2026-12-02 20:33:14UTC /14:33:14CST. Exact request
send/receive times were not instrumented; all supplied times are explicitly
approximate with provenance. Earlier PIT14 generic failure is separate and
not called a confirmed policy flag. Local32/59 are not provider requestIDs.
ZIP integrity, JSON validity, redaction and original-source hashes checked.

## Latest: Repeated-policy offline comparison — no live action or prompt change

See `reports/repeated_policy_investigation/summary.md`, comparison.json and
sdk_stream_probe.json. Priorv5:1476/1476 provider successes; current explicit-
reading ledgers:192attempts/189successes/2explicitpolicyflags/1unclassifiedold
failure. Not a causal A/B: response recovery/length instructions/actions/time
also differ. FailedPACE31 shares instructions/schema/model/publicphysics with
successful first-rotationPACE31 and developer text with successfulPACE30.
Input15943bytes vsprevious16034;54rowsboth. Exact rejection reason unproven.

Offline synthetic SSE probe confirms OpenAI SDK legacy parser can throw on
event:error/top-leveldata.error BEFORE Pi's diagnostic hook, explaining missing
raw stream error fields. Production hook/SDK unchanged; not a rejection fix.
Both helper scripts are under scripts/ (.py/.cjs), preserving checkpoint source
identity. All protected ledgers/prompts/artifacts retain hashes; no paid calls.

Recommendation: keep current batch stopped; earlier v5 already has ALL SIX
assisted seed0 rotations complete under reports/phase7_7_context_revision_live/
assisted/. These used public tyre formulas and payoff tables, without the added
READ paragraph, and had34 formatfallbacks/738 decisions but no provider failures.
Reuse that baseline rather than pay to repeat it; keep new prompt condition
separate. Any future rollback is a versioned experiment, not a proven remedy.
Official support guidance linked in report; no message sent. No prompt/model
change, API call, budget reset or race continuation was made in this analysis.

## Latest: Remaining seed-0 rotations STOPPED at rotation2 PACE31 policy flag

User approved five remaining rotations after a $0.25–$0.40 estimate and shared
additional $0.50 cap, zero retries/paid corrections. New entry point
`scripts/run_seed0_remaining_rotations.py` has a separate RotationBudget scope,
preserving the original rotation1 ledger. Five six-lap offline mock fixtures
and physics/agent/response audits passed. Live rotation2 (PiP1/fixedP2/gameP3)
completed30laps, then PACE31 returned the policy-flag message. Batch stopped
immediately before advancing lap31. No retry, fallback or correction. Rotations
3–6 not started; none of the five new races finished. No live process running.

Evidence: `reports/seed0_remaining_rotations/summary.md`, completion.json,
failure_62.json, rotation_2/race/races.json.gz and rotation_2/checkpoints/.
62attempts/61successes; calculated charges $0.0313276, retained failed allowance
$0.008576, maximum accounted new batch $0.0399036 under $0.50. With earlier
rotation1 maximum $0.0750222, total seed0 maximum accounted $0.1149258.
New ledger STOPPED_UNCERTAIN. HTTP200 despite failed model operation;
requestID req_3d28a1c4650545f0a5747aaada341f68, /v1/responses, gpt-6-luna,
one network attempt. SDK diagnostic says prompt flagged; exact triggering text
and raw carrying stream event remain unknown. No rate-limit evidence. Do not
automatically retry or alter prompts to evade safeguards; inspect offline and
await deliberate user direction. The original completed rotation is preserved.

## Latest: Seed-0 assisted Pi/game/fixed race COMPLETED

User approved resuming under the $0.08 additional / $0.128621 cumulative cap.
`scripts/resume_seed0_finish.py --execute-approved` restored58 cached responses
and completed laps27–61 with70 new primary calls, no errors/retries/new paid
corrections. All61 laps complete; physics/agent audits and action/response replay
pass. All123 Pi decisions are present without fallback. Results: game fromP2
won (pit31); fixed fromP3 finishedP2 +13.031s (pit35); assistedPi fromP1
finishedP3 +42.953s (pits22,31). This is one development race, not broad evidence.

Additional calculated cost $0.0264012; cumulative calculated charges $0.0578702;
earlier unknown allowances $0.017152 retained; maximum accounted $0.0750222,
below cap. Ledger130 attempts/128successes/2historical unknowns, marked
COMPLETE_WITH_UNRESOLVED_CHARGES. No paid process remains. Runtime ~193seconds
including final offline audits. Historical rejected request/partial race intact.
See `reports/seed0_finish_run/summary.md`, completion.json and race/races.json.gz.
The successful continuation does not establish why earlier policy flags occurred.

## Latest: Remaining-race estimate and cap set — execution approval pending

User requested an estimate and cap, not execution. See
`reports/seed0_finish_budget/summary.md` and proposal.json. Cached PIT26 is free;
laps27–61 need at most70 new primary calls. Estimated extra cost $0.03–$0.05
(central $0.036662 from recent primary request costs at historical rates).
Hard additional accounted allowance $0.08; existing ledger cumulative limit
lowered from $0.15 to $0.128621, including $0.031469 calculated prior charges
and $0.017152 unresolved allowances. Stopped status and all60 attempts unchanged.
No API calls made. Proposed continuation stops on provider errors or invalid
output after free repair; zero new paid corrections or automatic retries.
Execution approval is pending. Earlier sections' $0.15 ceiling is historical.

## Latest: One approved PIT26 diagnostic succeeded — stopped after one call

User approved the concrete one-call proposal (expected ~$0.00046; maximum extra
allowance $0.008576). `scripts/run_seed0_single_diagnostic.py` executed exactly
one unchanged PIT26 request with no retry or correction. HTTP 200; model
gpt-6-luna; accepted action stay out, comparing matched rival stay forecasts.
3,260 input/68 output tokens; calculated additional cost $0.000360. Original
ledger call60 settled; cumulative calculated charges $0.031469, unresolved
allowances $0.017152, maximum accounted $0.048621 under original $0.15 ceiling.
Ledger status STOPPED_AFTER_SINGLE_DIAGNOSTIC. No API process running.

See `reports/seed0_single_diagnostic/summary.md`, completion.json, response.json
and validated_response.json. Its response is durably cached in the migrated
checkpoint. No race action/memory update was applied, no lap advanced, and the
historical failed request/race evidence remain unchanged. Another paid call or
full-race continuation requires separate user direction/approval. Success of
this unchanged request does not establish the cause of previous policy flags.

## Latest: Seed-0 checkpoint migration verified offline — live approval pending

`reports/seed0_recovery_preflight/summary.md` documents successful migration of
57 paid historical responses and 52 validated decisions. Twenty-five completed
laps, exact requests/actions/private memory and reconstructed RNG/environment
state pass replay, including a second process with a different hash seed.
The checkpoint stops before PIT26; PACE26 is retained and the old failed fallback
lap is excluded. All four protected historical files, including the existing
budget ledger, retain their original hashes. No paid call or credential read.

The proposed next action is exactly one unchanged PIT26 live diagnostic, no
retry/correction/full-race resume. Estimated cost ~$0.00046 from recent recorded
PIT charges; conservative extra allowance $0.008576 at configured rates. Preserve
the original cumulative ledger and $0.15 ceiling: maximum accounted including
that reservation would be $0.056837. User approval of this concrete spending
proposal is still pending. See completion.json and pending_request.json.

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

## All-Pi continuation: 2026-12-05

Three seed-0 profile races are complete and audited; rotation 4 is saved after lap 21, stopped by new policy flag at Red Bull PIT22 call1251 (request req_1b010870e9f54e6a909d1273a7a235ca). Do not automatically retry the policy flag. Rotations5–6 unstarted. Latest checkpoint: reports/seed0_all_pi_profiles/tls_resume_authorized/rotation_4/checkpoints. Canonical budget retains all historical allowances, $0.5142176 calculated plus $0.085888 uncertain, $1.50 cap. Results and costs: reports/seed0_all_pi_profiles/resume_summary.md. Error register regenerated with latest histories; 5136 attempts, 15 provider/transport failures,192 returned-response format issues. No active runner.

## All-Pi explicit retry1251: 2026-12-05

User authorized another continuation. Saved PIT22 succeeded; race4 advanced to completed lap37, then Mercedes PIT38 call1347 returned a new raw invalid_prompt policy flag, request req_e6e3555baabf46299460b568929af834. Stopped without retrying the new flag. Three races complete; races5–6 unstarted. Latest partial evidence reports/seed0_all_pi_profiles/policy_resume_1251_authorized/rotation_4/race; checkpoint remains reports/seed0_all_pi_profiles/network_resume_authorized/rotation_4/checkpoints. Budget1251→1347 attempts, calculated charges $0.5490344 plus retained uncertain $0.094464, accounted $0.6434984 of $1.50 cap. Latest continuation added $0.0348168 calculated charge. No active runner.

## All-Pi batch COMPLETE: 2026-12-05

All six seed0 profile rotations completed61 laps each and passed physics, agent, action replay and response replay audits. Latest results/summary: reports/seed0_all_pi_profiles/bounded_policy_resume_1347/results.json and summary.md; consolidated entry reports/seed0_all_pi_profiles/resume_summary.md. Charged $0.8910049 plus uncertain allowances $0.163072, accounted $1.0540769 under $1.50 cap;2235 attempts2216 returned19 failures. User authorized retry of isolated policy flags, stop at2consecutive; saved1347 retry succeeded and isolated2224 policy retry succeeded. No active runner. Grid-balanced average finish: Red Bull2.000(3wins),Mercedes1.833(1win),Ferrari2.167(2wins); one environment seed only. Rotations1/5 each1formatcorrection endingfallback. Project error register refreshed:6120attempts,24providerfailures,240returned formatissues. Six classification tests and4retry-reset mockchecks passed.

## Free matched-seed batch COMPLETE: 2026-12-05

Executed224×61lap races in existing research environment with socket.connect/subprocess blocked, no installs/API/spending. Main seeds0–11 (192races), supplementary selected seeds19/23 (32races);16assignments per seed:6game/fixed/reactive,6baseline/fixed/reactive,4homogeneous fixed/reactive/game/baseline. All224physics audits/action replays and catalog timeline checks passed. Reports: reports/free_seed_comparison/plan.md,summary.md,seed_shortlist.md,seed_catalog.json and metrics.csv; source and validation manifests retained. Scoped future Pi cases: earlyVSCseed5lap12,earlySCseed11lap11,middleVSCseed0lap31,middleSCseed8lap32,lateVSCseed19lap50,lateSCseed23lap50. Seeds0–199scouted privately with original Markov parameters, DNF disabled matchingPi. Never give hidden timelines orseed to teams; futurePi requires separate cost approval. No active runner.

## Solo hindsight benchmark COMPLETE: 2026-12-05

User requested solo perfect-event-knowledge analysis before deciding whether to include it. Implemented exact clean-air scalar Bellman timeline solver only in scripts/analyze_solo_hindsight.py (normal controllers unchanged). Executed research environment, no installations/network/API/cost,14seeds0–11/19/23,42grid cases. Exhaustive5lap authoritative transition comparison and allGREEN equivalence tests passed; all14optimal and fixed plans replayed with existing transition; timelines matched catalog. Main average hindsight gain vsfixed solo3.862s (0–10.952s);selected19gain6.579s,23gain13.193s. Same optimal driving plan/time at everygrid dueequalphysics;P2clock+0.25s/P3+0.40s initialoffsetonly;no competitive finishing position. Excludes passing/dirtyair/backgroundtraffic/DNF/physicsuncertainty/SCfieldcompression. Not necessarilylowerboundon3carclockwithfieldcompression. Reports/solo_hindsight/summary.md and by_starting_position.csv,results.json,perseedlapplans. Normal fixed comparison replays fastest GREEN plan under actualtimeline. Gain includes benefits of reoptimization and foreknowledge, not pure information value. No active runner.

## Frozen-opponent benchmark COMPLETE: 2026-12-05

User requested all game/baseline targets in14seed free batch. Completed252target cases (126game126baseline) across196source races:12mixed targets+6homogeneous targets per seed0–11/19/23. Original opponent start/pace/pit schedules frozen; fullenvironment rerun per candidate. 125369candidate simulations. Restricted search: original+solo schedule;allone-stop laps Normal;two-stop10lap grid;top3 pit +/-3refinement;top3stintpacecombos. Best tested, not unrestricted global optimum. Validation: original252exactreplays,best252exactreplays,opponentactionsunchanged,allsimulationslegal,originalinsearchandbestnotworse,allCSVminimareconciled,sourcehashesunchanged. Gains: {'position_improvements': 132, 'same_position_faster': 92, 'effectively_unchanged': 28}. Reports/frozen_opponent_benchmark/summary.md,results.csv/results.json,plan.json,validation.json,case-specificcandidates.csv andbest_race.json.gz. Script scripts/frozen_opponent_benchmark.py --run resumable. research only,zeroAPI/spending/installations;3focusedtests passed;noactiverunner. No cross-race/controller ranking implied.

## Recorded Pi frozen-opponent benchmark COMPLETE: 2026-12-05

User explicitly selected free analysis first. Completed24targets across12recorded live races:6seed1mixed Pi/game/fixed +18Pi targets from6seed0all-Pi profile races. Used same restricted candidate search as free-controller benchmark with original schedule and solo reference, allone-stop Normal,coarse2stop,localpitrefine,stintpace. 11224candidate races,24sourceexactreplays24bestexactreplays,opponentstarts/pace/pits frozen,originalincludedbestnotworse,allcandidateCSVminimareconciled,sourcehashesunchanged. Within-casecounts [{'group': 'seed1_mixed', 'target_cases': 6, 'position_improvements': 4, 'same_position_faster': 2}, {'group': 'seed0_all_pi', 'target_cases': 18, 'position_improvements': 11, 'same_position_faster': 7}]; no cross-group ranking. Reports/pi_frozen_opponent_benchmark/summary.md,results.csv/results.json,validation.json,percasecandidateCSVs andbestwitnesses. Script scripts/benchmark_recorded_pi.py uses base search with isolated output root and live recordings only, no agent invocations. research,zeroAPI/spending/installations;no active runner.

## Seed0 new Pi matchups COMPLETE: 2026-12-05

User approved12rotations seed0, two consecutive policy flags stop, invalid formats retryuntilvalid, capannounced$1.20. Completed6Pi/baseline/fixed +6Pi/fixed/reactive,61laps each,732laps. Restoredv5 withtables,neutralPi. All12physics/agent/action/responseauditspassed,zero fallback.1476primaryresponses+3malformedresendresponses+14providerfailures=1493attempts.4isolatedpolicyflagsallretriedsucceeded,10transientretries,novalidationfallback. Charged$0.6307168 plusuncertain$0.120064=accounted$0.7507808under$1.20. Pi vsbaseline/fixed:5P3+1P2,0wins;baselinewon6. Pi vsfixed/reactive:4P3+2P1,2wins;reactivewon4. Reports/seed0_pi_new_matchups/summary.md,results.csv,grid_statistics.csv,validation.json,perrace/checkpoints/receipts/failures retained. Script scripts/run_seed0_pi_new_matchups.py --execute-approved (alreadycomplete,doNOTrestart);--resume refuses2policyflagswithoutnewauthorization. Transport-only formatretryvalidation uses sameprompt andlogs3intermediatereceipts,privateplanvalidatedbeforeacceptance. Longcontrollerretrywindow86400s,perproviderattempt75s,allspendinghardcapped.4retrytests+12fixturepreflights passed. No active process. Errorregisterupdatedtoinclude8thledger.

## Five-seed Pi proposal READY, NOT STARTED: 2026-12-05

User selectedseeds2,5,8,11,23. PreparedbothPi/baseline/fixed andPi/fixed/reactive,6rotations each perseed:60races61laps,3660race-laps,7380primaryPi decisions. Offlinepreflight60sixlapfixture races passedphysics/agent/action/responseaudits andgridbalance. Reports/selected_pi_seeds_proposal/proposal.md andproposal.json. Estimatedadditional$2.40–$4.80,central$3.153584fromseed0recordedcost; proposednewsharedcap$6.00 includingunknownallowances. Prioruserrequirescostestimateandapprovalbefore newpaidbatch;budgetapprovalpending. No livecalls/newspending;noactiveprocess. Same restoredv5withtables,neutralprofile,formatretryuntilvalid,two-consecutive-policy-stop,checkpoints. Source script scripts/prepare_selected_pi_seeds.py is offlineonly.

## Seeds2/8 Pi/baseline/fixed COMPLETE: 2026-12-05

User narrowed five-seed proposal to Pi/baseline-adaptive/fixed only atseeds2and8. Completed6rotations each,12races61laps,732laps,withannounced$1.20cap. BothseedsverifiedinactualconfigandallSC/VSCtimelinesmatchedcatalog. All12physics/agent/action/responseauditspassed,zerofallback. Seed2 fixedwonall6,baseline2nd/Pi3rdall6;seed8 baselinewonall6,fixed2nd/Pi3rdall6. Pi2stopsall12.1476primary+3malformedresponses+14providerfailures=1493attempts;13transientretries,1isolatedpolicyretriedsuccessfully,no2consecutiveflagstop. Charged$0.6157932 plusuncertain$0.120064=accounted$0.7358572under$1.20;runtime71min. Reports/seed2_seed8_pi_baseline_fixed/summary.md,results.csv,grid_statistics.csv,validation.json andper-raceevidenceretained. Source scripts/run_seed2_seed8_pi_baseline_fixed.py;retryclassASTidenticaltopreviousfour-testedtransport;12offlinefixturespassed. Noactiverunner. Original60raceproposalnotexecuted: seeds5/11/23 andPi/fixed/reactive at2/8 remainunrunandrequirefuturescopeapproval. Errorregisterextendedtoninthcanonicalledger.

## Seeds2/8 all-Pi PREPARED, NOT STARTED

User requested3Pi atseeds2/8 aftercompletedmixedbatch. Preparedscripts/run_seed2_seed8_all_pi.py,12races(6profilepermutations perseed),61laps4428primarycalls. RedBull/Mercedes/FerrariprofilesfrompreviousallPi,balanced2starts/grid/profile/seed.12shortofflinefixturespassedphysics/agent/action/responseaudits;scope/balanceverified,retryASTidenticaltopriortestedtransport. Reports/seed2_seed8_all_pi/proposal.json/md andpreflight.json. Estimated$1.44–$2.40,central$1.782,proposednewcap$3.00 includingunknownallowances;runtime3.5–4.5h. Earlieruserrequiresestimateandpermissionbeforenewspending;awaitbudgetapprovalbecausecapgreaterthanpriormixed$1.20. No paidcalls,budgetfileoractiverunner. Preserveallpriorledgers.

## Seeds2/8 all-Pi COMPLETE: 2026-12-05

User approvedyesrun$3cap,thenexplicitlycontinuedafterCodexlimit. All12racescomplete,6RedBull/Mercedes/Ferrariprofilerotations perseed2/8,61laps,732race-laps. Everyprofile2starts pergrid perseed. All12physics/agent/action/responseauditspassed,seed/timelinechecks independentlyverified,zerofallback. Seed2wins:Mercedes4,RedBull1,Ferrari1. Seed8wins:Ferrari4,RedBull1,Mercedes1.4477attempts=4428primary+9malformedreturns+40providerfailures.4isolatedpolicyflagsretriedsucceeded,no2consecutiveflags.35transientautoretries+1checkpointresume ECONNRESETcall3643(stagePACE47seed8rotation4). AddedECONNRESETrecognitiononly;noexperimentalprompt/model/physicschanges;5offlinerecoverychecks passed. Allpriorvaliddecisionsreusedfromcheckpointswithoutrepurchase. Charged$1.7422225plusuncertain$0.343040=accounted$2.0852625under$3.00cap. Reports/seed2_seed8_all_pi/summary.md,results.csv,grid_statistics.csv,validation.json,source_manifest.json,perraceevidence/CPs,rawreceipts/failures. Script scripts/run_seed2_seed8_all_pi.py (alreadycomplete;doNOTrestart). Noactiveprocess. Projecterrorregisterextendedtenthledgerandconnection_resetcategory.

## Recent Pi hindsight/decision benchmark COMPLETE: 2026-12-05

User requested benchmarking recentPi decisions. Completed60newtargetcases across36recordedraces:12seed0mixed(Pi/baseline/fixed,Pi/fixed/reactive),12mixedseeds2/8Pi/baseline/fixed,36allPi targets seeds2/8. Older24alreadybenchmarkedPi cases notduplicated.28,248candidate simulations,7380START/PACE/PITdecisionalignments.46positionimprovements,14samepositionfaster;allbesttested1stop vs51original2stop,45startingtyrechanges. LargestFerrari seed2allPirot1P3:originalM→H@16→S@18,P3;bestH→M@34SC,P1,114.738s gain. Fullschedulehindsight,notindependentper-lapregret:statesdifferafterearlierchanges,donotattributewholegain toonepitdecision. Originalsourceandbestexactreplays60,opponentsschedulesunchanged,allsimulationslegal,CSVminimareconciled,sourcehashesunchanged. reports/recent_pi_frozen_opponent_benchmark/analysis.md,summary.md,results.csv,all_decision_comparisons.csv,percase traces/candidates/witnesses. Scripts/benchmark_recent_pi.py andpi_decision_trace.py;research,zeroAPI/spending/installations,noactiverunner.
