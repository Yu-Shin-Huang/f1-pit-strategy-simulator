// Local-only by default. --live permits at most one bounded Luna completion.
// No global Pi settings, environment files, or credentials are written.
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';

const live = process.argv.includes('--live');
const root = process.cwd();
const output = path.join(root, 'reports/pi_preflight');
const envRoot = process.env.PI_ENV_ROOT ?? path.join(os.homedir(), 'miniforge3/envs/pi_agent');
const pkg = path.join(envRoot, 'lib/node_modules/@earendil-works/pi-coding-agent');
const ai = path.join(pkg, 'node_modules/@earendil-works/pi-ai/dist');
const agentDir = path.join(output, 'runtime');
await fs.mkdir(agentDir, {recursive: true});
let secret = '';
let sessions = [];
let calls = 0;
let requests = 0;
const nativeFetch = globalThis.fetch;
globalThis.fetch = async (input, options) => {
  const url = new URL(typeof input === 'string' || input instanceof URL ? input : input.url);
  assert(live && url.origin === 'https://api.openai.com' && url.pathname === '/v1/responses',
    'Only the explicitly enabled OpenAI Responses test is permitted');
  assert(++requests <= 1, 'No second HTTP request permitted');
  return nativeFetch(input, options);
};

try {
  const {createAgentSession, createExtensionRuntime, ModelRuntime, SessionManager, SettingsManager} =
    await import(pathToFileURL(path.join(pkg, 'dist/index.js')));
  const {InMemoryCredentialStore} = await import(pathToFileURL(path.join(ai, 'auth/credential-store.js')));
  const {InMemoryModelsStore} = await import(pathToFileURL(path.join(ai, 'models-store.js')));
  const credential = JSON.parse(await fs.readFile(path.join(os.homedir(), '.pi/agent/auth.json'), 'utf8')).openai;
  assert(credential?.type === 'api_key' && typeof credential.key === 'string');
  secret = credential.key;
  const credentials = new InMemoryCredentialStore();
  await credentials.modify('openai', () => credential);
  const store = new InMemoryModelsStore();
  const catalog = JSON.parse(await fs.readFile(path.join(os.homedir(), '.pi/agent/models-store.json'), 'utf8'));
  await store.write('openai', catalog.openai);
  const runtime = await ModelRuntime.create({credentials, modelsStore: store,
    modelsPath: null, allowModelNetwork: false});
  const model = runtime.getModel('openai', 'gpt-6-luna');
  assert(model && model.api === 'openai-responses');
  const loader = team => ({
    getExtensions: () => ({extensions: [], errors: [], runtime: createExtensionRuntime()}),
    getSkills: () => ({skills: [], diagnostics: []}), getPrompts: () => ({prompts: [], diagnostics: []}),
    getThemes: () => ({themes: [], diagnostics: []}), getAgentsFiles: () => ({agentsFiles: []}),
    getSystemPrompt: () => `You are isolated racing team ${team}. Return only the requested JSON.`,
    getSystemPromptSource: () => undefined, getAppendSystemPrompt: () => [],
    getAppendSystemPromptSources: () => [], extendResources: () => {}, reload: async () => {},
  });
  for (let team = 1; team <= 3; team++) {
    const {session} = await createAgentSession({cwd: root, agentDir, modelRuntime: runtime,
      model, thinkingLevel: 'off', tools: [], noTools: 'all', resourceLoader: loader(team),
      sessionManager: SessionManager.inMemory(root),
      settingsManager: SettingsManager.inMemory({compaction: {enabled: false},
        retry: {enabled: false, maxRetries: 0}, cacheWarming: 'off'})});
    assert.equal(session.getActiveToolNames().length, 0);
    assert.equal(session.messages.length, 0);
    assert(session.systemPrompt.includes(`team ${team}`));
    session.agent.streamFunction = (selected, context, options) => {
      assert(live && ++calls <= 1, 'At most one live completion permitted');
      assert.equal(selected.id, 'gpt-6-luna');
      assert(JSON.stringify(context).length < 4000, 'Input exceeds preflight budget');
      return runtime.streamSimple(selected, context, {...options, maxTokens: 128,
        maxRetries: 0, timeoutMs: 15000, cacheRetention: 'none',
        samplingParams: {max_output_tokens: 128, reasoning: {effort: 'none'}, store: false}});
    };
    sessions.push(session);
  }
  assert(new Set(sessions.map(s => s.agent)).size === 3);
  assert(new Set(sessions.map(s => s.sessionManager)).size === 3);
  let response;
  if (live) {
    const timer = setTimeout(() => void sessions[0].abort(), 20000);
    try {
      await sessions[0].prompt('Return exactly this JSON: {"ready":true,"pace":"Normal","pit":null}');
    } finally { clearTimeout(timer); }
    const message = sessions[0].messages.filter(m => m.role === 'assistant').at(-1);
    assert(message && !['error', 'aborted'].includes(message.stopReason), 'Provider did not complete successfully');
    const text = message.content.filter(c => c.type === 'text').map(c => c.text).join('');
    assert.deepEqual(JSON.parse(text), {ready: true, pace: 'Normal', pit: null});
    assert(sessions[1].messages.length === 0 && sessions[2].messages.length === 0);
    response = {model: message.model, provider: message.provider, json: JSON.parse(text),
      usage: message.usage, stopReason: message.stopReason};
  }
  const result = {live, api_completion_calls: calls, http_requests: requests,
    provider: 'openai', model: model.id, sessions: 3, separate_agents_and_memories: true,
    active_tools: [], project_context_discovery: false, max_output_tokens: 128,
    automatic_retries: 0, compaction: false, response,
    pricing: {input_per_million_usd: .10, output_per_million_usd: .50,
      source: 'https://developers.openai.com/api/docs/models/gpt-6-luna'},
    note: 'SDK smoke test only; simulator observation/action adapter and full isolation tests remain Phase 7 work.'};
  await fs.writeFile(path.join(output, live ? 'live_smoke_test.json' : 'offline_sessions.json'), JSON.stringify(result, null, 2)+'\n');
  console.log(JSON.stringify(result, null, 2));
} catch (error) {
  const message = String(error?.message ?? error).replaceAll(secret || '\0', '[redacted]').slice(0, 500);
  console.error(JSON.stringify({success: false, name: error?.name, message, api_completion_calls: calls, http_requests: requests}));
  process.exitCode = 1;
} finally {
  for (const session of sessions) session.dispose();
}
