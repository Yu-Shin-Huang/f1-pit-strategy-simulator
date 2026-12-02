# Payoff-reading rotation1 — retry stopped by provider

**Incomplete: 26/61laps. No finishing result.**

The user authorized a manual retry.31saved responses restored the exact state
before the failed PIT14decision without API charges. That decision succeeded;
new calls were spaced2.5seconds apart. The first attempt is archived in `attempt1/`.

At PIT26 the provider returned:

> Invalid prompt: your prompt was flagged as potentially violating our usage policy.

The provider did not identify the triggering text. This is an external rejection,
not a budget, simulator or action-validation error. No automatic further retry
or prompt-changing paid probe was made. The request is saved locally in
`failed_provider_request.json` for offline inspection.

-Confirmed responses across both attempts:57.
-Cumulative transport attempts:59.
-Confirmed API token charges:**$0.0311090**.
-Unresolved failed-call allowances retained:**$0.017152**.
-Maximum accounted total:**$0.0482610**, within$0.15.
-Partial action replay verified 26laps; no Pi calls were used for replay.

The ledger remains STOPPED_UNCERTAIN. Do not reset reservations or report a
race winner. Root artifacts preserve the latest partial race; `attempt1/`
preserves the earlier14lap attempt. `status.json` and `completion.json` record
the stopped state. No paid request remains running.
