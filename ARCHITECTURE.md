# Inside Foley & Co.

[Demo gallery](README.md#live-demo-and-recordings) · [Studio setup](README.md#start-the-studio) · [Inbound pilot](PHONE.md)

The central object is [`Call`](studio.py). Think of it as one recording desk. It remembers the original sound, keeps the current script and tracks which audio is playing. Each connection gets a separate desk. The local studio and the phone pilot share this code, while the public listening room runs its own player and conversation logic in the browser.

## How Felix answers in the browser

The player and chat share the selected genre. A sound take stays in the audio player. Felix gets a flag indicating whether a take exists, alongside text and scene information. No chat server is needed.

```mermaid
flowchart TD
    Text["Typed question"] --> Ask["Review and send"]
    Mic["Optional browser dictation"] --> Ask
    Ask --> Router["Felix in React"]
    Router -->|Scene or sound request| Guide["Studio guide"]
    Router -->|Name, next beat or ending| Desk["Story desk"]
    Router -->|No installed model| Instant["Local clue and prop matching"]
    Instant --> Desk
    Router -->|Open question with AI on| Context["Script and recent turns"]
    Desk <--> Memory["One rehearsal per genre"]
    Memory --> Context
    Context -->|Already installed| Native["Browser Prompt API"]
    Native --> Review
    Context -->|Explicit download choice| Worker["Browser worker"]
    Choice["Qwen2.5 q8 or SmolLM2 q4"] --> Worker
    Worker --> Review["Check completed sentences"]
    Review -->|Pass| Chat["Labeled chat reply"]
    Review -->|Rejected| Rescue["Scene-specific prompt"]
    Rescue --> Chat
    Guide --> Chat
    Guide --> Player["Select a recorded play"]
    Desk --> Chat
    Chat --> Voice["Optional read-aloud"]
```

### Three ways to answer

| Chat label | Example | What supplies the words |
| --- | --- | --- |
| Studio guide | “How do I make rain?” | A sound recipe or a player command in [Felix.jsx](frontend/Felix.jsx) |
| Story desk | “Call him Oliver” followed by “Go on” | [Authored story beats](frontend/story.mjs) that use the chosen name, plot position and ending |
| AI | “What is inside the judge’s pocket?” | An already available browser model, or the optional [model worker](demo/felix-worker.js) using the current script, character details and recent dialogue |

The tab holds five independent rehearsals and the latest 12 chat entries. For generation, Felix takes up to six of those entries from the active genre and retains paired questions and replies. Returning to a scene restores its rehearsal even after its old chat lines scroll out. **Clear chat** clears all five rehearsals and the chat. It leaves any recorded knocks alone. Use **Restore original** to clear the take.

### Instant start and saved weights

[Instant mode](frontend/instant.mjs) matches words to scene-specific clues and accepts custom props. It also checks the English browser Prompt API. Only the exact availability state `available` allows a local session for an open question. Other states leave the story desk active. The browser model is separate from the optional worker.

```mermaid
flowchart TD
  Start["Enable optional model"] --> Lookup["Check IndexedDB by asset URL"]
  Lookup -->|Hit| Read["Reassemble saved chunks"]
  Lookup -->|Miss| Fetch["Fetch selected asset"]
  Fetch --> Save["Store 4 MiB chunks atomically"]
  Save -->|Storage unavailable| Tab["Use current session only"]
  Save -->|Saved| Run["Run locally"]
  Tab --> Run
  Read --> Run
```

[Model cache](demo/model-cache.js) stores model files in the site’s browser storage, separate from chat and microphone audio. Returning visitors may still need the runtime from the CDN and time to initialize the model. Storage is per browser profile and origin. Remove saved models deletes the app’s IndexedDB model records. This does not alter a browser-managed AI installation.

### Downloads, privacy and failure handling

GitHub Pages serves the frontend. Choosing **Enable AI** fetches the runtime from jsDelivr and model assets from Hugging Face, about 540 MB for Qwen2.5 0.5B or 200 MB for SmolLM2 135M on a cold load. Only the chosen model loads. Browser cache quotas may require another download on a later visit. Turning AI off terminates the worker before a switch. Text generation runs on the visitor’s CPU through WebAssembly. Optional dictation and speech synthesis depend on the browser and may use external voice services. The story desk and sound tips work without the model.

Generation blocks repeated three-token sequences for Qwen and two-token sequences for SmolLM2. Continuation requests explicitly ask for a fresh action and sound. For Qwen continuations, the worker focuses on the most recent line and genre. An authored opening phrase ties the new line to a sound in the scene. The model completes that phrase. The pocket question also uses a location-based opening. A question in place of the next beat is rejected. A second check looks for repeated three-word phrases, including common singular and plural variants. The UI waits for a complete candidate before displaying or speaking it. It checks for fragments, repeated phrases, copied questions, duplicate answers and some false claims about hearing audio. A rejected answer becomes a labeled story prompt. These checks cannot guarantee coherence. Switching scenes during inference cancels the old worker. A failed download leaves the guide and story desk available. The live page has no Twilio or AWS dependency.

## Call simulator

[Call Felix](https://harshit-0018.github.io/foley-and-co/) runs entirely through the browser interface. The simulation has its own session and does not contact the Python studio, a Twilio number or a model server. Browser speech recognition and synthesis can use online services. The public simulator does not exercise the signed webhooks or WebSocket gateway described in [PHONE.md](PHONE.md).

### Three ways to direct Felix

| Entry point | State and control flow |
| --- | --- |
| [Listening room](frontend/room.jsx) and [chat](frontend/Felix.jsx) | The player owns the recording and WAV mixes. Chat uses the take’s presence and timing category. [Spoken direction](frontend/performance.mjs) maps phrases such as “second choice” to the current options and sets the pace and pitch of read-aloud. Optional musical cues use Web Audio. |
| [Guided rehearsal](frontend/Guide.jsx) | [Three choices](frontend/guide.mjs) drive the prop, action and recorded ending. Hands-free mode waits for each spoken prompt to finish before opening recognition. A missed turn gets one retry. Stopping voice leaves button controls available. |
| [Call simulator](frontend/Call.jsx) | The call dialog displays elapsed time. [One session](frontend/callSession.mjs) owns recording, playback, speech callbacks and [story memory](frontend/callStory.mjs). During supported voice turns, recognition can overlap narration and scene playback so the caller can interrupt. Headphones help prevent speaker audio from triggering recognition. |

### How a call handles an interruption

```mermaid
sequenceDiagram
    participant User as Caller
    participant Voice as Browser speech
    participant Session as Call session
    participant Story as Story desk
    participant Audio as Web Audio
    User->>Session: Answer and choose a sound
    Session->>Audio: Play the selected scene with its cue
    Session->>Voice: Listen for a direction
    User->>Voice: Wait, switch to space
    Voice-->>Session: Speech starts
    Session->>Audio: Stop the current source
    Session->>Voice: Cancel narration and keep listening
    Voice-->>Session: Final transcript
    alt Change genre or replay
        Session->>Audio: Mix the current take into the requested track
    else Ask about the story
        Session->>Story: Resolve the question in this genre
        Story-->>Session: Reply and next choices
        Session->>Voice: Read the reply if enabled
    end
    User->>Session: End call
    Session->>Voice: Abort recognition and cancel speech
    Session->>Audio: Stop playback and close the context
```

**Signal path.** [phoneAudio.mjs](frontend/phoneAudio.mjs) decodes the two-second recording to 8 kHz mono and applies a G.711 μ-law round trip before [timing analysis](frontend/rhythm.mjs). The take fits a one-second slot at the scene’s cue time. A delayed third tap selects After dark. Regular or unclear timing starts with Original, and the listener can switch manually. A second μ-law round trip applies to the mixed track. The browser’s spoken replies are separate from that track.

**Turn ownership.** A speech-start event can stop the audio source, cancel synthesis or abort a pending fetch before the final transcript arrives. The recognizer stays open for the direction. Each new turn invalidates older callbacks. A late decode or cancelled line cannot start a new performance. One no-speech retry is allowed during active output.

**Memory and cleanup.** [Rehearsal logic](frontend/story.mjs) and [branching dialogue](frontend/improv.mjs) keep the lead, prop and choice per genre. The simulator also handles three “what if” branches, recaps and changes of tone using authored lines. Timing measures spacing, and emotional cues come from the caller’s words. The cache holds up to two unmodified decoded studio tracks per call. Each replay mixes a fresh copy with the current take.

| Direction | Effect |
| --- | --- |
| “Forget my name” | Remove the caller nickname and clear repeatable lines. |
| “Forget me” | Reset the nickname and all scene rehearsals. The sound take remains available. |
| “Erase take” | Drop the personal recording and restore studio knocks. |
| End call, close the dialog or hide the tab | Release microphone tracks, stop speech and playback, clear the call cache and discard call memory. |

## Browser regression checkpoint

For the [documented browser release](README.md#browser-release-checkpoint), use Python 3.12, Node 22 or 24, the [studio dependencies](README.md#start-the-studio), Playwright and Chromium. Run from the repository root with the Python environment active. Use a clean checkout when rebuilding the generated player.

```sh
(cd frontend && npm ci && npm run build)
node --test frontend/*.test.mjs
python -m unittest test_rhythm_parity
python serve_demo.py
```

Keep the server running. In a second POSIX shell with the same Python environment, set the URL explicitly so all eight checks use the same server. Set `CHROMIUM_PATH` if using an existing Chromium executable. Leave `CHECK_MODEL` unset to avoid optional model downloads.

```sh
export ROOM_URL=http://127.0.0.1:8989/
for suite in instant felix remix improv performance guide call turns; do
  python "${suite}_check.py" || exit 1
done
```

[turns_check.py](turns_check.py) measures the interval from a scripted Replay click to the Web Audio source's `start()` invocation. The comparison used ten warm replays per width in local headless Chromium. The first play is excluded from the medians and included in the fetch count.

| Local measurement | Before [#7](https://github.com/Harshit-0018/foley-and-co/pull/7) | After |
| --- | ---: | ---: |
| Median replay scheduling, 375 px | 19.70 ms | 5.55 ms |
| Median replay scheduling, 1280 px | 22.05 ms | 5.65 ms |
| MP3 fetch calls across eleven plays of one cut | 11 | 1 |

The simulated recognizer previously restarted after about 306 ms. In the updated test the same listener remained active. These results describe browser scheduling and application fetch calls. They do not measure network transfers, physical speaker output, recognition accuracy or carrier latency.

## Process boundaries

| Entry point | Owns | Does not require |
| --- | --- | --- |
| [Listening room](demo/index.html) | React, [scene timing](demo/scenes.js), optional recording and chat | Server, model files, account or microphone |
| [server:app](server.py) | Local UI, studio WebSocket, optional shared model instances and one session per connection | Public hosting, Twilio credentials or database |
| [phone_app:create_app](phone_app.py) | Separate inbound ASGI application. The default factory registers no phone routes. | Studio UI or browser socket |
| [phone_app:create_inbound_app](phone_app.py) | Separate repeat-call factory with [The Last Seat](seat_entry.py) | No default routes, outbound calling or browser endpoint |
| [phone_preflight.py](phone_preflight.py) | Offline checks with invented identities and synthetic sound | Live calls, provider credentials or public URLs |

The studio loads available model files at startup. The inbound pilot requires its local models and warms the greeting before use. There is no queue service, cloud database or hosted AI endpoint in the runtime.

## Studio interface

| Transport | Path | Behavior |
| --- | --- | --- |
| HTTP GET | `/`, `/studio.css`, `/client.js` | Returns the interface and applies the studio's cache and content policies |
| WebSocket | `/rehearse?view=studio` | Browser mode. Receives JSON and groups the audio events and state in one reply. |
| WebSocket | `/rehearse` | Local test mode. Sends an event list when present and a separate state snapshot. |
| HTTP POST | `/voice` | Separate enabled pilot only. Validates the signed form and returns TwiML instructions. |
| WebSocket | `/media` | Separate enabled pilot only. Validates the handshake and sends individual timed messages. |

The studio accepts the configured localhost and 127.0.0.1 origins on port 8765. A browser request ID and an audio marker have different jobs. The ID prevents a late reply from starting playback after the user changes direction. A marker acknowledges a particular playback so an old completion cannot finish a newer take.

### A complete first interaction

These are three individual studio messages, shown together as a JSON array for readability. Send each object separately and wait for the corresponding reply. The greeting starts with the first object. Digit 2 chooses the built-in knocks. Only the final object switches genre and adds echo.

```json
[
  {
    "event": "start",
    "streamSid": "local",
    "id": 1,
    "start": {
      "streamSid": "local",
      "mediaFormat": {"encoding": "audio/x-mulaw", "sampleRate": 8000, "channels": 1}
    }
  },
  {"event": "dtmf", "streamSid": "local", "id": 2, "dtmf": {"digit": "2"}},
  {"event": "direction", "streamSid": "local", "id": 3, "text": "comedy echo"}
]
```

After the last message, look for `genre` equal to `comedy`, `effect` equal to `echo` and `info.count` equal to 3. The browser decodes the audio in `events`. It uses `info.lines`, `start`, `duration`, `response` and `reveal` within the scene information to highlight the script. The final `mark` carries a name. Return that same mark when playback finishes.

| Studio event | Data or purpose |
| --- | --- |
| `start` | Select 8 kHz mono μ-law and establish a stream identifier |
| `dtmf` | A single keypad digit, star or pound. See the [key map](README.md#how-a-take-works). |
| `media` | One Base64-encoded μ-law payload in `media.payload`, consumed during recording |
| `layer` | Target `bed` or `accent`. Use `remove: true` to drop that track. |
| `direction` | Text such as “make it funny with an echo” |
| `chat` or `speech` | A typed question or a browser utterance in Base64-encoded 16 kHz PCM. Speech uses the grouped browser path. |
| `story` or `improvise` | A suggestion for a full scene or for just the ending |
| `mark` | Acknowledge the matching playback |
| `stop` | Close the session. The UI's Stop button uses star to interrupt without closing. |

### Recording and playback states

```mermaid
stateDiagram-v2
    [*] --> New
    New --> Playing: Start greeting
    Playing --> Ready: Matching mark or stop playback
    Ready --> Recording: Record a cue or layer
    Playing --> Recording: Interrupt to record
    Recording --> Playing: Scene or retry prompt
    Recording --> Ready: Cancel recording
    Ready --> Playing: Stock sound, replay or answer
    Playing --> Playing: Replace the current take
    Ready --> Closed: Disconnect
    Playing --> Closed: Disconnect
    Recording --> Closed: Disconnect
    Closed --> [*]
```

A silent lead recording asks for another try. Starting a replacement lead clears the old lead and layers immediately. A failed extra layer leaves the lead and earlier layers in place. Undo restores direction settings, not deleted audio. Export uses the latest scene buffer in the browser, so asking a question does not replace a saved performance with the spoken answer.

## Audio and model boundaries

```mermaid
flowchart TD
    Mic["Browser microphone"] -->|Record a cue| Cue["3 seconds at 8 kHz"]
    Mic -->|Ask a question| Voice["Up to 12 seconds at 16 kHz"]
    Cue --> Gate["Trim quiet edges and measure sound groups"]
    Gate --> Mix["Lead, ambience and accent"]
    Gate -->|Timing summary| Context["Scene facts and recent dialogue"]
    Voice --> Vosk["Vosk transcription"]
    Vosk --> Context
    Typed["Typed question"] --> Context
    Context --> Reply["Scene lookup or local Qwen"]
    Reply --> Narrate["Piper or Flite"]
    Narrate -->|Scene lines| Mix
    Narrate -->|Chat reply| Play["Listen in the browser"]
    Mix --> Play
    Mix --> Save["Save WAV"]
```

- [sound.py](sound.py) removes DC offset, estimates the noise floor and uses frame energy to group sounds. It can report pacing and relative emphasis. It cannot identify a physical object.
- [director.py](director.py) resolves explicit instructions. [language.py](language.py) compares uncertain genre phrases with handwritten examples. A classification cannot authorize recording or deletion.
- [conversation.py](conversation.py) keeps up to five accepted question and answer pairs per session. [local_ai.py](local_ai.py) uses a bounded prompt and a lock around model work. Audio samples never enter the language prompt.
- [story_editor.py](story_editor.py) checks for known instruction fragments, repeated words and some mismatched props or beat counts. These are heuristics. A rejected full rewrite for a supported prop can become an authored **Studio adaptation**. Other rejected drafts preserve the previous version.
- [neural_voice.py](neural_voice.py) runs Piper locally. The default studio can use Flite without a neural voice. Model weights stay outside the repository.

## Phone adapter and interruption

This sequence describes the local signed tests. The caller side is a fixture. A real carrier, TLS proxy and billing behavior remain unverified.

```mermaid
sequenceDiagram
    participant T as Simulated Twilio
    participant G as Phone gateway
    participant R as Stream adapter
    participant F as Felix session
    T->>G: Signed POST /voice
    G->>G: Check identity and reserve one slot
    G-->>T: Connect Stream, single-use ticket, Hangup
    T->>G: Signed WebSocket upgrade
    T->>G: Connected and start with ticket
    G->>R: Forward validated stream
    R->>F: Start session
    F-->>R: Greeting and marker
    R-->>T: Timed media through gateway
    T->>R: Enable chat and send speech through gateway
    R-->>T: Clear interrupted playback
    R->>F: Transcribe and answer on a draft
    F-->>R: Commit completed turn
    R-->>T: Timed reply and marker
    T->>R: Stop through gateway
    R->>F: Cancel work and clear session
```

[phone_voice.py](phone_voice.py) looks for three active 20 ms frames before interrupting. About half a second of quiet ends an utterance. Noise can trigger this detector. [rehearsal_stream.py](rehearsal_stream.py) runs response generation on a separate draft so cancelled work cannot take over the next turn. The adapter rejects duplicate or reordered sequence numbers.

The [pilot](PHONE.md) binds admission to a configured account, calling number and destination. It reserves a slot with an empty file and issues a short-lived in-memory ticket. The file must be on persistent storage. The pilot needs one process because a second worker would not know the ticket. Neither the marker nor the timeout guarantees a billing limit.

The separate [repeat inbound factory](PHONE.md#repeat-inbound-calls) uses [inbound_slots.py](inbound_slots.py) to track pending handshakes, active calls and recent webhook IDs in one process. A socket releases only the slot it successfully claimed. Hangup clears session state even if a native job is still finishing on an isolated draft. Each stream owns its speech window, conversation and playback. The shared speech model creates a new recognizer per utterance. Narration is serialized and a busy writer can fall back to authored lines.

### The Last Seat entry

The repeat line and default rehearsal use [SeatStream](seat_entry.py). The earlier diagram shows the pilot. On the repeat line, the opening playback marker unlocks recognition. A stale marker cannot reopen a cleared session. The adapter accepts an explicit recording key or a borrowed sound and routes the resulting cue to [soundcast.py](soundcast.py) before rendering. The dedicated voice handler cannot invoke the general studio recorder. It checks reversible choices, then passes open questions to Felix with the current story context.

The silence timer starts only after an eligible prompt finishes playing. A single pending receive stays alive across the reminder. Interruption cancels the deadline. Zero detaches pending work, clears the speech window and mutes recognition. See [audio handling and limits](PHONE.md#audio-and-privacy).

## What remains after a session

| Data | Lifetime |
| --- | --- |
| Cue, layers, scene history, recent generated exchanges | Connection memory. Reset and disconnect clear them. |
| Shared model weights and fixed voice lines | Files on the local machine and process-level caches |
| Exported WAV | Local download retained until the user removes it |
| Test captures | Written by capture-enabled tests only when a destination is supplied |
| Pilot admission marker | Empty file retained after the first accepted request on the configured volume |

## Reproduce the checks

| Question | Check |
| --- | --- |
| Does the core work without AI? | `python verify.py` with the server stopped and no model paths configured on a clean machine |
| Can a visitor hear all five genres offline? | `python gallery_check.py` with Playwright and Chromium. It opens the local file with networking disabled. |
| Do the full studio controls work? | [Browser checks](README.md#browser-regression) |
| Does the signed gateway reject mismatches? | `python phone_preflight.py` after installing the phone dependencies |
| Can a synthetic caller interrupt the model stack? | `python phone_preflight.py --models` after [model setup](README.md#optional-neural-narration-and-phone-simulation) |

The legacy Flite generator writes to `demo/legacy-flite/` so it cannot replace the performed cuts. Use `python serve_demo.py` for a local server with media seeking.

## How a pause changes the ending

```mermaid
flowchart TD
  Mic["Two-second recording"] --> Onsets["Find separate taps"]
  Onsets --> Timing{"Longer second gap?"}
  Timing -->|Yes| B["After dark"]
  Timing -->|No or unclear| A["Original"]
  Mic --> Mix["Replace the one-second cue in ten tracks"]
  Mix --> Play["Play or save selected WAV"]
  A --> Play
  B --> Play
  Manual["Buttons or chat direction"] --> Play
```

[Rhythm analysis](frontend/rhythm.mjs) uses 10 ms energy windows and requires three separate onsets. The last gap must be at least 350 ms and at least 1.55 times the first. If the recording is ambiguous, Felix keeps the take and offers manual control. No audio leaves the tab for this analysis. This detects timing, not identity or emotion.

[The player](frontend/room.jsx) preserves the playback position on a cut change before the reveal. During the reveal it returns to the start of that line. Both cuts share the same audio through the cue. [Caption data](demo/scenes.js) places the knock slot at 4.53 seconds, reaction at 5.65 and reveal at 10.31. The browser uses the selected cut for captions, playback and export. The narration is produced in advance. Chat read-aloud is a separate browser voice. This path does not place a call.
