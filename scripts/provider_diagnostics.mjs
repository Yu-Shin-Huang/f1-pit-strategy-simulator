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
  diagnostic.headers=Object.fromEntries(['x-request-id','retry-after','openai-processing-ms']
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
