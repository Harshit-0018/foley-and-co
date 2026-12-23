# Foley & Co.

**Make a sound. Change the story.** You're the sound artist in Felix's radio theatre. Three knocks become the secret signal from a locked piano. Keep the recording, change the genre and the same knocks become the verdict of a jury of hens.

[Listen to the 35-second demo](https://raw.githubusercontent.com/Harshit-0018/foley-and-co/main/demo/three-knocks.mp3) · [Download the studio](https://github.com/Harshit-0018/foley-and-co/archive/refs/heads/main.zip) · [Local setup](#start-the-studio) · [Mobile view](demo/mobile.webp)

![Foley and Co. studio entrance](demo/cover.webp)

[Inbound pilot and offline checks](PHONE.md) · Live access is disabled by default.

## What to listen for

| Time | What happens | How it works |
| --- | --- | --- |
| 0:00 | The Midnight Piano | Felix times a scripted reaction to three studio knocks. |
| 0:14 | The Great Egg Heist | The same cue returns with echo and a new role in a comedy. |
| 0:27 | Ask Felix about rain | Vosk transcribes a synthetic microphone question. Local Qwen answers from a prop suggestion. |

The reel joins two browser WAV exports and a captured conversation with short pauses between excerpts. The reply uses Piper narration. Processing time is omitted. All audio was produced locally. **No live Twilio call has been tested.**

## Try it in a minute

1. [Start the studio](#start-the-studio) and select **Play the demo**. Follow the highlighted lines. The shaded interval in the waveform marks the cue.
2. Select **Try comedy + echo**. Hear the same three sounds in a different story. Press **Undo** to recover the first version.
3. If Qwen is installed, select **Ask about rain**, then **Ask about the cue**. The first reply is generated. The second recalls the cue's role from scene state. Select **Replay** to return to the play.
4. Choose **Save WAV**. For a personal take, select **Record 3 seconds** and knock twice, pause, then add a louder knock. Listen for the change in Felix's reaction.

The two-scene demo works without a microphone, model downloads or an account. **Open studio** starts a fresh session with Felix's greeting. Optional [local generation](#turn-on-local-generation) and [neural narration](#optional-neural-narration-and-phone-simulation) run on the same machine.

![The first take with a synchronized reveal and cue timeline](demo/rehearsal.webp)

### Build a three-track scene

1. Record a lead cue or choose studio knocks. Try two quick taps, then a pause and a louder third tap. Felix uses timing and relative strength. A three-second hum also works. Continuous background noise can be mistaken for a sustained cue.
2. Record **+ Ambience** and **+ Accent** separately. Ambience loops quietly and dips behind the lead. The accent plays once. Remove either layer independently. Replacing the lead clears both.
3. With Qwen enabled, type a prop and choose **Rewrite scene**. Felix asks for a new opening, reaction and ending. **Undo** restores the previous script. Felix checks for copied instructions, contradictions in beat count and missing props. When a rewrite fails these checks, a supported prop can receive a labeled **Studio adaptation** using an authored script. Otherwise the previous take stays intact. Mystery endings pair a generated action with a scripted closing beat. Listen before exporting as the small model can miss a clue.

### Earlier audio experiments

These captures document earlier versions of the studio and scripts.

#### Talk to Felix

[Hear the rain-effect conversation](https://raw.githubusercontent.com/Harshit-0018/foley-and-co/main/demo/felix.mp3)

A synthetic caller asks how to make rain. Chromium takes the microphone input, Vosk transcribes it locally, Qwen uses a studio prop suggestion to answer, and Flite speaks the reply. The sample joins the test question and the returned audio without processing pauses. The waveform below shows the response.

![Felix answering a spoken question](demo/conversation.webp)

#### Hear Felix improvise

[Red umbrella](demo/ai-375.mp3) · [Singing key](demo/ai-1280.mp3)

These two takes came from Chromium with synthetic microphone input. The opening and sound analysis are scripted. A local Qwen model wrote each final line from the scene, timing observation and a short suggestion. Flite voices read the result. The first preview above uses a scripted ending.

![Desktop rehearsal with a generated ending](demo/studio.webp)

## Track 2 · Local rehearsal

This build runs entirely on your computer after prerequisites are installed. It uses an original script library, a director with explicit commands and a small local TF-IDF nearest-neighbor genre classifier, local FFmpeg Flite voices and a simulated phone audio stream. Optional CPU generation runs via llama.cpp. No hosted AI, API key, billing integration or deployed phone number is involved. Live Twilio testing is pending.

### Start the studio

Use a little-endian machine with **Python 3.12** and **FFmpeg** on PATH. FFmpeg needs the Flite filter and the kal16, slt, awb and rms voices. Python 3.13 removed audioop. Check the tools from the extracted repository root.

```sh
python --version
ffmpeg -filters
python -m pip install -r requirements.txt
python -m uvicorn server:app --host 127.0.0.1 --port 8765
```

Open [the local studio](http://127.0.0.1:8765/). Keep the terminal open. Stop the server with Ctrl+C.

1. Select **Open studio**, then **Use studio knocks** for a microphone-free run.
2. Pick a genre or type “make it funny”. Switch from **Natural** to **Echo**, **Reverse** or **Low pitch**. The studio always processes the original cue.
3. Try **Record 3 seconds** with headphones. Leave a moment of quiet and tap twice. A sustained sound gets a different line from Felix.
4. Choose **Try ending B** to change the final line. **Replay** keeps the take number. **Save WAV** exports the latest scene locally.
5. **Stop** interrupts playback. **Erase take & reset** clears the cue and resets Felix. **End session** closes the socket.

The separate **Speak a direction** shortcut requires browser support for local recognition and an already installed US English speech pack. It requests on-device operation only. There is no download or remote speech fallback. Typed directions work independently.

### Turn on local generation

Stop the server. In the same Python 3.12 environment, install the optional CPU runtime and download the [Qwen2.5 0.5B Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) model once. The installer verifies the 491,400,032-byte file against its SHA-256 digest. Weights stay outside Git in your home directory under `.cache/foley`. Set `FOLEY_MODEL` for an alternate path to the same verified model.

```sh
python -m pip install -r requirements-ai.txt
python local_ai.py
python -m uvicorn server:app --host 127.0.0.1 --port 8765
```

Select **Open studio** and **Use studio knocks**. Type “a red umbrella” and select **Improvise ending**. You can also send “improvise a singing key” through Direct or supported on-device speech recognition. Look for **Local Qwen** and compare the closing line. Replay preserves the generated ending, Undo restores the prior take, and a new cue drops old takes.

Only the script context and short suggestion enter the local model. No microphone samples are sent to a provider. Generation is limited to one session at a time. If busy, missing or unable to produce usable prose after two attempts, the studio keeps the previous version. Model output can be inconsistent. Review the line before sharing it.

### Set up conversational voice

Use Python 3.12 and FFmpeg with Flite as above. Run these commands from the project root with the server stopped. The first setup downloads dependencies, the Qwen model and a roughly 40 MB English [Vosk model](https://alphacephei.com/vosk/models). Already installed models are reused.

```sh
python -m pip install -r requirements-voice.txt
python local_ai.py
python speech.py
python -m uvicorn server:app --host 127.0.0.1 --port 8765
```

The model directories default to `~/.cache/foley`. To use an existing extracted Vosk directory set `FOLEY_SPEECH_MODEL` to its path. Keep both models outside the public repository. Runtime inference stays on the machine with no API keys or metered service.

1. Start a rehearsal. Pick **Use studio knocks** or record your own cue.
2. Choose **Talk to Felix**. Ask “How can I make the sound of rain?” Pause or select **Finish speaking**. The studio shows what it heard. Alternatively type a question and choose **Ask Felix**.
3. For follow-ups, select **Hands-free**. The mic opens after each reply for up to five turns. Each turn waits up to five seconds for speech and records at most twelve seconds. Headphones help prevent feedback. **Stop**, **End hands-free** or hiding the tab stops listening. To interrupt playback, select **Talk to Felix**.
4. Use **Direct** for short studio commands and **Improvise ending** for a new closing line. Asking questions leaves the saved scene intact. **Replay** returns to the scene. **Erase take & reset** and **End session** clear conversational context.

Felix keeps up to five recent generated exchanges per connection, using the most recent ones that fit a compact prompt. Scene facts come from studio state. The model receives text and timing summaries, never microphone samples. The server transcribes one utterance at a time in memory. Speech is turn-based, not simultaneous listening while Felix talks. Short or noisy phrases may be misheard and the small model can repeat itself or miss details. Missing speech weights disable mic chat. Missing language weights leave the scripted controls available.

### Direct a scene

| Direction | Studio response |
| --- | --- |
| “Make it spooky” | The Midnight Piano |
| “Make it funny” | The Great Egg Heist |
| “Add a dragon” | A Knight in a Teacup |
| “Try a western” | High Noon Express |
| “Take me to space” | The Moon Has Mail |
| “Add an echo”, “play it backwards”, “make it deeper” | Reprocess the cue |
| “What do you remember?” | Recap the current scene and effect |
| “Change the ending” | Toggle between two endings |

Combine choices in a single take. Try “make it funny with an echo and change the ending”, then press **Undo**. Felix remembers up to eight settings changes for the current cue. Replacing or deleting a cue clears that history.

The classifier fits a small hand-written phrase collection in memory. It can suggest a genre from words like “astronaut” or “sheriff”. Close or weak matches are left unresolved. It cannot choose to record or erase. The genre classifier is separate from the optional generative model.

Timing analysis distinguishes a single impact, a rhythm and a sustained sound. It does not identify the object that produced the sound.

### How a take works

```mermaid
flowchart TD
    A[Microphone or studio cue] --> B[Local WebSocket]
    B --> C[Per-session buffer]
    C --> D[Trim and analyze timing]
    D --> E[Felix selects or generates a line]
    D --> F[Sound treatment]
    E --> G[Local Piper or Flite]
    G --> H[Scene mixer]
    F --> H
    H --> I[Playback and WAV export]
```

The browser resamples a three-second clip to 8 kHz mono. It sends 20 ms μ-law frames over loopback. The server mixes the cue into the narration and returns a batch of audio frames with a playback marker. Request IDs prevent delayed responses from restarting a cancelled take.

- **director.py** contains the persona, dialogue rules, scene library and session choices.
- **sound.py**, **foley.py** and **studio.py** handle signal processing, playback events and narration.
- **server.py** serves only the studio UI and local WebSocket. **client.js** controls the microphone, waveform, playback and WAV creation.
- The keypad simulation uses 1 for cue capture, 2 for stock knocks, 3 for replay, 4 through 8 for genres, 9 for ending, * for stop, 0 for reset and # for help. The separate phone stream uses # for voice chat.

### Verification

Stop the development server first. With Node 24 installed, run the Python suite and local socket and client checks together.

```sh
python verify.py
```

The suite exercises 94 Python tests including 120 combinations of genre, cue shape, ending and treatment, 200 synthetic timing and level variations and 500 seeded keypad actions. Integration checks cover eight isolated sessions, invalid socket input and a Node client running the page script against the actual local server. Node simulates browser controls and audio devices.

### Browser regression

With the server running in another terminal, run the following commands.

```sh
python -m pip install playwright
python -m playwright install chromium --only-shell
python browser_check.py
```

If the Playwright download is unavailable, set `CHROMIUM_PATH` to a working Chromium executable. The Phase 7 Linux run used Chromium 158. Set `REQUIRE_AI=1` to require an AI ending, layer recording, full rewrite, WAV export and layer removal. Set `CAPTURE_DIR` to an existing directory to keep screenshots and WAV files. The test exercises desktop and mobile widths with a synthetic microphone, playback, export, reset and session teardown. A mobile viewport does not validate mobile hardware.

Run `python demo_check.py` against the local server to check the guided demo at widths of 320, 375 and 1280 pixels. The test blocks microphone access, uses the keyboard, checks all four playback stages and verifies the exported audio, remix and undo. It also tests the guided Qwen exchange if loaded. Run `python make_preview.py` for a separate scripted Flite clip.

To rebuild the 35-second reel, point `CAPTURE_DIR` at an empty temporary directory. With the three models loaded, run `python demo_check.py` and `python conversation_check.py` against the local studio. Then run `python make_showreel.py PATH_TO_CAPTURE_DIR`. This overwrites `demo/three-knocks.mp3` using the synthetic test outputs. Exact duration and wording can vary.

With both models loaded and the local server running, `python conversation_check.py` runs a second Chromium test with a synthesized question routed through the microphone. It checks transcription, model output, spoken playback, hands-free restart, interruption, follow-up context, scene recall, replay and reset at two widths. Set `CHROMIUM_PATH` if using a custom browser. No real call is made.

### Phone simulation

Run `python phone_check.py` for a second, real-time simulation without a server or account. It interrupts the greeting, feeds a three-second synthetic cue, receives the full voiced scene and acknowledges playback before hanging up. It prints local timing from the last input frame to the first response frame. That measurement excludes telephony, network delay and speech recognition.

The in-memory adapter in `rehearsal_stream.py` handles individual media, mark and clear messages with numbered input frames and paced output. The phone adapter reserves # for voice chat when a listener is installed. Until opted in, it ignores audio outside explicit cue capture. Press # again to turn off voice chat or 0 to erase. During chat, speech energy can interrupt playback. Loud background noise can also trigger this.

### Optional neural narration and phone simulation

Use Python 3.12 with FFmpeg and Flite. Install the optional dependencies and models once. Review the [Piper voice card](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/ljspeech/medium/MODEL_CARD) before use. No weights are bundled.

```sh
python -m pip install -r requirements-phase7.txt
python local_ai.py
python speech.py
python neural_voice.py
python gateway_check.py
python voice_stream_check.py
```

Restart the local studio to load Piper. It falls back to Flite if the voice files are absent. The neural voice test requires all three models. It feeds a synthesized caller through 8 kHz μ-law frames and checks interruption, a generated reply, a spoken comedy direction and cleanup. Recognition is imperfect. One run heard “found of rain” for “sound of rain”.

The gateway test uses an in-process HTTP and WebSocket client, a fictitious origin and a dummy signing token. The isolated `build_gateway` factory expects a session factory such as `lambda: RehearsalStream(Call(voice=narrator, writer=writer), listener)`. It checks request signatures and single-use stream tickets. The test factory uses a process-local allowance. The disabled-by-default [inbound pilot](PHONE.md) adds account and number checks, a one-use slot on persistent storage and a 90-second stream deadline. It cannot enforce a billing limit. The local studio does not mount this gateway.

### Privacy and live integration

The server keeps cue samples in memory for the current connection, with a 90-second idle timeout. Neural playback keeps up to 20 synthesized lines per session. Reset and disconnect clear this cache. Exported files remain on your device after reset. The rehearsal endpoint is for loopback only. Do not expose it publicly.

Live Twilio validation is pending. Keep the gateway offline until credits and spending controls are confirmed. Real-call testing still needs to verify signatures through the hosting proxy, latency, speech interruption, noise, consent and hangup behavior. None of the offline checks provision resources or place calls.
