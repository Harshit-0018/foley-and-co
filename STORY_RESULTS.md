# Felix rehearsal results

[Try the live chat](https://harshit-0018.github.io/foley-and-co/#felix) · [Architecture](ARCHITECTURE.md#how-felix-answers-in-the-browser) · [Desktop](demo/felix-1280.webp) · [Mobile](demo/felix-375.webp)

## Performed endings

[Phase 10 live build](https://github.com/Harshit-0018/foley-and-co/commit/8e9814ec4efcec0b4f5d5fcef4fadee76241969d) · December 24, 2026

Play **The Great Egg Heist**, then select **B · After dark** and **Hear ending**. The judge’s breakfast becomes a clue about the empty chair. Record two quick taps, pause and tap once more to direct the darker cut. Your sound stays in the mix when switching between endings.

| Test | Observed result |
| --- | --- |
| Published page, 375 and 1280 px | Delayed third tap selected B. Switching cuts during playback kept the cue position. Both endings were selectable across five plays. The exported space-dark WAV decoded at 24 kHz. |
| Chat and playback | “Make it darker” selected B and the playback button reached the matching reveal. “Less scary” restored A. Dictation and read-aloud were simulated. |
| Audio files | All ten MP3s decoded. Each pair has three shared knocks and different reveal audio. No decoded sample reached full scale. |
| Local regressions | 94 Python unit tests and 20 JavaScript tests passed. Offline playback passed at 375 and 1280 px. Studio entrance also passed at 320 px. |
| Phone rehearsal | Signed gateway, one-call pilot, loopback socket and paced audio checks passed with fixtures. No carrier call was made. These tests do not measure end-to-end Twilio latency. |

Run `python cuts_check.py`, `node --test frontend/*.test.mjs`, `python verify.py` and `python phone_preflight.py` after installing their dependencies. With `python serve_demo.py` running in another terminal, run `python remix_check.py`, `python felix_check.py` and `python instant_check.py`. Use the range-capable server for seeking. The browser checks use simulated microphones and viewport sizes. Physical devices, noisy rooms and live phone calls require separate checks.

## Instant start and saved weights

The [instant-start release](https://github.com/Harshit-0018/foley-and-co/commit/81c0d88fdedcddb53407443e41c24825b8c0ac1d) passed the following checks on GitHub Pages.

| Check | Result |
| --- | --- |
| First visit and reload | No requests to the AI worker, Hugging Face or jsDelivr during the instant flow. Tested at 375 and 1280 px. |
| Browser AI detection | Simulated available, downloadable and missing browser API states passed. The downloadable state never started a model session. A native browser AI model was not available for real inference in the test environment. |
| Existing features | Chat, cancellation, unavailable model recovery, synthetic microphone recording, playback and WAV download passed at both widths. |
| Real Qwen reload | The initial transfer logged two ONNX requests including a redirect. A full reload with ONNX requests blocked logged zero. The saved model answered “Inside the judge’s pocket is the egg.” Removing saved files passed. |
| Local regression | 94 studio tests and 15 story checks passed. |

[Instant checks](instant_check.py) and [Qwen cache checks](model_cache_check.py) are separate so the default path never needs a model. In the local cache test Chromium reported 519,338,023 bytes of IndexedDB usage. The browser may evict this data. Saving weights avoids repeating the large transfer. Initializing the model still takes time and may require fetching the runtime.

A separate cache run with “What is inside the piano?” also loaded the weights without a new transfer. The reply review rejected the generated draft and the UI showed the labeled story desk fallback. Cached inference still has the same model quality limitations.

## Browser model comparison

Select **Comedy**, open **Talk to Felix**, clear chat and enable the model. Ask “What is inside the judge’s pocket?” followed by “What happens next?” The same two questions exposed the earlier repeated phrase in the sample below.

The worker supplies “Inside the judge’s pocket is” from the question. For the Qwen follow-up, it supplies a Foley cue derived from the scene and last reply. The model writes the rest. The results below include the openings exactly as shown to the visitor.

### Qwen2.5 0.5B, default option

> Inside the judge’s pocket is the egg.

> With a sharp crack, the egg hatches. Out pops the shell and out comes the delicious treasure!

The supplied continuation ends at “Out pops”. The model supplied “the shell and out comes the delicious treasure!” The exchange stays with the same prop and avoids the previous repeated wording. The payoff is still vague. This is one comparison in the comedy scene, not a general model benchmark.

### SmolLM2 135M, smaller option

> Inside the judge’s pocket is a small, shiny object that catches the eye: a piece of paper with an envelope on it. It reads "The Great Eggs".

> As the man looked up at the newspaper, he saw the name "Eddie" scribbled on the front cover. His eyes widened as he realized the story was real – his first egg was stolen by the great egg heist!

The exact loop disappeared, but this version jumps from an envelope to a newspaper. The smaller option can lose the thread. Both models run on the visitor’s device. Chromium reported that it could not cache the larger model during testing. Future visits may download the weights again.

### Upgrade checks

[Verified Pages build](https://github.com/Harshit-0018/foley-and-co/commit/001e9af2fc5b90e257edf80870c5f0f13a2907b8) served the same player and worker bytes as the local build. The public desktop run reproduced both Qwen replies above. Both 375 px and 1280 px passed public recording, playback and WAV download with a synthetic mic. The mobile-width chat test exercised cancellation and failure recovery without fetching weights.

The local run passed 15 conversation and reply checks, 94 studio unit tests and the existing socket and client checks. Chromium ran the player, model selection, cancellation, blocked download recovery, recording and WAV export at 375 and 1280 px. Both real models ran at desktop width. The checks include the old “pieces of paper” loop, a question echoed back in place of a continuation and rejection of a supplied cue without a complete model contribution.

## What changed in the mayor scene

In the earlier public run, “Give the mayor a funny name” produced “The Mayor was a bit puzzled by the name.” He never got one. The same request now goes to the story desk, with a name that carries into the next line.

| Visitor | Felix in the browser |
| --- | --- |
| Give the mayor a funny name. | Mayor Benedict Scramble. That’s the name on the breakfast receipt. |
| What does he do next? | Mayor Benedict Scramble bangs a teaspoon like a gavel. A bit of toast falls out of the official hat. |
| Call him Oliver | Right, Oliver it is. Let’s hear what happens after the knocks. |
| Switch to fantasy, then ask what happens next | Sir Steep raises a teaspoon for a lance. The dragon lowers one enormous eyelid for a shield. |
| Switch back to comedy, then say “Go on” | Oliver bangs a teaspoon like a gavel. A bit of toast falls out of the official hat. |
| Make it darker | The receipt lists two breakfasts. The chair beside the mayor is empty, but somebody is still chewing. |
| Less scary | The jury sentences the mayor to a month of washing up. Twelve hens slide their plates forward at once. |

These are authored lines selected by the current scene and conversation state. Clear chat restores the original cast. The five recorded plays keep their existing soundtracks.

## Original story desk checks on December 23, 2026

| Check | Result | Reproduce from the project root |
| --- | --- | --- |
| Story behavior and candidate checks | 12 passed, including all five genres | `node --test frontend/story.test.mjs` |
| Existing studio suite | 94 unit tests passed, plus socket, isolation and client checks | `python verify.py` |
| Browser chat | 375 and 1280 px passed, including simulated dictation, read-aloud, reset and blocked-worker recovery | `python felix_check.py` |
| Offline player | All five tracks passed at both widths | `python gallery_check.py` |
| Recording and export | Both widths passed with a synthetic mic and WAV export | `python remix_check.py` |

Use Chromium and Playwright as described in the [browser setup](README.md#browser-regression). For chat and remix tests serve `demo/` with `python serve_demo.py` in another shell. Set `ROOM_URL` to the published site to exercise Pages. Set `CHECK_MODEL=1` to run the desktop model test. It downloads about 540 MB on a cold load by default. Use `FELIX_MODEL=light` for the 200 MB option.

The tests exercise browser viewports and simulated voice APIs. Physical phone audio, real speech recognition and live phone calls were outside this run. A passing generation test verifies that a response was produced and labeled. It cannot assess whether a joke lands.

## Earlier SmolLM2 sample before the upgrade

These are the unedited replies from a local Chromium run using the real SmolLM2 worker, after switching to comedy and clearing chat.

**Visitor** — What is inside the judge’s pocket?

**Felix · AI** — Inside the judge’s pocket is a small box containing a few pieces of paper and a piece of paper with a photograph of the mayor.

**Visitor** — What happens next?

**Felix · AI** — Just then, the judge calls out "The Mayor has been arrested."

In the first trial the model described the judge’s gloves and shirt instead of answering the question. The worker now starts location questions like this with the requested container and lets the model supply the contents. The answer is more direct, though it repeats “piece of paper.” The model can still invent details or miss a cue. For a repeatable walkthrough, follow the story desk example above.

## Earlier public deployment verification

[Pages build 6a8d2fd](https://github.com/Harshit-0018/foley-and-co/commit/6a8d2fd189fafea9ca29c645fd99415ab17cbad5) served the same player bundle and worker bytes as the tested local build. The published chat passed at 375 and 1280 px. The desktop model produced both answers above again on Pages. Public recording, playback, restoration and WAV download passed at both widths using a simulated microphone. The separate local studio passed its demo at 320, 375 and 1280 px and exported 15.0475-second WAVs at both tested recording widths.
