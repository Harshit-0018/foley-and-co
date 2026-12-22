# Foley & Co.

**A radio play built around the sound you make.** Felix has a locked piano, a midnight deadline and no sound crew. Knock on your desk and hear the knock come back from inside the piano. Then give Felix a new direction and keep the same sound.

[Listen to The Midnight Piano · 14 seconds](https://raw.githubusercontent.com/Harshit-0018/foley-and-co/main/demo/midnight.mp3) · [Download the studio](https://github.com/Harshit-0018/foley-and-co/archive/refs/heads/main.zip)

The preview uses synthetic studio knocks with echo. Listen around 5 seconds for the cue.

## Track 2 · Local rehearsal

This build runs entirely on your computer after prerequisites are installed. It uses an original script library, a director with explicit commands and a small local TF-IDF nearest-neighbor genre classifier, local FFmpeg Flite voices and a simulated phone audio stream. It has no deployed phone number, generative model or billing integration. The actual Twilio call is still pending.

### Start the studio

Use a little-endian machine with **Python 3.12** and **FFmpeg** on PATH. FFmpeg needs the Flite filter and the kal16, slt, awb and rms voices. Python 3.13 removed audioop. Check the tools from the extracted repository root.

```sh
python --version
ffmpeg -filters
python -m pip install -r requirements.txt
python -m uvicorn server:app --host 127.0.0.1 --port 8765
```

Open [the local studio](http://127.0.0.1:8765/). Keep the terminal open. Stop the server with Ctrl+C.

1. Select **Start rehearsal**, then **Use studio knocks** for a microphone-free run.
2. Pick a genre or type “make it funny”. Switch from **Natural** to **Echo**, **Reverse** or **Low pitch**. The studio always processes the original cue.
3. Try **Record 3 seconds** with headphones. Leave a moment of quiet and tap twice. A sustained sound gets a different line from Felix.
4. Choose **Try ending B** to change the final line. **Replay** keeps the take number. **WAV** exports the latest scene locally.
5. **Stop** interrupts playback. **Erase take & reset** clears the cue and resets Felix. **End session** closes the socket.

The optional **Speak a direction** button requires browser support for local recognition and an already installed US English speech pack. It requests on-device operation only. There is no download or remote speech fallback. Typed directions work independently.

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

The classifier fits a small hand-written phrase collection in memory. It can suggest a genre from words like “astronaut” or “sheriff”. Close or weak matches are left unresolved. It cannot choose to record or erase. The response lines themselves are scripted.

Timing analysis distinguishes a single impact, a rhythm and a sustained sound. It does not identify the object that produced the sound.

### How a take works

```mermaid
flowchart TD
    A[Microphone or studio cue] --> B[Local WebSocket]
    B --> C[Per-session buffer]
    C --> D[Trim and analyze timing]
    D --> E[Felix chooses a line]
    D --> F[Sound treatment]
    E --> G[Local Flite voices]
    G --> H[Scene mixer]
    F --> H
    H --> I[Playback and WAV export]
```

The browser resamples a three-second clip to 8 kHz mono. It sends 20 ms μ-law frames over loopback. The server mixes the cue into the narration and returns a batch of audio frames with a playback marker. Request IDs prevent delayed responses from restarting a cancelled take.

- **director.py** contains the persona, dialogue rules, scene library and session choices.
- **sound.py**, **foley.py** and **studio.py** handle signal processing, playback events and narration.
- **server.py** serves only the studio UI and local WebSocket. **client.js** controls the microphone, waveform, playback and WAV creation.
- The keypad simulation uses 1 for cue capture, 2 for stock knocks, 3 for replay, 4 through 8 for genres, 9 for ending, * for stop, 0 for reset and # for help.

### Verification

Stop the development server first. With Node 24 installed, run the Python suite and local socket and client checks together.

```sh
python verify.py
```

The suite exercises 47 Python tests including 120 combinations of genre, cue shape, ending and treatment, 200 synthetic timing and level variations and 500 seeded keypad actions. Integration checks cover eight isolated sessions, invalid socket input and a Node client running the page script against the actual local server. Node simulates browser controls and audio devices.

Optional checks with the development server running include `python browser_check.py` using Playwright and Chromium with a synthetic microphone. Real browser audio, local recognition availability and physical phone behavior still require device testing. To regenerate the preview, run `python make_preview.py` with the FFmpeg libmp3lame encoder.

### Phone simulation

Run `python phone_check.py` for a second, real-time simulation without a server or account. It interrupts the greeting, feeds a three-second synthetic cue, receives the full voiced scene and acknowledges playback before hanging up. It prints local timing from the last input frame to the first response frame. That measurement excludes telephony, network delay and speech recognition.

The in-memory adapter in `rehearsal_stream.py` handles individual media, mark and clear messages with numbered input frames and paced output. It accepts keypad choices and discards microphone frames outside the capture window. It has no public endpoint, outbound calling or credentials.

### Privacy and live integration

The server keeps cue samples in memory for the current connection, with a 90-second idle timeout. Only fixed voice lines are cached. Exported files remain on your device after reset. The rehearsal endpoint is for loopback only. Do not expose it publicly.

A live version will need a separate validated Twilio endpoint, validation of pacing over a real call, speech interruption handling, consent before sampling, a dialogue model and a verified credit-only budget. The current build provisions no resources and makes no external API calls.

[Twilio Media Streams protocol](https://www.twilio.com/docs/voice/media-streams/websocket-messages) · [MIT license](LICENSE)
