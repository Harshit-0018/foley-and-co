# The listening room

Run `npm ci` and `npm run build` here with Node 22. Commit the generated demo/room.js with source changes. The player and studio tips need no CDN or API key. If the MP3s change, run python peaks.py before building to regenerate waveform data. Keep scenes.js ahead of room.js in the page.

From the repository root run `python -m http.server 8989 --bind 127.0.0.1 --directory demo`. In a second shell run `python remix_check.py` with Playwright Chromium installed. Run `python gallery_check.py` separately for the offline tracks. Publish the contents of demo/ at the Pages root, keeping the MP3s beside index.html.

## What happens when you record

After permission, MediaRecorder captures two seconds. The browser stops the mic, trims the lead-in, fits the take to the one-second cue, then mixes a separate WAV for each story. The dialogue and waveform overview are from the original tracks. Restore original releases the temporary audio URLs. Refreshing clears the take. Only the download button saves a copy.

## Design and sources

The five sleeve illustrations are original SVG in Sleeve.jsx. React Bits [ClickSpark](https://github.com/DavidHDev/react-bits/tree/main/src/content/Animations/ClickSpark) is installed as source and used on the play button. The [Unsloth Studio frontend](https://github.com/unslothai/unsloth/tree/main/studio/frontend) inspired keyboard hints and motion preferences. These controls are independently implemented. No Unsloth code, weights or training runtime are bundled.

Fraunces, DM Sans and Caveat are served locally. See [notices](../demo/NOTICE.txt) for fonts, React and React Bits including its Commons Clause.

## Felix in the listening room

Include demo/model-cache.js and demo/felix-worker.js with the deployed files. The React panel handles genre changes, cue status and sound recipes locally. Choosing Enable AI starts a module worker. It loads [Transformers.js 3.7.6](https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.7.6/dist/transformers.min.js) and ONNX Runtime Web from jsDelivr, plus one model from Hugging Face. The default [Qwen2.5 0.5B Instruct](https://huggingface.co/onnx-community/Qwen2.5-0.5B-Instruct) uses q8 weights (512 MB). [SmolLM2 135M Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct) uses q4 weights (182 MB). Allow additional memory for inference. The browser may cache assets, but limited cache storage can mean a fresh download on a later visit.

The worker returns a candidate answer for review using the active script and up to three recent exchanges. Short Qwen continuation requests use the genre and last answer. The UI labels supplied opening phrases with **+ cue** and rejects a cue without a complete model contribution. The story desk works independently. See [architecture](../ARCHITECTURE.md#how-felix-answers-in-the-browser). Run `node --test frontend/story.test.mjs` from the repository root for the story checks. Cancel or turn off terminates it. Clear chat drops the conversation. Voice features are optional browser services and may involve remote processing. The chat receives no microphone samples. It does not make telephone calls or rewrite the recorded narration.

With the static server running, use `python felix_check.py` for simulated dictation, speech output, scene switching and blocked-worker recovery. Set CHECK_MODEL=1 to download the model and exercise two real turns in Chromium. Add `FELIX_MODEL=light` for SmolLM2. The test checks the actual engine label and the original repetition regression.


### First and return visits

Run `python instant_check.py` with the static server running for fresh and repeat visits, model request checks and simulated built-in browser API states. Run `python model_cache_check.py` for a **real Qwen download** in a temporary browser profile. This test requires sufficient disk and RAM, blocks ONNX downloads on reload, generates a reply with saved weights and removes them. The instant route is independent of this optional download.
