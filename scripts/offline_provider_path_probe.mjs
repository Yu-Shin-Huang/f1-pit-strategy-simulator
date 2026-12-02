// Investigation only. NO real credential, network, provider response or experiment mutation.
import fsSync from 'node:fs';
import fs from 'node:fs/promises';
import net from 'node:net';
import path from 'node:path';
import os from 'node:os';
import assert from 'node:assert/strict';
import {syncBuiltinESMExports} from 'node:module';
import {pathToFileURL} from 'node:url';
const root=process.cwd();
const out=path.join(root,'reports/provider_path_investigation');
const envRoot=path.join(os.homedir(),'miniforge3/envs/pi_agent');
const pkg=path.join(envRoot,'lib/node_modules/@earendil-works/pi-coding-agent');
const ai=path.join(pkg,'node_modules/@earendil-works/pi-ai/dist');
const readPaths=new Set(),writePaths=new Set();
const rawRead=fs.readFile.bind(fs),rawWrite=fs.writeFile.bind(fs);
const pathname=value=>typeof value==='string'?path.resolve(value):value instanceof URL?value.pathname:'<fd>';
const checkRead=value=>{
  const file=pathname(value);readPaths.add(file);
  assert(!file.endsWith('/.pi/agent/auth.json'),'Real credentials forbidden in offline probe');
};
const checkWrite=value=>{
  const file=pathname(value);writePaths.add(file);
  assert(file.startsWith(out+'/'),'Offline probe may write only investigation artifacts');
};
fs.readFile=async(file,...args)=>{checkRead(file);return rawRead(file,...args);};
const rawSyncRead=fsSync.readFileSync.bind(fsSync);
fsSync.readFileSync=(file,...args)=>{checkRead(file);return rawSyncRead(file,...args);};
for(const name of ['writeFile','appendFile','mkdir']){
  const original=fs[name].bind(fs);fs[name]=async(file,...args)=>{checkWrite(file);return original(file,...args);};
}
for(const name of ['writeFileSync','appendFileSync','mkdirSync']){
  const original=fsSync[name].bind(fsSync);fsSync[name]=(file,...args)=>{checkWrite(file);return original(file,...args);};
}
syncBuiltinESMExports();
let socketAttempts=0,fetchCalls=0,active;
net.Socket.prototype.connect=function(){socketAttempts++;throw new Error('ALL NETWORK SOCKETS BLOCKED');};
globalThis.fetch=async(input,options)=>{
  fetchCalls++;assert(active,'Unexpected background fetch');assert(++active.fetches===1,'Unexpected retry in SDK path');
  const url=String(typeof input==='string'||input instanceof URL?input:input.url);
  assert(url==='https://api.openai.com/v1/responses');
  assert(typeof options?.body==='string');
  const body=JSON.parse(options.body);active.body=body;active.url=url;
  const headers=Object.fromEntries(new Headers(options.headers).entries());
  for(const key of Object.keys(headers)){
    if(/authorization|api-key|token|cookie/i.test(key))headers[key]='[REDACTED: dummy credential only]';
  }
  active.headers=headers;active.wire_body_bytes=Buffer.byteLength(options.body);
  assert(body.model==='gpt-6-luna');assert(body.max_output_tokens===768);
  const status=active.label==='failed_pit26'?400:503;
  active.synthetic_status=status;
  return new Response(JSON.stringify({error:{message:'OFFLINE SYNTHETIC ERROR. No request was sent.',
    type:'offline_probe',param:'input',code:'offline_probe'}}),{status,
      headers:{'content-type':'application/json','x-request-id':'offline-synthetic-not-historical'}});
};
const {createAgentSession,createExtensionRuntime,ModelRuntime,SessionManager,SettingsManager}=
  await import(pathToFileURL(path.join(pkg,'dist/index.js')));
const {InMemoryCredentialStore}=await import(pathToFileURL(path.join(ai,'auth/credential-store.js')));
const {InMemoryModelsStore}=await import(pathToFileURL(path.join(ai,'models-store.js')));
const credentials=new InMemoryCredentialStore();
await credentials.modify('openai',()=>({type:'api_key',key:'sk-offline-probe-not-a-real-credential'}));
const store=new InMemoryModelsStore();
const catalog=JSON.parse(await fs.readFile(path.join(os.homedir(),'.pi/agent/models-store.json'),'utf8'));
await store.write('openai',catalog.openai);
const runtime=await ModelRuntime.create({credentials,modelsStore:store,modelsPath:null,refreshOnCreate:false,allowModelNetwork:false});
const model=runtime.getModel('openai','gpt-6-luna');assert(model.api==='openai-responses');
const bridge=await fs.readFile(path.join(root,'scripts/pi_live_bridge.mjs'),'utf8');
const match=bridge.match(/getSystemPrompt:\(\)=>`([\s\S]*?)`,\n/);assert(match,'Cannot extract unchanged experimental prompt');
const cases=JSON.parse(await fs.readFile(path.join(out,'probe_cases.json'),'utf8'));
const probes=[];const sessionManagers=new Set();
for(const entry of cases){
  active={label:entry.label,historical_call_id:entry.historical_call_id,fetches:0};
  const team=entry.request.team_id;
  const loader={
    getExtensions:()=>({extensions:[],errors:[],runtime:createExtensionRuntime()}),
    getSkills:()=>({skills:[],diagnostics:[]}),getPrompts:()=>({prompts:[],diagnostics:[]}),
    getThemes:()=>({themes:[],diagnostics:[]}),getAgentsFiles:()=>({agentsFiles:[]}),
    getSystemPrompt:()=>match[1].replaceAll('${team}',team),
    getSystemPromptSource:()=>undefined,getAppendSystemPrompt:()=>[],getAppendSystemPromptSources:()=>[],
    extendResources:()=>{},reload:async()=>{},
  };
  const {session}=await createAgentSession({cwd:root,agentDir:path.join(root,'reports/phase7_6_live/runtime'),
    modelRuntime:runtime,model,thinkingLevel:'off',tools:[],noTools:'all',resourceLoader:loader,
    sessionManager:SessionManager.inMemory(root),settingsManager:SettingsManager.inMemory({
      compaction:{enabled:false},retry:{enabled:false,maxRetries:0},cacheWarming:'off'})});
  try{
    sessionManagers.add(session.sessionManager);
    active.messages_before=session.messages.length;active.tools=session.getActiveToolNames();
    active.session_persisted=session.sessionManager.isPersisted?.()??session.sessionManager.persist;
    assert(active.messages_before===0 && active.tools.length===0);
    let invocations=0;
    session.agent.streamFunction=(selected,context,options)=>{
      assert(++invocations===1);
      active.context_roles=context.messages.map(message=>message.role);
      active.option_metadata_keys=Object.keys(options).filter(key=>options[key]!==undefined);
      assert(context.messages.filter(message=>message.role==='user').length===1);
      assert(!context.messages.some(message=>message.role==='assistant'||message.role==='toolResult'));
      return runtime.streamSimple(selected,context,{...options,maxTokens:768,maxRetries:0,timeoutMs:45000,
        cacheRetention:'none',samplingParams:{service_tier:'default',max_output_tokens:768,reasoning:{effort:'none'},store:false}});
    };
    await session.prompt(JSON.stringify(entry.request));
    const last=session.messages.filter(message=>message.role==='assistant').at(-1);
    active.last_stop_reason=last?.stopReason;
    active.synthetic_error_message=last?.errorMessage;
    active.last_message_field_names=Object.keys(last??{});
    active.sdk_invocations=invocations;active.rendered_system_prompt=session.systemPrompt;
    assert(active.fetches===1 && invocations===1);
    const developer=active.body.input.find(message=>message.role==='developer');assert(developer);
    assert(developer.content.includes('<cwd>'));
    assert(!active.body.text?.format && !active.body.response_format && !active.body.tools?.length && !active.body.previous_response_id);
    const user=active.body.input.find(message=>message.role==='user');
    const userText=typeof user.content==='string'?user.content:user.content.filter(part=>part.type==='input_text').map(part=>part.text).join('');
    assert.deepEqual(JSON.parse(userText),entry.request);
    active.user_payload_exactly_preserved=true;
    await rawWrite(path.join(out,entry.label+'.reconstructed_http_body.json'),JSON.stringify(active.body,null,2)+'\n');
    const {body,...metadata}=active;probes.push(metadata);
  }finally{session.dispose();active=undefined;}
}
assert(socketAttempts===0 && fetchCalls===cases.length && sessionManagers.size===cases.length);
const result={status:'PASS_OFFLINE_REAL_SDK_SERIALIZATION',real_api_calls:0,network_socket_attempts:socketAttempts,
  local_stub_fetches:fetchCalls,all_session_managers_distinct:sessionManagers.size===cases.length,
  credential:'dummy only; actual auth file reads forbidden',model:{id:model.id,provider:model.provider,api:model.api,baseUrl:model.baseUrl},
  probes,files_read:[...readPaths].sort(),writes:[...writePaths].sort(),
  caveat:'Reconstruction with current installed code/catalog. HTTP statuses and request IDs in this probe are SYNTHETIC, not recovered historical error data.'};
await rawWrite(path.join(out,'offline_wire_probe.json'),JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify({status:result.status,real_api_calls:0,socket_attempts:socketAttempts,local_stub_fetches:fetchCalls,
  input_roles:probes.map(row=>row.context_roles)},null,2));
