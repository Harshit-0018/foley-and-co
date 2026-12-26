import {modelCache} from './model-cache.js'
// Only model assets are fetched. All generation takes place in this worker.
let writer
onmessage=async ({data})=>{
  try{
    if(data.load){
      const {pipeline,env}=await import('https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.7.6/dist/transformers.min.js')
      env.allowLocalModels=false
      env.useBrowserCache=false
      env.useCustomCache=true
      env.customCache=modelCache(cache=>postMessage({cache}))
      env.backends.onnx.wasm.numThreads=1
      const light=data.model==='light'
      const id=light?'HuggingFaceTB/SmolLM2-135M-Instruct':'onnx-community/Qwen2.5-0.5B-Instruct'
      const model=await pipeline('text-generation',id,{
        device:'wasm',dtype:light?'q4':'q8',progress_callback:p=>{
          if(p.status==='progress'&&p.file.endsWith('.onnx')) postMessage({mb:Math.floor(p.loaded/1000000)})
        }
      })
      writer=async (messages,genre,radioLead)=>{
        // Start direct answers in the right place, then let the model supply the detail.
        const question=messages.at(-1).content
        const inside=question.match(/^what(?: is|['’]s) (?:in|inside) (.{2,55})[?]$/i)
        const continuation=/^(what happens next|continue|go on|then what|and then)[?.!]?$/i.test(question)
        if(continuation&&light){
          messages.at(-1).content='Continue the scene from your last line. Show a new action involving that detail and a sound we can hear. Write one vivid sentence, no questions.'
        }
        // Give short continuations an audible starting point instead of recapping the setup.
        const cues={mystery:'A single piano note rings out and',comedy:'A hen slams down the gavel and',
          fantasy:'With a clink of porcelain, the knight',western:'The whistle blows and',space:'A beep from the parcel makes'}
        const last=messages.at(-2)?.content||''
        const cue=genre==='comedy'&&/\ban? egg\b|\bthe egg\b/i.test(last)?'With a sharp crack, the egg hatches. Out pops':cues[genre]
        const lead=radioLead||(inside?'Inside '+inside[1]+' is':continuation&&!light&&cue&&!last.includes(cue)?cue:'')
        if(continuation&&!light){
          messages=[{role:'system',content:'You write funny radio plays for children. Finish a sentence with a surprising detail. Keep it short.'},{role:'user',content:'Write the next line of a '+genre+' scene. The previous line was: '+last}]
        }
        if(light)messages[0].content='You are Felix. Answer in one short sentence. '+messages[0].content.split('Current scene: ').pop()
        const prompt=model.tokenizer.apply_chat_template(messages,{tokenize:false,add_generation_prompt:true})+lead
        const result=await model(prompt,{max_new_tokens:radioLead?25:48,do_sample:false,repetition_penalty:1.12,no_repeat_ngram_size:light?2:3,return_full_text:false})
        const generated=result[0].generated_text.trim()
        const text=generated?(lead+' '+generated).trim():''
        return {text,lead}
      }
      postMessage({ready:true})
    }else{
      postMessage(await writer(data.messages,data.genre,data.radioLead))
    }
  }catch(e){console.warn('Felix worker',e.message);postMessage({failed:true})}
}
