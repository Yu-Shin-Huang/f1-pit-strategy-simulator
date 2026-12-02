# Offline provider recovery implementation — December 2, 2026

Implemented without API calls, installations, model changes, prompt changes,
budget resets, or resuming the stopped experiment.

## Recovery

`run_batch(..., checkpoint_dir=path)` now supports durable recovery. Both current
live experiment entry points enable it for future runs. Each race gets an
independent checkpoint containing exact application requests and output limits,
raw returned responses, validated actions, private memory revisions, and trusted
local environment/RNG snapshots before agent decisions and after completed laps.
Starting tyre choices, private plans, executed actions and decision visibility
are reconstructed by deterministic replay. Source/configuration identity,
requests, validated actions/memory and canonical environment/RNG hashes must
match; mismatches stop before another dispatch. Successful cached responses cost
nothing to replay. No saved engine pickle is executed by the recovery code.

Use the same experiment and factory with
`run_batch(..., checkpoint_dir=path, resume=True)` to reconstruct an interrupted
run. The factory must use the same existing cumulative budget. A stopped budget
remains stopped; opening a ledger or selecting resume grants no paid permission.
This is event-sourced recovery, so earlier laps are recomputed locally, rather
than loading arbitrary executable state. Run one writer per checkpoint directory.

In checkpoint-enabled runs, failures pause before a fallback advances the lap.
The ordinary non-checkpoint offline fallback behavior remains available. A
durable successful provider receipt can also recover a crash between receiving
the result, settling its budget reservation and committing the response cache.

For read-only inspection:

```text
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m full_race.agent_checkpoint PATH/TO/checkpoint.json
```

## Diagnostics and retries

The live bridge captures the sanitized outgoing wire body, endpoint, resolved
model, HTTP status, request ID, selected response headers, bounded non-success
body/error code/type and provider stream failures when available. It never logs
authorization headers. Bounded cloned HTTP reads preserve the SDK's original
stream. Python persists structured failure evidence even when no response text
is produced; successful receipts include diagnostics too. A network failure
before response headers can still have no HTTP status or request ID.

SDK retries remain disabled. Python transient retries default to **zero**.
Future explicit authorization may enable at most two retries, only for confirmed
HTTP 429/500/502/503/504 without policy, authentication, invalid-key or quota
signals. Retry-After and backoff are bounded within the total timeout; long
Retry-After values stop. Unknown failures, policy flags, invalid requests and
authentication errors stop. Model and experimental instructions remain unchanged.

Every attempt reserves against the same ledger and call cap. Unresolved charges
retain their full upper bound before any permitted retry. Settled charges and
unknown allowances are never reset. `LiveBudget.open_for_recovery` preserves the
ledger's stop status. New retries require separately recorded user authorization.

## Verified offline

- 89 Python tests passed across checkpoint, live budget, response recovery,
  public-model brief, payoff guidance, agent foundation and controller-runner suites.
- A three-agent six-lap fixture interrupted in lap 3 resumes with identical
  lap history and controller decisions to the uninterrupted run. It makes 39
  successful mock decisions plus exactly one failed mock dispatch; the 19
  earlier successful decisions are not repurchased. Memory and RNG snapshots
  are checked during replay.
- A saved success before budget settlement is recovered without another mock
  provider invocation; its existing reservation is settled once.
- Synthetic temporary failures retain unknown costs; synthetic policy failures
  stop despite an available retry allowance.
- JavaScript offline fixtures pass for HTTP provenance, credential redaction,
  bounded error capture and preserving the original response stream. Live bridge
  syntax check and `git diff --check` pass.

These tests establish local recovery behavior, not the cause of the historical
PIT26 rejection. Historical evidence/ledgers remain unchanged. Old experiments
did not create these new checkpoints; their cached responses would need an
offline migration before using this recovery format. A provider request that
was sent but produced no durable response remains uncertain and cannot be
guaranteed free to retry. A small live diagnostic remains pending a separate
estimate and explicit user approval. Actual API calls and spending here: **0**.
