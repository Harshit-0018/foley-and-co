// Only model assets are fetched. All generation takes place in this worker.
let writer
onmessage=async ({data})=>{
  try{
    if(data.load){
      const {pipeline,env,TextStreamer}=await import('https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.7.6/dist/transformers.min.js')
      env.allowLocalModels=false
      env.backends.onnx.wasm.numThreads=1
      const model=await pipeline('text-generation','HuggingFaceTB/SmolLM2-135M-Instruct',{
        device:'wasm',dtype:'q4',progress_callback:p=>{
          if(p.status==='progress'&&p.file.endsWith('.onnx')) postMessage({mb:Math.floor(p.loaded/1048576)})
        }
      })
      writer=async messages=>{
        const streamer=new TextStreamer(model.tokenizer,{skip_prompt:true,skip_special_tokens:true,
          callback_function:part=>postMessage({part})})
        const result=await model(messages,{max_new_tokens:54,do_sample:false,repetition_penalty:1.13,streamer})
        const answer=result[0].generated_text.at(-1).content.trim()
        const complete=answer.match(/^.*?[.!?]+["’”']?(?=\s|$)(?:\s+.*?[.!?]+["’”']?(?=\s|$))?/s)
        return complete?.[0] || (answer ? answer+'…' : '')
      }
      postMessage({ready:true})
    }else{
      const text=await writer(data.messages)
      if(!text)throw Error('Empty completion')
      postMessage({text})
    }
  }catch(e){console.warn('Felix worker',e.message);postMessage({failed:true})}
}
