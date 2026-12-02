# Payoff-reading first rotation — stopped, incomplete

The user approved one assisted seed0 rotation,61laps, PiP1/gameP2/fixedP3,
with estimated$0.06–$0.08 cost and a hard$0.15cap.

**Stopped after lap14/61**. The provider did not complete the PIT14response;
its exact error/usage was not retained by the prior generic bridge message.
The safety guard halted further calls. This was a provider/transport failure,
not an action-format rejection. No failed paid request was retried.

-31confirmed responses;32transport attempts.
-Confirmed token charges: **$0.0173252**.
-Failed-call maximum reservation retained: **$0.008576**.
-Maximum accounted amount: **$0.0259012**, below$0.15.
-3correction requests succeeded under unchanged observations;6responses repaired locally.
-One legal fallback was applied when the transport failed, then dispatch stopped.
-Partial14lap action replay passed; no complete-race result or finishing position exists.

Pi initially selected Medium→Hard with one planned stop around laps29–33.
It had not pitted before the interruption. These partial decisions cannot
establish improved full-race performance or be compared as a finished race.

The provider's exact failure cause cannot be inferred from the generic error.
Logging was improved AFTER the stop to retain a sanitized provider diagnostic
on future failures. No additional API call was made to test that change.

`budget.json` remains STOPPED_UNCERTAIN with its unresolved reservation;
`status.json`, `completion.json`, `requests.jsonl`, and `race/races.json.gz`
preserve evidence. Do not reset/restart this ledger or infer billing to be zero
for the failed call. The earlier proposal file is a pre-approval estimate snapshot.
