// Offline fixtures only: no credentials, Pi runtime or actual fetch calls.
import assert from 'node:assert/strict';
import net from 'node:net';
import {inspectHttp,redact} from './provider_diagnostics.mjs';
net.Socket.prototype.connect=function(){throw new Error('NETWORK FORBIDDEN');};
globalThis.fetch=()=>{throw new Error('FETCH FORBIDDEN');};
const body=JSON.stringify({error:{code:'invalid_prompt',type:'invalid_request_error',message:'sk-dummy-secret Bearer dummy'}});
const response=new Response(body,{status:400,headers:{'x-request-id':'offline-request','authorization':'secret'}});
const info={};await inspectHttp(response,info,'sk-dummy-secret');
assert.equal(info.http_status,400);assert.equal(info.request_id,'offline-request');
assert.equal(info.error_code,'invalid_prompt');assert(!info.body.includes('dummy-secret'));
assert(!info.headers.authorization);assert.equal(await response.text(),body);
const large=new Response('x'.repeat(20000),{status:503,headers:{'retry-after':'2'}});
const bounded={};await inspectHttp(large,bounded);assert(bounded.body.length<=2048);
assert.equal((await large.text()).length,20000);assert.equal(bounded.retry_after_seconds,'2');
const success={};await inspectHttp(new Response('success',{status:200}),success);
assert.equal(success.http_status,200);assert(!success.body);
assert.equal(redact('Bearer xyz sk-other-key'), '[redacted] [redacted]');
console.log('PASS: HTTP provenance, redaction, bounded clone, original stream preserved; API calls=0');
