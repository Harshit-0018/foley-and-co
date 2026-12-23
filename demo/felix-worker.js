// Only model assets are fetched. All generation takes place in this worker.
let writer
onmessage=async ({data})=>{
  try{
    if(data.load){
      const {pipeline,env}=await import('https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.7.6/dist/transformers.min.js')
      env.allowLocalModels=false
      env.backends.onnx.wasm.numThreads=1
      const model=await pipeline('text-generation','HuggingFaceTB/SmolLM2-135M-Instruct',{
        device:'wasm',dtype:'q4',progress_callback:p=>{
          if(p.status==='progress'&&p.file.endsWith('.onnx')) postMessage({mb:Math.floor(p.loaded/1048576)})
        }
      })
      writer=async messages=>{
        // Start direct answers in the right place, then let the model supply the detail.
        const question=messages.at(-1).content
        const inside=question.match(/^what(?: is|['’]s) (?:in|inside) (.{2,55})[?]$/i)
        const lead=inside?'Inside '+inside[1]+' is':/^what happens next[?]?$/i.test(question)?'Just then,':''
        const prompt=model.tokenizer.apply_chat_template(messages,{tokenize:false,add_generation_prompt:true})+lead
        const result=await model(prompt,{max_new_tokens:46,do_sample:false,repetition_penalty:1.12,return_full_text:false})
        return (lead+' '+result[0].generated_text.trim()).trim()
      }
      postMessage({ready:true})
    }else{
      const text=await writer(data.messages)
      postMessage({text})
    }
  }catch(e){console.warn('Felix worker',e.message);postMessage({failed:true})}
}
