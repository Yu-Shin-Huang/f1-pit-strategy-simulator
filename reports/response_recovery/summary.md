# Response recovery — offline implementation

No Pi agents, SDK sessions, API calls or historical races were rerun. Source artifacts are unchanged.

## New opt-in behavior

- `AgentConfig(response_recovery=True)` preserves strict historical behavior when disabled.
- Legal actions survive explanation-only length violations: reason is truncated to240 characters; required pit justification fields to140 each. Raw text and warnings are retained.
- Exactly one balanced top-level response object may be extracted from prose/Markdown. Multiple objects, broken outer objects, arrays, duplicate keys, nonfinite values and unknown fields are not silently repaired.
- An invalid/missing action or required pit justification can receive one correction with identical observations, legal actions, private memory, forecasts and stage. Only the instruction includes bounded validation feedback. No history/plan/memory is committed until acceptance.
- Maximum one correction; then legal fallback. No resend after timeout/transport error or hard response/token-budget violation. Call/request/dollar limits still apply.
- All attempts, raw/normalized responses, errors, warnings and aggregate usage are logged. Recorded-response replay consumes both attempts, without calling agents.
- Both existing live authorizations explicitly disallow paid corrections. Fresh approval, estimate and a new call/budget allocation are required before paid correction calls can be enabled.

## Saved-response classification

| Source | Saved responses | Original fallbacks | Those now locally valid | Still needing correction/fallback |
|---|---:|---:|---:|---:|
| reports/phase7_6_live | 1476 | 1 | 1 | 0 |
| reports/phase7_7_context_revision_live | 1476 | 52 | 50 | 2 |

Only recorded response validity is reclassified. No alternate race outcomes or new performance claims are inferred.

See `classification.json` for counts/source hashes and `cases.json` for individual previously rejected responses. Both completed pilots remain evidence for their original strict policy. No paid experiment is authorized by this implementation.
