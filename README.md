# Foley & Co.

An interactive AI radio theatre where callers collaborate with a fictional director to transform everyday sounds into personalized audio dramas, powered by Twilio.

## Track 2 · Offline rehearsal

Try a midnight mystery, a comedy or a fantasy with your own sound cue. Felix currently uses scripted dialogue and local Flite narration. There is no active Twilio number, cloud backend, speech recognition or LLM. No account or API key is needed.

### Run locally

Use CPython 3.12, FFmpeg with the flite filter on PATH and a modern desktop browser. Verify the filter with `ffmpeg -filters`. Install dependencies once, then run offline from the project root.

```sh
python -m pip install -r requirements.txt
python -m uvicorn server:app --host 127.0.0.1 --port 8765
```

Open http://127.0.0.1:8765/ and select **Start rehearsal**. Try **Test three knocks** first. For a personal cue, wear headphones and select **Record 3 seconds**. Knock after the recording indicator appears. Switch genre to reuse the same cue. **Stop & erase** discards the cue and interrupts playback. **Use studio effect** works without microphone permission. The buttons simulate phone keypad actions. Idle connections expire after 90 seconds.

The browser buffers a short clip, resamples to 8 kHz mono and sends 20 ms μ-law frames over a local socket. The server trims quiet margins, mixes the cue into a narrated scene and sends audio with a playback marker. Each session keeps its own cue in memory. Only fixed narration is cached. No caller audio is written to disk.

**Local use only.** The simulator uses batched responses and custom UI messages. It is not a public Twilio endpoint. Do not tunnel it or bind to a public interface.

### Verify

- `python -m unittest -v` runs 21 tests including 200 combinations of synthetic knock level and delay.
- With the server running, `python socket_check.py` checks origin rejection, the audio round trip, interruption, acknowledgement and cleanup.
- `node client_check.mjs` tests the client codec and simulated playback controls with Node 22 or newer.
- Optional, pending real browser verification: install Playwright and Chromium, then run `python browser_check.py` with the server active. This uses a fake microphone.

### Live integration still pending

A dedicated signed Twilio endpoint must handle individual stream messages, real audio pacing and speech interruptions. Verify phone filtering, actual consent, speech recognition, dialogue generation and latency on a funded test line before claiming live functionality.

## Phase 0
Felix, an eccentric radio director, recruits the caller to make sound effects for a tiny radio play. The first episode is a midnight mystery. Three knocks from the caller become a visitor at the door.

## Offline audio probe
Use CPython 3.12 on a little-endian machine. No keys or packages required. Run
`python -m unittest -v` and `python foley.py`. The latter writes a two-second probe.wav with three synthetic knocks over a test tone. Expected onsets are 0.6, 0.9 and 1.2 seconds. The test uses 20 ms frames and 8 kHz mono μ-law with Base64 payloads. Python 3.13 removed audioop. Replace the codec dependency before moving to that runtime.

This is a local codec and mixing check only. It does not simulate handset filtering, network delay, speech recognition or live Twilio events.

## First live milestone
Inbound number → Twilio bidirectional Media Streams → FastAPI WebSocket → Felix dialogue or short cue capture → scene mixer → same call.
Use explicit opt-in before sampling. Offer a stock cue if declined. Keep clips in memory only, discard on disconnect, and exclude audio and identifiers from logs. Validate Twilio signatures before accepting sessions. Keep credentials out of Git.

1. Have Felix ask for three knocks after consent. Capture a short window and offer a retry for silence.
2. Play the caller's actual rhythm inside a narrated scene. Vary the rhythm on each test. Interrupt playback and verify the old audio stops.
3. Run five consenting phone trials plus silence, refusal and hang-up cases. Target at least four recognizable playbacks in five trials. Log anonymized outcomes and timing. If phone processing suppresses knocks, try voiced cues before expanding scope.
4. Defer dashboards and extra genres until the live test succeeds.

Reference: https://www.twilio.com/docs/voice/media-streams/websocket-messages
