# Offline provider-path investigation — PIT26 rejection

**Conclusion: the available evidence does not establish the root cause or prove that OpenAI’s HTTP endpoint itself issued the flag.** A policy-flag message reached our provider error path, but the original raw response and identifiers were not retained. The application request is a benign fictional racing simulation; I found no apparent harmful request in the reconstructed developer/user content. That inspection cannot identify why an automated system flagged it.

No live requests, paid calls, prompt/model/config changes, budget resets or simulation continuations were performed. Four fully local serialization probes used dummy credentials and fake HTTP responses, with all sockets blocked. All protected source and experimental-artifact hashes remain unchanged.

## Confirmed findings

### 1. Complete request path

`agent_manual_resume → run_batch → OfflineAgentController._request/_recover_request → ResumeTransport/AuthorizedPiTransport.complete → PiSdkTransport.complete → JSONL Node worker → createAgentSession.prompt → agent streamFunction override → ModelRuntime.streamSimple → pi-ai openai-responses.streamSimple/stream → OpenAI client.responses.create(...).withResponse() → fetch`.

Python serializes a JSONL envelope containing request, local ID, output cap and fault field. The worker submits **JSON.stringify(request)** as one user message. The envelope itself is not submitted as model text. Model/runtime setup is shared within the worker, but a new session is created and disposed for each decision/correction. Source: [pi_transport.py](</Users/emilysmart/Desktop/TAMU/Project/SideProject/f1_pit_strategy_simulator/full_race/pi_transport.py:65>), [pi_live_bridge.mjs](</Users/emilysmart/Desktop/TAMU/Project/SideProject/f1_pit_strategy_simulator/scripts/pi_live_bridge.mjs:40>), [openai-responses.js](</Users/emilysmart/miniforge3/envs/pi_agent/lib/node_modules/@earendil-works/pi-coding-agent/node_modules/@earendil-works/pi-ai/dist/api/openai-responses.js:195>).

Installed versions: Pi coding-agent/pi-ai/pi-agent-core **1.6.0**, OpenAI JS SDK **7.59.0**, Node **v26.13.1** in `pi_agent`. No installation or environment write was performed.

### 2. What failed_provider_request.json contains

It is **only the application-level user payload**, including observations, forecasts, response_schema and our instructions. It is not the Responses API body, headers, full developer message, endpoint or raw error. The wire request wraps this payload as JSON text under `input` and adds model/stream/output/reasoning/store/tier/cache fields.

`failed_pit26.reconstructed_http_body.json` is an **offline reconstruction**, not a historically captured wire request. It uses the installed adapter and current cached catalog. This distinction matters because we cannot retrospectively certify unlogged HTTP bytes or server behavior.

### 3. Additional instructions, configuration, tools and metadata

The actual reconstructed wire messages are **developer + user**. Pi converts our system message into developer role for this model. The developer text is the bridge’s exact racing prompt plus one Pi-generated section:

```text
<cwd>
/Users/emilysmart/Desktop/TAMU/Project/SideProject/f1_pit_strategy_simulator
</cwd>
```

The custom prompt suppresses Pi’s default coding-assistant/tool/documentation rules. The custom loader returns no AGENTS files, skills, prompt templates or extensions; no append-system prompt is supplied. `tools:[]` and `noTools:'all'` prevent tool loading. This was confirmed in the outgoing body, not merely assumed from settings. Source: [system-prompt.js](</Users/emilysmart/miniforge3/envs/pi_agent/lib/node_modules/@earendil-works/pi-coding-agent/dist/core/system-prompt.js:78>), [pi_live_bridge.mjs](</Users/emilysmart/Desktop/TAMU/Project/SideProject/f1_pit_strategy_simulator/scripts/pi_live_bridge.mjs:50>), [openai-responses-shared.js](</Users/emilysmart/miniforge3/envs/pi_agent/lib/node_modules/@earendil-works/pi-coding-agent/node_modules/@earendil-works/pi-ai/dist/api/openai-responses-shared.js:169>).

Global/project settings and models.json overrides are bypassed: supplied SettingsManager is in memory; `modelsPath:null` creates an empty override configuration; the resource loader is explicitly supplied. Our bridge **does read** the cached global models-store catalog and, in real execution, the OpenAI API-key credential. The probe used the same catalog but a dummy API key and forbade reading the actual credential file. No project/global instructions or settings were read by the SDK probe; only `.pi/agent/models-store.json` was read. See `configuration_review.json` for file presence and sanitized defaults.

The catalog contains both Responses and Decisions entries named gpt-6-luna. The code’s API assertion and captured request resolve **openai-responses**, not openai-decisions. No model headers or sampling-parameter overrides were present for this entry.

Additional wire fields are `stream:true`, `store:false`, `max_output_tokens:768`, `reasoning:{"effort":"none"}`, `service_tier:"default"`, and `prompt_cache_options:{"mode":"explicit"}`. There is no tools array, response_format, native text.format, metadata field, previous_response_id or prompt-cache key. The cache-options field comes from the catalog compatibility flag; `cacheRetention:'none'` does not mean that field is absent. It is identical in the successful-request reconstructions.

Headers reconstructed by the real SDK include `User-Agent: pi/1.6.0`, OpenAI SDK/runtime platform headers, `x-stainless-retry-count:0` and a 45-second timeout. Real Authorization values are neither captured nor exposed. The global default model does not override the explicitly selected gpt-6-luna.

### 4. Stateless execution

Verified at the session/context level: four distinct in-memory session managers, zero messages before each prompt, one user message, no prior assistant/tool messages, no persisted session and no previous_response_id. The same worker/runtime/catalog may persist, but its previous conversation does not enter the next request. `agentDir` is not a resumed session. Source: [sdk.js](</Users/emilysmart/miniforge3/envs/pi_agent/lib/node_modules/@earendil-works/pi-coding-agent/dist/core/sdk.js:84>), [session-manager.js](</Users/emilysmart/miniforge3/envs/pi_agent/lib/node_modules/@earendil-works/pi-coding-agent/dist/core/session-manager.js:1385>), [pi_live_bridge.mjs](</Users/emilysmart/Desktop/TAMU/Project/SideProject/f1_pit_strategy_simulator/scripts/pi_live_bridge.mjs:60>).

The user payload intentionally carries **application-managed state**: two recent action records, own advisory plan, own pit history/progress, current observations and optional memory. That is not hidden Pi conversation history. Stateless here describes client/model context; it does not establish that the provider keeps no account-level safety state or internal cache. Failed PIT26 was a primary request, not a correction; it did not include a rejected-response excerpt. Corrections elsewhere intentionally include bounded feedback, each in a fresh session.

### 5. Structured Outputs and unsupported schema keywords

**Native Structured Outputs is not enabled.** `response_schema`, including allOf/if/then/else/not, is serialized inside user-message text. It is not passed as `text.format.json_schema`, response_format or a tool schema. Therefore those keywords cannot directly cause a strict Structured Outputs schema-validation rejection in this implementation. We did not make an external API compatibility test or consult changing online documentation during this offline investigation.

The schema serves as a model instruction and a local Python validation contract. This also explains why malformed/overlong replies were possible: the server was not enforcing it natively. Source: [pi_live_bridge.mjs](</Users/emilysmart/Desktop/TAMU/Project/SideProject/f1_pit_strategy_simulator/scripts/pi_live_bridge.mjs:71>), [openai-responses.js](</Users/emilysmart/miniforge3/envs/pi_agent/lib/node_modules/@earendil-works/pi-coding-agent/node_modules/@earendil-works/pi-ai/dist/api/openai-responses.js:242>).

### 6. Historical error recovery and its limits

The longest retained relevant message is:

```text
RuntimeError: Provider did not complete; cost uncertain; error: Invalid prompt: your prompt was flagged as potentially violating our usage policy. Please try again with a different prompt: https://platform.openai.c
```

The first PIT14 failure retained only the older generic message. For PIT26, the raw HTTP body/status, error.code/type/param, response headers/x-request-id, SSE events and server-reported resolved model identifier **cannot be recovered from saved artifacts**. Local budget attempt59 and numeric bridge IDs are not OpenAI request IDs.

The client-selected/resolved model is gpt-6-luna, provider openai, adapter openai-responses. The configured and allowed endpoint is `https://api.openai.com/v1/responses`; its final network response/redirect trail was not logged. A server backend revision cannot be established offline.

Where data was lost: OpenAI SDK APIError supports status/code/type/param/requestID; Pi normalizes errors into an assistant errorMessage; its response hooks are extension-only with no listener here; our bridge emits only a redacted string capped at200 characters; Python adds another capped error string and discards the error envelope before storing SDK records. Worker stderr is discarded. `requests.jsonl` contains only successfully returned provider responses. Source: [error.mjs](</Users/emilysmart/miniforge3/envs/pi_agent/lib/node_modules/@earendil-works/pi-coding-agent/node_modules/openai/core/error.mjs:5>), [openai-responses.js](</Users/emilysmart/miniforge3/envs/pi_agent/lib/node_modules/@earendil-works/pi-coding-agent/node_modules/@earendil-works/pi-ai/dist/api/openai-responses.js:175>), [pi_live_bridge.mjs](</Users/emilysmart/Desktop/TAMU/Project/SideProject/f1_pit_strategy_simulator/scripts/pi_live_bridge.mjs:82>), [pi_transport.py](</Users/emilysmart/Desktop/TAMU/Project/SideProject/f1_pit_strategy_simulator/full_race/pi_transport.py:83>).

We must **not infer HTTP400, a particular error code, billing status or moderation subsystem from the phrase alone**. The synthetic400/503/status/request-ID examples in the probe are deliberately marked test fixtures and are not recovered historical evidence. Both unknown-charge reservations stay unchanged.

### 7. Failed PIT26 versus successful PIT23–25

Same application keys, exact instruction text, response schema, public model brief, table assumptions/column definitions, developer message, configured endpoint/client model and non-input wire options. All are primary requests; no correction-context injection explains PIT26. Differences are ordinary lap/state/history/forecast values, including lap number, wear, elapsed times/gaps, remaining distance and payoff rows. See `request_comparisons.json` for every changed path and table/mode/size counts.

The closest pair, PIT25→PIT26, has GREEN control, current set H1, one completed stop, Conserve pace, two visible rival commitments and two table rows in both requests. Current wear changes230→310 units and remaining distance37→36 laps, alongside ordinary updated gaps/times/payoff values.

No implementation/configuration toggle separating PIT26 from those successful PIT requests was found. This does not show that all underlying service conditions were identical, nor identify a triggering substring.

### 8. Automatic retries

No independent configured retries: Pi session retry disabled/max0; overridden streamFunction permits one provider invocation; pi-ai retryProviderRequest gets maxRetries0; OpenAI requestOptions explicitly set maxRetries0, overriding the SDK client default of2; the worker fetch guard blocks a second request per envelope. A synthetic503 (normally retryable) produced exactly one local stub fetch per case. Source: [openai-responses.js](</Users/emilysmart/miniforge3/envs/pi_agent/lib/node_modules/@earendil-works/pi-coding-agent/node_modules/@earendil-works/pi-ai/dist/api/openai-responses.js:145>), [provider-retry.js](</Users/emilysmart/miniforge3/envs/pi_agent/lib/node_modules/@earendil-works/pi-coding-agent/node_modules/@earendil-works/pi-ai/dist/utils/provider-retry.js:77>), [agent-session.js](</Users/emilysmart/miniforge3/envs/pi_agent/lib/node_modules/@earendil-works/pi-coding-agent/dist/core/agent-session.js:816>).

Application correction calls are separate, bounded content-validation attempts. The PIT14 retry was a separate explicit user-approved manual retry; it reused31 cached responses without new charges. Neither is an independent SDK retry. Failed-request low-level connection behavior is not reconstructible from absent historical HTTP traces.

## Hypotheses, not established causes

- A false-positive content screening decision on the full developer/user input is plausible. The text is benign racing content on inspection, but no classifier rationale was saved.
- A service/routing/streaming failure surfacing a policy-flag message is also possible. Missing raw HTTP/SSE provenance prevents assigning the message definitively to OpenAI’s HTTP endpoint or a particular layer.
- The presence of schema keywords as prompt text might affect model interpretation, but unsupported **native schema validation** is not an explanation supported by this request path.

Hidden global prompts, accumulated conversation history, model switching, tool injection and automatic paid retries were **not found** in this investigation. No specific word or numerical table value can responsibly be blamed from these observations.

## Next diagnostic work — recommendation only

Before any future separately approved call, passively record sanitized outgoing body/headers, HTTP status and x-request-id, bounded raw error body or SSE failure event, resolved client/server model IDs and all invocation counts. Capture non-2xx responses at fetch level before SDK normalization: the provider's onResponse hook is reached only after a successful withResponse(). Also capture SSE error/response.failed events, since a stream can fail after HTTP200. Keep the racing prompt/model unchanged when collecting provenance. Do not repeatedly retry a flagged payload or change wording merely to evade a safeguard. If original external HTTP logs exist, their request identifiers could help provider support investigate; none were available here.

No changes to production prompts, models, transport code, ledgers or simulation state were made. The only new files are this investigation’s report/evidence and offline audit scripts.
