# Felix rehearsal results

[Try the live chat](https://harshit-0018.github.io/foley-and-co/#felix) · [Architecture](ARCHITECTURE.md#how-felix-answers-in-the-browser) · [Desktop](demo/felix-1280.webp) · [Mobile](demo/felix-375.webp)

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

## Checks run on December 23, 2026

| Check | Result | Reproduce from the project root |
| --- | --- | --- |
| Story behavior and candidate checks | 12 passed, including all five genres | `node --test frontend/story.test.mjs` |
| Existing studio suite | 94 unit tests passed, plus socket, isolation and client checks | `python verify.py` |
| Browser chat | 375 and 1280 px passed, including simulated dictation, read-aloud, reset and blocked-worker recovery | `python felix_check.py` |
| Offline player | All five tracks passed at both widths | `python gallery_check.py` |
| Recording and export | Both widths passed with a synthetic mic and WAV export | `python remix_check.py` |

Use Chromium and Playwright as described in the [browser setup](README.md#browser-regression). For chat and remix tests serve `demo/` with `python -m http.server 8989 --bind 127.0.0.1 --directory demo` in another shell. Set `ROOM_URL` to the published site to exercise Pages. Set `CHECK_MODEL=1` to run the desktop model test. It downloads about 200 MB on a cold load.

The tests exercise browser viewports and simulated voice APIs. Physical phone audio, real speech recognition and live phone calls were outside this run. A passing generation test verifies that a response was produced and labeled. It cannot assess whether a joke lands.

## Open-ended AI sample

These are the unedited replies from a local Chromium run using the real SmolLM2 worker, after switching to comedy and clearing chat.

**Visitor** — What is inside the judge’s pocket?

**Felix · AI** — Inside the judge’s pocket is a small box containing a few pieces of paper and a piece of paper with a photograph of the mayor.

**Visitor** — What happens next?

**Felix · AI** — Just then, the judge calls out "The Mayor has been arrested."

In the first trial the model described the judge’s gloves and shirt instead of answering the question. The worker now starts location questions like this with the requested container and lets the model supply the contents. The answer is more direct, though it repeats “piece of paper.” The model can still invent details or miss a cue. For a repeatable walkthrough, follow the story desk example above.

## Public deployment verification

[Pages build 6a8d2fd](https://github.com/Harshit-0018/foley-and-co/commit/6a8d2fd189fafea9ca29c645fd99415ab17cbad5) served the same player bundle and worker bytes as the tested local build. The published chat passed at 375 and 1280 px. The desktop model produced both answers above again on Pages. Public recording, playback, restoration and WAV download passed at both widths using a simulated microphone. The separate local studio passed its demo at 320, 375 and 1280 px and exported 15.0475-second WAVs at both tested recording widths.
