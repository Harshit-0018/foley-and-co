# foley-and-co
An interactive AI radio theatre where callers collaborate with a fictional director to transform everyday sounds into personalized audio dramas, powered by Twilio.

## Phase 0 · Track 2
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
