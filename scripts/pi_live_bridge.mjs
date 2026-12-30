// Bounded live SDK worker. Invoked only by the run-specific Python dollar guard.
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import readline from 'node:readline';
import assert from 'node:assert/strict';
import {inspectHttp,redact,observeHttpStream,captureException,installSdkExceptionCapture} from './provider_diagnostics.mjs';
import {pathToFileURL} from 'node:url';
const envRoot=process.env.PI_ENV_ROOT??path.join(os.homedir(),'miniforge3/envs/pi_agent');
const pkg=path.join(envRoot,'lib/node_modules/@earendil-works/pi-coding-agent');
const ai=path.join(pkg,'node_modules/@earendil-works/pi-ai/dist');
const {createAgentSession,createExtensionRuntime,ModelRuntime,SessionManager,SettingsManager}=
  await import(pathToFileURL(path.join(pkg,'dist/index.js')));
const {InMemoryCredentialStore}=await import(pathToFileURL(path.join(ai,'auth/credential-store.js')));
const {InMemoryModelsStore}=await import(pathToFileURL(path.join(ai,'models-store.js')));
const credential=JSON.parse(await fs.readFile(path.join(os.homedir(),'.pi/agent/auth.json'),'utf8')).openai;
assert(credential?.type==='api_key' && typeof credential.key==='string','OpenAI API credential unavailable');
const credentials=new InMemoryCredentialStore(); await credentials.modify('openai',()=>credential);
const store=new InMemoryModelsStore();
const catalog=JSON.parse(await fs.readFile(path.join(os.homedir(),'.pi/agent/models-store.json'),'utf8'));
await store.write('openai',catalog.openai);
const runtime=await ModelRuntime.create({credentials,modelsStore:store,modelsPath:null,
  refreshOnCreate:false,allowModelNetwork:false});
const model=runtime.getModel('openai','gpt-6-luna');
assert(model?.api==='openai-responses');
const nativeFetch=globalThis.fetch;
let networkAttempts=0, cap=0, team, diagnostic={};
const {Stream}=await import(pathToFileURL(path.join(pkg,'node_modules/openai/core/streaming.mjs')));
installSdkExceptionCapture(Stream,()=>diagnostic,credential.key);
globalThis.fetch=async(input,options)=>{
  const url=new URL(typeof input==='string'||input instanceof URL?input:input.url);
  assert(url.origin==='https://api.openai.com' && url.pathname==='/v1/responses','Forbidden endpoint');
  assert(networkAttempts===0,'Retries or additional turns forbidden');
  const body=options?.body; assert(typeof body==='string');
  assert(Buffer.byteLength(body)+1024<=65536,'Wire input exceeds reserved token upper bound');
  const payload=JSON.parse(body);
  assert(payload.model==='gpt-6-luna' && payload.max_output_tokens===cap);
  assert(payload.service_tier==='default','Standard tier required');
  assert(!payload.tools?.length && !payload.previous_response_id,'Tools/history forbidden');
  assert(!payload.reasoning || payload.reasoning.effort==='none','Reasoning must be disabled');
  diagnostic.endpoint=url.href;diagnostic.resolved_model=payload.model;
  diagnostic.outgoing_request=JSON.parse(redact(body,credential.key));
  diagnostic.request_started_at_utc=new Date().toISOString();
  networkAttempts++;
  try{
    const response=await nativeFetch(input,options);
    diagnostic.response_headers_at_utc=new Date().toISOString();
    await inspectHttp(response,diagnostic,credential.key);
    return observeHttpStream(response,diagnostic,credential.key);
  }catch(error){captureException(error,diagnostic,credential.key,'fetch');throw error;}
};
for await(const line of readline.createInterface({input:process.stdin,crlfDelay:Infinity})){
  let envelope,session;
  networkAttempts=0;
  diagnostic={logging_version:'http-sse-boundary-v1',decision_started_at_utc:new Date().toISOString()};
  try{
    assert(Buffer.byteLength(line)<65536);
    envelope=JSON.parse(line); const request=envelope.request; cap=envelope.max_output_tokens;
    assert(Number.isInteger(cap)&&cap>0&&cap<=1024);
    assert(request.provider==='openai'&&request.model==='gpt-6-luna');
    assert(['START','PACE','PIT'].includes(request.stage));
    assert(team===undefined||team===request.team_id); team=request.team_id;
    const loader={
      getExtensions:()=>({extensions:[],errors:[],runtime:createExtensionRuntime()}),
      getSkills:()=>({skills:[],diagnostics:[]}),getPrompts:()=>({prompts:[],diagnostics:[]}),
      getThemes:()=>({themes:[],diagnostics:[]}),getAgentsFiles:()=>({agentsFiles:[]}),
      getSystemPrompt:()=>`You are the strategy engineer for racing team ${team}. Optimize expected finishing position, then race time. Use only supplied observations and legal actions. Other teams' private pace, wear and future random outcomes are unknown. Choose strategically, including starting tyres. Follow the supplied response_schema exactly: output one compact JSON object, no markdown. At START include a valid private_plan if required by the schema; use available set IDs and legal lap windows. Public_model contains nominal equations, wear units, coefficients and pit costs; use them with current observations. Own_progress records your executed stops and compound-rule status. One stop is allowed; two compounds do not mean two stops. Optional memory_update is bounded strategy notes, not factual state. Keep reasons and notes concise. When the response schema requires pit_justification for a pit action, provide four brief checkable fields, aim for 100–150 tokens total, and state uncertainty rather than invent savings. Omit it when staying out. Do not output private chain-of-thought. Payoff forecasts, when supplied, are advisory and unsolved. Do not assume a missing forecast is zero. No tools.`,
      getSystemPromptSource:()=>undefined,getAppendSystemPrompt:()=>[],getAppendSystemPromptSources:()=>[],
      extendResources:()=>{},reload:async()=>{},
    };
    ({session}=await createAgentSession({cwd:process.cwd(),agentDir:path.join(process.cwd(),'reports/phase7_6_live/runtime'),
      modelRuntime:runtime,model,thinkingLevel:'off',tools:[],noTools:'all',resourceLoader:loader,
      sessionManager:SessionManager.inMemory(process.cwd()),
      settingsManager:SettingsManager.inMemory({compaction:{enabled:false},retry:{enabled:false,maxRetries:0},cacheWarming:'off'})}));
    assert(session.messages.length===0 && session.getActiveToolNames().length===0);
    let invocations=0;
    session.agent.streamFunction=(selected,context,options)=>{
      assert(++invocations===1 && selected.id==='gpt-6-luna');
      assert(context.messages.filter(m=>m.role==='user').length===1);
      return runtime.streamSimple(selected,context,{...options,maxTokens:cap,maxRetries:0,
        onProviderStreamEvent:event=>{
          if(event?.type==='error'||event?.type==='response.failed')
            diagnostic.stream_error=redact(JSON.stringify(event),credential.key).slice(0,2048);
        },
        timeoutMs:45000,cacheRetention:'none',samplingParams:{service_tier:'default',max_output_tokens:cap,reasoning:{effort:'none'},store:false}});
    };
    const timer=setTimeout(()=>void session.abort(),50000);
    try{await session.prompt(JSON.stringify(request));}finally{clearTimeout(timer);}
    const last=session.messages.filter(m=>m.role==='assistant').at(-1);
    if(last?.errorMessage)diagnostic.pi_error_message=redact(last.errorMessage,credential.key).slice(0,2048);
    assert(last && !['error','aborted'].includes(last.stopReason),
      `Provider did not complete; cost uncertain; ${last?.stopReason??'missing response'}: ${last?.errorMessage??'no provider diagnostic'}`);
    assert(networkAttempts===1);
    const raw=last.content.filter(p=>p.type==='text').map(p=>p.text).join('');
    process.stdout.write(JSON.stringify({id:envelope.id,team_id:team,raw_response:raw,
      metadata:{backend:'live',model:'gpt-6-luna',active_tools:[],api_requests:1,network_attempts:1,
        usage:last.usage,stop_reason:last.stopReason,max_output_tokens:cap,fresh_context:true},
      diagnostics:diagnostic})+'\n');
  }catch(error){
    captureException(error,diagnostic,credential.key,'pi-bridge');
    process.stdout.write(JSON.stringify({id:envelope?.id,team_id:team,
      error:redact(error?.message??error,credential.key).slice(0,2048),
      diagnostics:{...diagnostic,network_attempts:networkAttempts}})+'\n');
  }finally{session?.dispose();}
}
