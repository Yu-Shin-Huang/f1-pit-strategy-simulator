// No SDK imports or network side effects. Shared with offline fixture tests.
export function redact(value, secret='') {
  let text=String(value);
  if(secret) text=text.replaceAll(secret,'[redacted]');
  return text.replace(/Bearer\s+[^\s"\\]+|sk-[A-Za-z0-9_-]+/gi,'[redacted]');
}
export async function inspectHttp(response, diagnostic, secret='') {
  diagnostic.http_status=response.status;
  diagnostic.request_id=response.headers.get('x-request-id');
  diagnostic.retry_after_seconds=response.headers.get('retry-after');
  diagnostic.headers=Object.fromEntries(['x-request-id','retry-after','openai-processing-ms','date','content-type']
    .map(key=>[key,response.headers.get(key)]).filter(([,value])=>value!==null));
  if(!response.ok){
    // Read a bounded clone without consuming the SDK's response stream.
    const reader=response.clone().body?.getReader();
    let text='', bytes=0;
    if(reader){
      try{
        while(bytes<4096){
          const part=await reader.read(); if(part.done) break;
          const chunk=part.value.subarray(0,4096-bytes);bytes+=chunk.length;
          text+=new TextDecoder().decode(chunk);
        }
      }finally{void reader.cancel().catch(()=>{});}
    }
    diagnostic.body=redact(text,secret).slice(0,2048);
    try{
      const error=JSON.parse(text).error;
      diagnostic.error_code=redact(error?.code??'',secret).slice(0,128);
      diagnostic.error_type=redact(error?.type??'',secret).slice(0,128);
    }catch{} // Malformed/truncated bodies remain available as bounded text.
  }
}

export function captureException(error,diagnostic,secret='',layer='http-stream') {
  const item={layer,observed_at_utc:new Date().toISOString()};
  for(const [name,value] of Object.entries({name:error?.name,message:error?.message,
    code:error?.code,type:error?.type,param:error?.param,http_status:error?.status,
    request_id:error?.requestID,stack:error?.stack})){
    if(value!==undefined && value!==null)
      item[name]=typeof value==='number'?value:redact(value,secret).slice(0,name==='stack'?1536:2048);
  }
  diagnostic.sdk_exceptions??=[];
  if(diagnostic.sdk_exceptions.length<4)diagnostic.sdk_exceptions.push(item);
}

function recordFrame(frame,diagnostic,secret) {
  let name='',data=[];
  for(const line of frame.split('\n')){
    if(line.startsWith('event:'))name=line.slice(6).trim();
    if(line.startsWith('data:'))data.push(line.slice(5).replace(/^ /,''));
  }
  const text=data.join('\n');
  if(!text || text==='[DONE]')return;
  let event;
  try{event=JSON.parse(text);}catch{return;}
  const type=event.type||name||(event.error?'error':'');
  const response=event.response;
  if(response?.id)diagnostic.response_id=redact(response.id,secret).slice(0,256);
  if(!['error','response.failed','response.incomplete'].includes(type) && !event.error)return;
  const error=response?.error??event.error??(type==='error'?event:null);
  const incomplete=response?.incomplete_details?.reason;
  const clean=redact(text,secret);
  const item={event_type:type,observed_at_utc:new Date().toISOString(),
    raw_event:clean.slice(0,4096),raw_event_truncated:clean.length>4096};
  if(error?.code)item.error_code=redact(error.code,secret).slice(0,256);
  if(error?.message)item.error_message=redact(error.message,secret).slice(0,2048);
  if(incomplete)item.incomplete_reason=redact(incomplete,secret).slice(0,256);
  if(response?.status)item.response_status=response.status;
  if(response?.id)item.response_id=response.id;
  diagnostic.stream_events??=[];
  if(diagnostic.stream_events.length<8)diagnostic.stream_events.push(item);
  else diagnostic.stream_events_truncated=true;
  diagnostic.stream_error=JSON.stringify(item).slice(0,4096);
  if(item.error_code)diagnostic.error_code=item.error_code;
  if(item.error_message)diagnostic.error_message=item.error_message;
  if(item.incomplete_reason)diagnostic.incomplete_reason=item.incomplete_reason;
}

export function observeHttpStream(response,diagnostic,secret='') {
  if(!response.body || !(response.headers.get('content-type')||'').includes('text/event-stream'))return response;
  const decoder=new TextDecoder();
  let frame='',discard=false,cr=false;
  function consume(text){
    // Normalize CR/LF across arbitrary byte chunks only in the observer.
    for(let char of text){
      if(cr){cr=false;if(char==='\n')continue;}
      if(char==='\r'){char='\n';cr=true;}
      if(discard){
        frame=(frame+char).slice(-2);
        if(frame==='\n\n'){discard=false;frame='';}
        continue;
      }
      frame+=char;
      if(frame.endsWith('\n\n')){recordFrame(frame,diagnostic,secret);frame='';}
      else if(frame.length>65536){
        diagnostic.oversized_stream_frames=(diagnostic.oversized_stream_frames||0)+1;
        discard=true;frame=frame.slice(-2);
      }
    }
  }
  const observer=new TransformStream({
    transform(chunk,controller){
      try{consume(decoder.decode(chunk,{stream:true}));}
      catch(error){captureException(error,diagnostic,secret,'diagnostic-observer');}
      controller.enqueue(chunk); // Identical original bytes; never rewrite SDK input.
    },
    flush(){
      try{consume(decoder.decode());if(frame&&!discard)recordFrame(frame,diagnostic,secret);}
      catch(error){captureException(error,diagnostic,secret,'diagnostic-observer');}
      diagnostic.stream_ended_at_utc=new Date().toISOString();
    },
  });
  return new Response(response.body.pipeThrough(observer),{
    status:response.status,statusText:response.statusText,headers:response.headers});
}

export function installSdkExceptionCapture(Stream,getDiagnostic,secret='') {
  const original=Stream.fromSSEResponse;
  Stream.fromSSEResponse=function(...args){
    const result=original.apply(this,args);
    const iterator=result.iterator;
    result.iterator=async function*(){
      try{yield* iterator.call(this);}
      catch(error){captureException(error,getDiagnostic(),secret,'openai-sdk-stream');throw error;}
    };
    return result;
  };
  return ()=>{Stream.fromSSEResponse=original;};
}
