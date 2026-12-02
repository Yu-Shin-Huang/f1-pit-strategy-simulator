"""Offline evidence report. Reads saved files; never imports a live transport or sends requests."""
from collections import Counter
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path

ROOT=Path.cwd();OUT=ROOT/'reports/provider_path_investigation'
PKG=Path.home()/'miniforge3/envs/pi_agent/lib/node_modules/@earendil-works/pi-coding-agent'
AI=PKG/'node_modules/@earendil-works/pi-ai/dist'


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def dump(name,value):(OUT/name).write_text(json.dumps(value,indent=2)+'\n')
def line(path,needle):
    return next((n for n,text in enumerate(path.read_text().splitlines(),1) if needle in text),None)
def link(path,needle=None):
    number=line(path,needle) if needle else None
    return f'[{path.name}](<{path}'+(f':{number}' if number else '')+'>)'


def changes(a,b,path=''):
    if type(a)!=type(b):return [dict(path=path,previous=a,failed=b)]
    if isinstance(a,dict):
        rows=[]
        for key in sorted(set(a)|set(b)):
            if key not in a or key not in b:rows.append(dict(path=path+'.'+key,previous=a.get(key),failed=b.get(key)))
            else:rows+=changes(a[key],b[key],path+'.'+key)
        return rows
    if isinstance(a,list):
        if len(a)!=len(b):return [dict(path=path+'.length',previous=len(a),failed=len(b))]
        return [row for i,(x,y) in enumerate(zip(a,b)) for row in changes(x,y,f'{path}[{i}]')]
    return [] if a==b else [dict(path=path,previous=a,failed=b)]


probe=json.loads((OUT/'offline_wire_probe.json').read_text())
cases=json.loads((OUT/'probe_cases.json').read_text());failed=cases[-1]['request']
comparisons=[]
for case in cases[:-1]:
    previous=case['request'];diff=changes(previous,failed)
    body=json.loads((OUT/(case['label']+'.reconstructed_http_body.json')).read_text())
    failbody=json.loads((OUT/'failed_pit26.reconstructed_http_body.json').read_text())
    comparisons.append(dict(previous=case['label'],historical_call_id=case['historical_call_id'],
        root_keys_same=set(previous)==set(failed),
        instruction_equal=previous['instruction']==failed['instruction'],
        schema_equal=previous['response_schema']==failed['response_schema'],
        public_model_equal=previous['context']['public_model']==failed['context']['public_model'],
        table_assumptions_equal=previous['context']['payoff_forecasts']['assumptions']==failed['context']['payoff_forecasts']['assumptions'],
        table_columns_equal=previous['context']['payoff_forecasts']['columns']==failed['context']['payoff_forecasts']['columns'],
        table_rows_previous=previous['context']['payoff_forecasts']['row_count'],table_rows_failed=failed['context']['payoff_forecasts']['row_count'],
        committed_pace_previous=previous['observation']['committed_own_pace'],committed_pace_failed=failed['observation']['committed_own_pace'],
        application_bytes_previous=len(json.dumps(previous,separators=(',',':')).encode()),
        application_bytes_failed=len(json.dumps(failed,separators=(',',':')).encode()),
        wire_non_input_fields_equal={k:v for k,v in body.items() if k!='input'}=={k:v for k,v in failbody.items() if k!='input'},
        developer_message_equal=body['input'][0]==failbody['input'][0],
        changed_paths=diff))
dump('request_comparisons.json',comparisons)

config=[]
paths=[Path.home()/'.pi/agent/settings.json',Path.home()/'.pi/agent/models.json',
       Path.home()/'.pi/agent/SYSTEM.md',Path.home()/'.pi/agent/APPEND_SYSTEM.md',
       Path.home()/'.pi/agent/AGENTS.md',ROOT/'.pi/settings.json',ROOT/'.pi/SYSTEM.md',
       ROOT/'.pi/APPEND_SYSTEM.md',ROOT/'AGENTS.md']
for path in paths:
    value=dict(path=str(path),exists=path.exists(),used_by_live_custom_loader=False)
    if path.is_file():
        value.update(sha256=digest(path),bytes=path.stat().st_size)
        if path.name=='settings.json':
            try:
                parsed=json.loads(path.read_text())
                value['safe_default_fields']={key:parsed[key] for key in ('defaultProvider','defaultModel','defaultThinkingLevel') if key in parsed}
                value['extension_package_count']=len(parsed.get('packages',[]))
            except (ValueError,TypeError):value['parse_note']='Not plain JSON; not used by supplied in-memory settings.'
    config.append(value)
# Cached provider metadata affects model compatibility; no auth/header values are exported.
catalog_path=Path.home()/'.pi/agent/models-store.json';catalog=json.loads(catalog_path.read_text())['openai']
models=[model for model in catalog['models'] if model.get('id')=='gpt-6-luna']
model_metadata=[{key:model.get(key) for key in ('id','api','provider','baseUrl','contextWindow','maxTokens','reasoning','thinkingLevelMap','compat','type')}
                for model in models]
configuration=dict(files=config,models_store=dict(path=str(catalog_path),sha256=digest(catalog_path),
    checked_at_utc=datetime.fromtimestamp(catalog['checkedAt']/1000,timezone.utc).isoformat(),matching_models=model_metadata),
    probe_global_file_reads=[p for p in probe['files_read'] if '/.pi/' in p],
    probe_writes=probe['writes'],real_credentials_used_by_probe=False)
dump('configuration_review.json',configuration)

# Recover only stored historical errors; explicitly distinguish local sequence IDs.
root=ROOT/'reports/payoff_reading_rotation1'
from full_race.evaluation_report import load_batch_evidence
race=load_batch_evidence(root/'race/races.json.gz').races[0]
records=next(rows for _,rows in race.agent_histories if rows)
last=records[-1];budget=json.loads((root/'budget.json').read_text())
errors=dict(saved_controller_error=last['error'],saved_attempt_error=last['attempts'][-1]['transport_error'],
    saved_budget_error=budget['stop_reason'],historical_http_status=None,historical_error_code=None,
    historical_error_type=None,historical_request_id=None,historical_raw_http_body=None,
    historical_server_resolved_model=None,client_requested_model=failed['model'],
    client_resolved_model=probe['model'],configured_allowed_endpoint='https://api.openai.com/v1/responses',
    local_budget_attempt_id=59,local_bridge_id_is_not_api_request_id=True,
    error_excerpt_truncated=True,
    note='Synthetic statuses and request IDs in offline_wire_probe.json are test fixtures, never historical evidence.')
dump('historical_error_recovery.json',errors)

source_paths=[ROOT/'full_race/agent_manual_resume.py',ROOT/'full_race/agent_controller.py',ROOT/'full_race/pi_transport.py',
 ROOT/'full_race/pi_live.py',ROOT/'scripts/pi_live_bridge.mjs',PKG/'dist/core/sdk.js',PKG/'dist/core/system-prompt.js',
 PKG/'dist/core/agent-session.js',PKG/'dist/core/model-runtime.js',PKG/'dist/core/model-config.js',
 PKG/'dist/core/settings-manager.js',PKG/'dist/core/session-manager.js',AI/'api/openai-responses.js',
 AI/'api/openai-responses-shared.js',AI/'api/simple-options.js',AI/'utils/provider-retry.js',AI/'utils/error-body.js',
 PKG/'node_modules/openai/core/error.mjs',PKG/'node_modules/openai/client.mjs']
dump('source_provenance.json',[dict(path=str(path),sha256=digest(path)) for path in source_paths])

before=json.loads((OUT/'protected_hashes_before.json').read_text())
assert all(digest(Path(path))==expected for path,expected in before.items())
assert all(row['messages_before']==0 and row['fetches']==1 and row['sdk_invocations']==1 and row['session_persisted'] is False for row in probe['probes'])
assert all(item['schema_equal'] and item['instruction_equal'] and item['public_model_equal'] and item['developer_message_equal'] and item['wire_non_input_fields_equal'] for item in comparisons)
assert probe['network_socket_attempts']==probe['real_api_calls']==0
assert probe['writes']==[]
body=json.loads((OUT/'failed_pit26.reconstructed_http_body.json').read_text())
assert [message['role'] for message in body['input']]==['developer','user']
assert 'text' not in body and 'response_format' not in body and 'tools' not in body and 'previous_response_id' not in body
assert body['store'] is False and body['reasoning']=={'effort':'none'}
assert body['prompt_cache_options']=={'mode':'explicit'}
summary=dict(status='PASS_OFFLINE_INVESTIGATION',api_calls=0,network_connections=0,
    synthetic_fetches=4,experimental_files_unchanged=True,ledger_unchanged=True,
    prompts_unchanged=True,model_unchanged=True,simulation_resumed=False,
    findings=dict(application_file_is_full_http_body=False,native_structured_outputs=False,
        actual_wire_roles=['developer','user'],stateless_model_context_verified=True,
        external_global_prompt_injection_found=False,pi_appended_cwd=True,independent_automatic_retries=False,
        historical_http_details_recoverable=False,root_cause_established=False),
    limitations=['Actual historical wire request/HTTP error/SSE frames were not logged.',
        'Probe uses current installed SDK/catalog and dummy auth, with fake 400/503 responses.',
        'No live request to reproduce the provider rejection was made.'])
dump('completion.json',summary)

bridge=ROOT/'scripts/pi_live_bridge.mjs';transport=ROOT/'full_race/pi_transport.py'
provider=AI/'api/openai-responses.js';sdk=PKG/'dist/core/sdk.js'
text=f'''# Offline provider-path investigation — PIT26 rejection

**Conclusion: the available evidence does not establish the root cause or prove that OpenAI’s HTTP endpoint itself issued the flag.** A policy-flag message reached our provider error path, but the original raw response and identifiers were not retained. The application request is a benign fictional racing simulation; I found no apparent harmful request in the reconstructed developer/user content. That inspection cannot identify why an automated system flagged it.

No live requests, paid calls, prompt/model/config changes, budget resets or simulation continuations were performed. Four fully local serialization probes used dummy credentials and fake HTTP responses, with all sockets blocked. All protected source and experimental-artifact hashes remain unchanged.

## Confirmed findings

### 1. Complete request path

`agent_manual_resume → run_batch → OfflineAgentController._request/_recover_request → ResumeTransport/AuthorizedPiTransport.complete → PiSdkTransport.complete → JSONL Node worker → createAgentSession.prompt → agent streamFunction override → ModelRuntime.streamSimple → pi-ai openai-responses.streamSimple/stream → OpenAI client.responses.create(...).withResponse() → fetch`.

Python serializes a JSONL envelope containing request, local ID, output cap and fault field. The worker submits **JSON.stringify(request)** as one user message. The envelope itself is not submitted as model text. Model/runtime setup is shared within the worker, but a new session is created and disposed for each decision/correction. Source: {link(transport,'envelope =')}, {link(bridge,'for await')}, {link(provider,'export const streamSimple')}.

Installed versions: Pi coding-agent/pi-ai/pi-agent-core **1.6.0**, OpenAI JS SDK **7.59.0**, Node **v26.13.1** in `pi_agent`. No installation or environment write was performed.

### 2. What failed_provider_request.json contains

It is **only the application-level user payload**, including observations, forecasts, response_schema and our instructions. It is not the Responses API body, headers, full developer message, endpoint or raw error. The wire request wraps this payload as JSON text under `input` and adds model/stream/output/reasoning/store/tier/cache fields.

`failed_pit26.reconstructed_http_body.json` is an **offline reconstruction**, not a historically captured wire request. It uses the installed adapter and current cached catalog. This distinction matters because we cannot retrospectively certify unlogged HTTP bytes or server behavior.

### 3. Additional instructions, configuration, tools and metadata

The actual reconstructed wire messages are **developer + user**. Pi converts our system message into developer role for this model. The developer text is the bridge’s exact racing prompt plus one Pi-generated section:

```text
<cwd>
{ROOT}
</cwd>
```

The custom prompt suppresses Pi’s default coding-assistant/tool/documentation rules. The custom loader returns no AGENTS files, skills, prompt templates or extensions; no append-system prompt is supplied. `tools:[]` and `noTools:'all'` prevent tool loading. This was confirmed in the outgoing body, not merely assumed from settings. Source: {link(PKG/'dist/core/system-prompt.js','if (customPrompt)')}, {link(bridge,'const loader=')}, {link(AI/'api/openai-responses-shared.js','const instructionRole')}.

Global/project settings and models.json overrides are bypassed: supplied SettingsManager is in memory; `modelsPath:null` creates an empty override configuration; the resource loader is explicitly supplied. Our bridge **does read** the cached global models-store catalog and, in real execution, the OpenAI API-key credential. The probe used the same catalog but a dummy API key and forbade reading the actual credential file. No project/global instructions or settings were read by the SDK probe; only `.pi/agent/models-store.json` was read. See `configuration_review.json` for file presence and sanitized defaults.

The catalog contains both Responses and Decisions entries named gpt-6-luna. The code’s API assertion and captured request resolve **openai-responses**, not openai-decisions. No model headers or sampling-parameter overrides were present for this entry.

Additional wire fields are `stream:true`, `store:false`, `max_output_tokens:768`, `reasoning:{{"effort":"none"}}`, `service_tier:"default"`, and `prompt_cache_options:{{"mode":"explicit"}}`. There is no tools array, response_format, native text.format, metadata field, previous_response_id or prompt-cache key. The cache-options field comes from the catalog compatibility flag; `cacheRetention:'none'` does not mean that field is absent. It is identical in the successful-request reconstructions.

Headers reconstructed by the real SDK include `User-Agent: pi/1.6.0`, OpenAI SDK/runtime platform headers, `x-stainless-retry-count:0` and a 45-second timeout. Real Authorization values are neither captured nor exposed. The global default model does not override the explicitly selected gpt-6-luna.

### 4. Stateless execution

Verified at the session/context level: four distinct in-memory session managers, zero messages before each prompt, one user message, no prior assistant/tool messages, no persisted session and no previous_response_id. The same worker/runtime/catalog may persist, but its previous conversation does not enter the next request. `agentDir` is not a resumed session. Source: {link(sdk,'const existingSession')}, {link(PKG/'dist/core/session-manager.js','static inMemory')}, {link(bridge,'sessionManager:SessionManager.inMemory')}.

The user payload intentionally carries **application-managed state**: two recent action records, own advisory plan, own pit history/progress, current observations and optional memory. That is not hidden Pi conversation history. Stateless here describes client/model context; it does not establish that the provider keeps no account-level safety state or internal cache. Failed PIT26 was a primary request, not a correction; it did not include a rejected-response excerpt. Corrections elsewhere intentionally include bounded feedback, each in a fresh session.

### 5. Structured Outputs and unsupported schema keywords

**Native Structured Outputs is not enabled.** `response_schema`, including allOf/if/then/else/not, is serialized inside user-message text. It is not passed as `text.format.json_schema`, response_format or a tool schema. Therefore those keywords cannot directly cause a strict Structured Outputs schema-validation rejection in this implementation. We did not make an external API compatibility test or consult changing online documentation during this offline investigation.

The schema serves as a model instruction and a local Python validation contract. This also explains why malformed/overlong replies were possible: the server was not enforcing it natively. Source: {link(bridge,'session.prompt(JSON.stringify(request))')}, {link(provider,'function buildParams')}.

### 6. Historical error recovery and its limits

The longest retained relevant message is:

```text
{errors['saved_attempt_error']}
```

The first PIT14 failure retained only the older generic message. For PIT26, the raw HTTP body/status, error.code/type/param, response headers/x-request-id, SSE events and server-reported resolved model identifier **cannot be recovered from saved artifacts**. Local budget attempt59 and numeric bridge IDs are not OpenAI request IDs.

The client-selected/resolved model is gpt-6-luna, provider openai, adapter openai-responses. The configured and allowed endpoint is `https://api.openai.com/v1/responses`; its final network response/redirect trail was not logged. A server backend revision cannot be established offline.

Where data was lost: OpenAI SDK APIError supports status/code/type/param/requestID; Pi normalizes errors into an assistant errorMessage; its response hooks are extension-only with no listener here; our bridge emits only a redacted string capped at200 characters; Python adds another capped error string and discards the error envelope before storing SDK records. Worker stderr is discarded. `requests.jsonl` contains only successfully returned provider responses. Source: {link(PKG/'node_modules/openai/core/error.mjs','constructor(status')}, {link(provider,'catch (error)')}, {link(bridge,'replaceAll(credential.key')}, {link(transport,"if response.get('error')")}.

We must **not infer HTTP400, a particular error code, billing status or moderation subsystem from the phrase alone**. The synthetic400/503/status/request-ID examples in the probe are deliberately marked test fixtures and are not recovered historical evidence. Both unknown-charge reservations stay unchanged.

### 7. Failed PIT26 versus successful PIT23–25

Same application keys, exact instruction text, response schema, public model brief, table assumptions/column definitions, developer message, configured endpoint/client model and non-input wire options. All are primary requests; no correction-context injection explains PIT26. Differences are ordinary lap/state/history/forecast values, including lap number, wear, elapsed times/gaps, remaining distance and payoff rows. See `request_comparisons.json` for every changed path and table/mode/size counts.

The closest pair, PIT25→PIT26, has GREEN control, current set H1, one completed stop, Conserve pace, two visible rival commitments and two table rows in both requests. Current wear changes230→310 units and remaining distance37→36 laps, alongside ordinary updated gaps/times/payoff values.

No implementation/configuration toggle separating PIT26 from those successful PIT requests was found. This does not show that all underlying service conditions were identical, nor identify a triggering substring.

### 8. Automatic retries

No independent configured retries: Pi session retry disabled/max0; overridden streamFunction permits one provider invocation; pi-ai retryProviderRequest gets maxRetries0; OpenAI requestOptions explicitly set maxRetries0, overriding the SDK client default of2; the worker fetch guard blocks a second request per envelope. A synthetic503 (normally retryable) produced exactly one local stub fetch per case. Source: {link(provider,'const requestOptions')}, {link(AI/'utils/provider-retry.js','const maxRetries')}, {link(PKG/'dist/core/agent-session.js','_willRetryAfterAgentEnd')}.

Application correction calls are separate, bounded content-validation attempts. The PIT14 retry was a separate explicit user-approved manual retry; it reused31 cached responses without new charges. Neither is an independent SDK retry. Failed-request low-level connection behavior is not reconstructible from absent historical HTTP traces.

## Hypotheses, not established causes

- A false-positive content screening decision on the full developer/user input is plausible. The text is benign racing content on inspection, but no classifier rationale was saved.
- A service/routing/streaming failure surfacing a policy-flag message is also possible. Missing raw HTTP/SSE provenance prevents assigning the message definitively to OpenAI’s HTTP endpoint or a particular layer.
- The presence of schema keywords as prompt text might affect model interpretation, but unsupported **native schema validation** is not an explanation supported by this request path.

Hidden global prompts, accumulated conversation history, model switching, tool injection and automatic paid retries were **not found** in this investigation. No specific word or numerical table value can responsibly be blamed from these observations.

## Next diagnostic work — recommendation only

Before any future separately approved call, passively record sanitized outgoing body/headers, HTTP status and x-request-id, bounded raw error body or SSE failure event, resolved client/server model IDs and all invocation counts. Capture non-2xx responses at fetch level before SDK normalization: the provider's onResponse hook is reached only after a successful withResponse(). Also capture SSE error/response.failed events, since a stream can fail after HTTP200. Keep the racing prompt/model unchanged when collecting provenance. Do not repeatedly retry a flagged payload or change wording merely to evade a safeguard. If original external HTTP logs exist, their request identifiers could help provider support investigate; none were available here.

No changes to production prompts, models, transport code, ledgers or simulation state were made. The only new files are this investigation’s report/evidence and offline audit scripts.
'''
(OUT/'summary.md').write_text(text)
print(json.dumps(summary,indent=2))
