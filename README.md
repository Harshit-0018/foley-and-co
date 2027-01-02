# Foley & Co.

A voice-first radio studio for the Twilio Voice AI Hackathon · Track 2. You make the sounds. Felix turns them into radio plays. The public demo runs in your browser. Live Twilio testing is pending.

**[▶ Try the live demo on GitHub Pages](https://harshit-0018.github.io/foley-and-co/)** · No installation, sign-in or microphone required for playback.

**Phone testing stays offline.** The [repeat inbound service](PHONE.md#repeat-inbound-calls) supports three concurrent reservations and redial after hangup. Both phone factories default to disabled. The public browser demo does not place calls.

## Rehearse the phone opening

In the [offline phone rehearsal](PHONE.md#the-last-seat-by-phone), Felix introduces Nell and explains live speech processing. Say **borrow** for studio knocks or press **1** and tap for three seconds. Felix casts the sound automatically. Say **go home** or **stay on air**. Press **0** to erase the take and stop listening. These controls apply to the repeat phone adapter. The browser walkthrough follows below.

Try **“Wait, go home. She saved you a plate.”** Then ask **“Why?”** and compare **“Go home because the station can survive without you.”** In the phone rehearsal, Felix can respond to the reason before performing the fixed ending. An unclear decision gets a question. See [how the local writer works](PHONE.md#decisions-and-reasons) for the model and fallback checks.

Try **“What if nobody listens?”** before you decide. Change your mind with **“Stay. Actually, go home.”** Once the reply finishes, ask **“What was my first choice?”** or **“Remind me.”** The [conversation checks](PHONE.md#phase-46-conversation-checks) separate dialogue tests from 320 synthetic speech cases.

Try **“Go home because dinner is ready.”** Then change the ending with **“Hold on, stay on air because of the storm.”** Ask **“And her?”**, **“What changed between the two?”** or **“Why did I originally choose that?”** Felix can connect the meal, the storm and your sound to different points in the story. Try **“Wait, let me finish”** during a reply to return to the last confirmed choice.

**[Phase 53 offline results](PHONE.md#phase-53-speech-and-timing)**

Try **“Go home, actually stay.”** Felix should keep broadcasting. Compare **“Go home or stay”** and **“Take the train, wait.”** Both should leave the decision open.

| Synthetic speech check | Result |
| --- | --- |
| Original four voices under load | 239/240 first attempts (99.58%), 240/240 after clarification |
| Mid-sentence corrections | 40/40 |
| AWB and Kal under load | 72/72 |
| Ryan and Southern English Female under load | 32/32 |
| Additional wording, final run | 24/24 |
| Northern English Male and Amy | 23/24 initially, 24/24 after fixes |
| Complex directions, one caller | 8/8 under 850 ms, 825 ms maximum |
| Short commands, up to three callers under load | 500/500 under one second, 970 ms maximum |

Timing starts at the last active speech frame and ends at the first audible Foley tap. The final load test ran three lower-priority mixers at 72% combined CPU usage. Two earlier runs with higher mixer priority reached 498/500. The median was 427 ms for short commands and 675.5 ms for complex turns. Spoken labels started within 1,806 ms for all eight complex turns. The complex test had separate CPU capacity. Only 5/8 met the 850 ms target when competing with another benchmark on the same cores. These local synthetic results exclude human callers, network and carrier latency.

## Cast a sound in The Last Seat

Felix has spent eleven years behind a microphone. His sister Nell is holding the last train for him. Will he come home tonight?

**Try a rhythm Nell can answer.** Record two quick taps, wait half a second, then tap once more. Choose **Go home** to hear your sound followed by the platform bell. Switch to **Stay on air** and listen for the same pause in the transmitter clicks. Replay or render the WAV to hear it again. The updated rehearsal runs from the repository with `python serve_demo.py`. GitHub Pages may be on an earlier build.

1. Open **Call Felix → Use buttons only**. Record a noise with **Record knocks**, or borrow the studio signal.
2. Check the suggested role. **Change the sound’s role** lets you cast the same take as a ticket punch, bell, rain, engine, footsteps or a sparking wire. The suggestion uses the duration, gaps and zero crossings of 10 ms frames. You decide what actually made the sound.
3. Choose **Play The Last Seat** or pick a role to start. Decide between **Go home** and **Stay on air**. Replay for the whole cut. With a recording, use **Before** and **After effect** to audition the current treatment. Original sound leaves the clip unchanged.
4. Open **Produce a radio episode**, give the artist a credit and render. Save the WAV, the waveform sleeve, or a portable HTML edition with audio, art, credits and the script. The edition includes your sound. Keep it private unless everyone recorded agrees to share it.

In the browser call, try `cast steps` followed by `go home`. Change your mind with `stay on air` or recast the same take with `cast rain`.

After choosing an ending, open **Ask Felix about this take**. Try **How do you feel?** before and after switching endings. **What did you hear?** recalls the role you chose. **Make me laugh** gets a joke about that sound. These authored replies come from the current scene and leave your recording intact.

Type a story code like `seat wire home` in another browser call to recreate that branch with a fresh take or studio knocks. Codes contain no audio, name or account identifier. They do not recover a past recording. The Last Seat uses an authored script so both phone and browser can replay the same choices. For Qwen improvisation, use **Improvise a scene**.

## Direct The Last Broadcast

[Open the studio](https://harshit-0018.github.io/foley-and-co/) and click **Direct the story**. No microphone or model installation is required. Pip, an island radio operator, receives a parcel addressed to a sound. Two choices lead to four destinations. A late third knock gives each destination a different ending.

1. Choose **Ring the bell**. Ask Felix **Why?** to hear what Pip has at stake. Try **Softer tone** before making your next choice.
2. Choose **Call him back**. Use **Rewind** and choose **Listen quietly** instead. **Story so far** follows your revised path.
3. Choose **Produce all three acts**, add a name and render the WAV. The first export fetches the 21.5 MB Flite voice runtime. Save before ending the session.

For a personal signal, choose **Call Felix → Use buttons only → Record knocks**, then **Start The Last Broadcast**. In voice mode you can say “play the last broadcast”, “first one”, “how does Pip feel?” or “rewind”. Use headphones for voice mode. Browser speech recognition may process audio online.

### Try a retake

- Change your mind mid-sentence. Try “Light the lamp, no wait, ring the bell.” Ask for **Story so far** to hear which choice stuck.
- Pick **The next morning** after the last act for a short afterword. It can use the local writer or a scripted line. The afterword leaves your WAV and ending unchanged. With Qwen enabled, Felix asks for a small detail that fits the destination, such as a visitor for tea or an instrument for the island. The script supplies the connection to the ending.
- Type or say **resume lamp** or **resume bell** on another visit to return to act two. These phrases are bookmarks anyone can use. The studio recreates the branch with your current sound or studio knocks. It does not save your number, earlier takes or generated lines.
- To compare endings, record three evenly spaced knocks and follow the bell, then listen quietly. Try the same choices with two quick knocks and a long wait before the third. Listen for where the answer comes from.

The [offline phone adapter](PHONE.md) follows the same story. Its speech controls, per-call sound layers and signed media stream can be tested on loopback. The public web player does not place a call.

### Hear what changed

Choose **Call Felix → Use buttons only → Improvise a scene**. Start with **Dragon tower**, then choose **Another take → Compare takes**. Felix reads the two accepted endings side by side. **Previous take** rolls back the comparison. **Recap** pairs the current cue with its ending. The studio keeps up to five takes in this call and clears them on **Forget me** or hangup.

With browser speech enabled, Felix slows down for the setup and lifts his voice for a reveal. Softer tone takes priority. The voice you hear depends on the browser and device.

### How Felix keeps the story together

In an eligible phone rehearsal Felix can start the opening while the local writer is still working on the reveal. An interruption cancels both. Try saying “Improvise a midnight train.” Short scene requests have a dedicated recognition pass. Felix warms up the local model once with example sentences. Every new scene starts with an open draft, even after a slow turn. The writer supplies the actor, action and prop. Qwen continues the phrase without a vocabulary list. The direction, sound cue and take count affect the sampling seed. If validation fails and there is still time, the writer can try another seed or generate a color and a scene-specific noun with a restricted vocabulary. If neither works, Felix uses a clearly identified Story desk line. The [phone notes](PHONE.md) explain which turns can start early.

[The director](frontend/broadcast.mjs) tracks choices, the signal and previous scenes in the current browser call. [The writer](frontend/improvise.mjs) can add a short descriptive line using an installed browser model or opt-in Qwen. In The Last Broadcast, Felix asks for a prop that fits the act and tone, then works that detail into the narration. Qwen gets one alternate prompt for a rejected draft in The Last Broadcast or a recognized improvised setting. For an improvised scene the second prompt keeps the setting, sound cue and opening words. The retry shares the same deadline and model. Cut stops both attempts. The plot and decisions are authored. Rejected or missing model output falls back to **Story desk**. The button version loads prerecorded dialogue and the studio signal in parallel, then plays them together. Generated details appear in captions and the export. Voice mode reads the generated version. The session sends no recording to a language model.

[The mixer](frontend/episode.mjs) assembles only the chosen acts, with a signal in each. Rewind invalidates an old export. “Forget me” clears story memory, while “erase take” removes the recorded sounds. Downloaded files stay on your device. This feature runs in the browser. The phone adapter reads the same [story script](broadcast.json) with its own narration. The inbound pilot remains disabled.

Rebuild the dialogue with `node frontend/make-broadcast.mjs` using FFmpeg with Flite and libmp3lame. Run `node --test frontend/*.test.mjs` for all paths and 1,200 simulated sessions. With the demo server running, `python broadcast_check.py` exercises two screen sizes. Set `EXPORT_WAV=1` to test the optional voice runtime and export.

## Try Line 13 · a lighthouse mystery

The telephone wires were cut in 1952. Tonight the phone rang.

1. Choose **Call Felix → Use buttons only → Play Line 13**. You can start without a microphone or a model download.
2. **Answer the call** or **Trace the call**. Save the complete narrated WAV, then try the other choice.
3. **Record knocks** and make two quick taps. Wait a beat before the third. Play Line 13 again and choose the same action. Listen for who followed Felix’s sister home.

The original recording plays back with its timing intact. Felix takes a different path when the last knock is delayed. If the rhythm is unclear, the story uses a separate clue. Two choices across three timing outcomes give six authored endings. The free-form improvisation tools are separate. The browser uses a small pack of prerecorded Flite lines and mixes your sound locally. Save before restarting, replacing or erasing a take, or leaving the call.

## Rehearse the phone controls

[Open the studio](https://harshit-0018.github.io/foley-and-co/) → **Call Felix** → **Use buttons only** → **Rehearse the phone keypad**. Press **2** to borrow the studio sound, **5** to hear it in court and **8** to send it into space. Try **9** for the other ending. To use your own sound, press **1**, allow the microphone and tap three times in three seconds.

The keypad runs in your browser. It places no call. Voice controls depend on browser support. The [inbound phone pilot](PHONE.md) stays disabled.

## Make a radio episode

[Open the listening room](https://harshit-0018.github.io/foley-and-co/), then choose **Call Felix → Use buttons only → Produce a radio episode**.

1. **Record up to three sounds.** Tap a signal, rustle paper for atmosphere and jingle keys for a reply. Each slot records two seconds. Solo a sound, replace it, or remove a layer. Skip recording to use the studio signal.
2. **Start a submarine rescue** or type “Improvise a midnight train with a compass”. Try “Keep the compass, switch to a forest”. The setting changes and the prop stays in the story. Try a key, lantern, letter, umbrella, clock, bell or violin too.
3. **Choose a take.** Replay the ending or ask for another. Add a sound artist name. Use the optional pronunciation box if the English voice needs help saying it.
4. **Render episode** and preview the result. **Download WAV** saves the narrated story, sound cues and spoken credits as a 16 kHz mono file. Save it before ending the call or leaving the tab. Changing the mix invalidates the old preview. Clear recordings removes the in-memory sounds and preview. It cannot erase downloads.

### How the episode is made

The browser keeps two versions of the signal. Timed plays use a one-second insert. The episode keeps the natural rhythm and pitch, even when the director asks for a dramatic silence and the signal returns in the closing echo. The opening plays over your background sound. The reply enters just before the reveal.

| Component | Responsibility |
| --- | --- |
| [Call session](frontend/callSession.mjs) | Owns the recording slots, scene history, cancellation and temporary preview |
| [Improvisation](frontend/improvise.mjs) and [props](props.json) | Carry story objects across settings, check generated lines and select authored alternatives |
| [Local voice](frontend/voice.mjs) and [worker](frontend/episode-worker.mjs) | Verify and run Flite in a browser worker, separate from the browser's live read-aloud voice |
| [Mix](frontend/episode.mjs) | Sequence the accepted scene, mix the sounds, bound peaks and add credits |

The first render fetches the pinned 21.5 MB Flite engine from jsDelivr or unpkg and verifies its SHA-256 digest. These hosts receive the engine request. The renderer sends no recordings, script or credits to them. Browser voice recognition is separate and may use online speech services. The optional Qwen download is independent. See [notices](demo/NOTICE.txt). The downloadable edition is available in the browser simulator. It does not require a paid API or initiate a telephone call.

To rebuild both bundles, run `npm ci` then `npm run build` in `frontend`. From the root, run `node --test frontend/*.test.mjs`. For a full export test, start `python serve_demo.py`, then run `python production_check.py` in another terminal with Playwright Chromium installed. This test uses synthetic microphones and downloads the voice runtime.

## Improvise a scene with Felix

Choose **Call Felix → Use buttons only → Improvise a scene → Submarine**. Or type “Improvise a submarine rescue” in the direction box. Felix sets the scene, plays your take or a studio cue, then delivers the twist. **Another take** asks for a different ending. **Replay** repeats the result without generating again. **Cut** cancels the turn.

For voice playback, use headphones and **Answer with voice**. After recording, try “Improvise a midnight train”. Try two versions of Submarine. Three even knocks locate a lifeboat. Wait before the third and a hatch opens under the seabed. The app picks the consequence from the recording before asking for an ending. Writing prompts use text, including scene details and recent endings. The text model receives no recorded audio. Browser speech recognition may use an online service.

| Label in the call | How the ending is written |
| --- | --- |
| Browser AI | Uses an already available browser language model. |
| Qwen2.5 | Opt in before starting a scene. First use downloads roughly 540 MB of runtime and model assets from jsDelivr and Hugging Face. Generation runs locally in a worker. |
| Story desk | Authored fallback for unavailable models, timeouts or rejected output. Local TF-IDF matching selects a setting, then the sound and delivery shape the response. |

**Another take** changes the ending while keeping the recording. **Previous take** steps back through up to five saved improvisations in the browser. **Replay** spends no time writing. Recording a new take clears those scenes. End the call to clear the session.

The browser uses authored openings and sound consequences. A model can write the payoff. **Qwen2.5 + cue** means Felix supplied the narrative frame and the model provided a detail or completed a sentence. If an unfamiliar setting cannot be matched, Story desk labels a stage adaptation. The optional model runs locally and can be slow. You can always cut the scene.

For the separate [offline phone rehearsal](PHONE.md), load a cue, enable voice with **#** and say “Improvise a submarine rescue”. Try “another take”, “previous take” or “replay”. The simulator and phone share [eight settings and alternate endings](radio.json). The local phone writer completes a short sentence for these settings, with a scripted alternative if generation fails review. Other pitches can use the studio’s three-part writer. Public telephone access is disabled. The browser demo does not place calls.

## Hear one sound play two parts

[Open the listening room](https://harshit-0018.github.io/foley-and-co/) and choose **Call Felix → Quick show · No mic**. Listen for the same studio sound in two scenes. In the piano mystery it’s a secret knock. In the courtroom it becomes the judge’s gavel. Felix rolls the credits after the second scene.

To put your own name and sound in the show, record a take, say or type “Call me Ash”, then select **Quick show with my take**. Try **Connect scenes** to hear Felix recall an earlier role for the sound.

## Try the sound desk

Choose **Call Felix → Use buttons only → Sound effect**. Try **Footsteps**, then **Applause**. Each change jumps straight to the cue. **Original sound** restores the untreated version. **Dramatic pause** silences the cue on purpose.

With a microphone, try a short snap, a clap, a run of taps or rustling paper. Felix uses burst length, spacing and how often the waveform crosses zero to suggest sparks, applause, footsteps or rain. Three clear beats keep the rhythm ending. Ambiguous sounds can stay untreated. The effect names describe creative choices, not verified object recognition. The original recording stays in the call so you can override a suggestion or erase it.

## Call Felix in your browser

[Open the listening room](https://harshit-0018.github.io/foley-and-co/) and select **Call Felix**. You’re the sound artist. Give Felix a rhythm, interrupt the performance and hear the same knocks take on a new meaning in another story.

> **Browser simulation** · No telephone number, Twilio connection or model download is needed. The [inbound Twilio pilot](PHONE.md) remains disabled.

1. **Answer the call.** With headphones, choose **Answer with voice** on a supported browser. After the beep, make two quick taps, wait half a second, then tap once more. For a microphone-free run, choose **Use buttons only** → **Studio knocks**.
2. **Redirect the scene.** While the piano story plays, say or type “Wait, switch to space.” Your recording moves with you. Try “Follow the knocks” and “Open the parcel.”
3. **Change the rules.** Say “What if time stops?”, choose “Catch the sound”, then ask “Why?” Select **Recap** to hear what Felix remembers. **Cut** stops the current performance. **End call** discards the call’s take and story memory.

Prefer a guided first take? Open [Talk to Felix](https://harshit-0018.github.io/foley-and-co/#felix) → **Start rehearsal**. Pick a prop, direct an action and choose an ending in about a minute. **Start hands-free** is optional. The guide waits for Felix to finish, listens for one choice and retries once before returning to buttons.

The simulator uses authored dialogue. Branches change the conversation, and the final playback uses one of the ten recorded performances. Browser speech services may process voice input or read-aloud text online. For a local interaction, use buttons and typed directions with speech off.

[Browser workflow](#browser-workflow) · [Implementation and test checkpoint](#browser-release-checkpoint) · [Audio and interruption details](ARCHITECTURE.md#call-simulator)

### Give Felix a cue

You’re the sound artist for a radio play. **Five plays, ten endings, one sound you make.** Choose **Comedy**, press **Play**, then switch from **A · Original** to **B · After dark**. The same jury of hens gets a very different verdict. Use **Hear ending** to skip straight to the twist.

- **With a microphone** — Record three desk taps in two seconds. Space them evenly for A. Hold back the third tap for B. Felix keeps your recording across genres. Ask “How was my timing?” to get his direction.
- **Without a microphone** — [Original comedy](demo/comedy.mp3) · [After dark](demo/comedy-dark.mp3) · [What we tested](STORY_RESULTS.md#performed-endings)
- **Over the phone** — The Twilio Media Streams pilot remains disabled. The public demo runs in the browser. The local studio and phone rehearsal have separate speech engines.

Pick **Mystery**, press **Jump to the knocks**, then switch to **Comedy** and press it again. Follow the highlighted lines to hear the same three knocks change meaning.

**[Talk to Felix immediately](https://harshit-0018.github.io/foley-and-co/#felix)**. Try “What’s hidden inside?”, “Add a bell”, then “Switch to comedy”. The story desk uses local rules and authored dialogue. No model download or account is needed. On browsers with a compatible English model already available, Felix can also use it for open questions. A browser that needs a new model stays on the story desk.

For optional full text generation, expand **Optional AI models**, choose a model and select **Enable AI**. Try “What is inside the judge’s pocket?” You can ask a follow-up, stop generation or clear the chat.

| Choose a mode | First load | Best for |
| --- | --- | --- |
| **Already installed browser AI** | No new model download | Open questions on supported devices |
| **Qwen2.5 0.5B** (default when you enable AI) | About 540 MB | Open-ended dialogue and follow-up questions |
| **SmolLM2 135M** | About 200 MB | Smaller downloads and devices with less memory |
| **Story desk and guide** | No model download | Instant scene direction, sound tips and endings |

After the first successful download, Felix saves weights in this browser when storage permits. Look for **Loaded saved weights** on a return visit. Private browsing, a different device, storage eviction or clearing site data may require another download. **Remove saved models** clears this app’s saved model assets. **Clear chat** only resets the rehearsal. To switch, turn AI off, change the selection and enable it again. Both models run in the browser without an API key. No weights download automatically. On a metered connection, stick with the story desk. [Compare actual replies](STORY_RESULTS.md#browser-model-comparison).

Type for a local conversation. Where supported, **Speak a question** fills the input for review and **Read replies aloud** voices the answer. Your browser may use online voice services. The separate knock recorder keeps your take in the tab. Chat changes the selected scene on request, while the five plays retain their recorded narration.

### Direct a scene in 30 seconds

[Open Felix](https://harshit-0018.github.io/foley-and-co/#felix) and type **Switch to comedy**. These directions work immediately, even with AI turned off.

| Say or type | What happens |
| --- | --- |
| Give the mayor a funny name. | Felix names him Mayor Benedict Scramble. |
| What does he do next? | He bangs a teaspoon like a gavel. Toast falls out of his hat. |
| Call him Oliver. | You change the character’s name for this rehearsal. |
| Go on. | Oliver bangs the teaspoon. Switch to fantasy and back to see the name persist. |
| Make it darker. | The receipt lists two breakfasts. Someone is still chewing in the empty chair. |
| Less scary. | The hens sentence the mayor to washing up. |

**Story desk** uses authored scenes with your choices. **Studio guide** supplies sound recipes and controls the player. **AI** identifies the model. **+ cue** means Felix started with a supplied opening phrase and the model finished the line. The browser checks drafts for unfinished or repetitive replies before reading them aloud. **Clear chat** resets all five stories. The player uses prerecorded performances. “Darker ending” selects B and “Less scary” returns to A. Other chat lines are separate improvisations.

[![Felix remembers the mayor’s name in the next line](demo/felix-1280.webp)](https://harshit-0018.github.io/foley-and-co/#felix)

[Mobile conversation](demo/felix-375.webp) · [How Felix answers](ARCHITECTURE.md#how-felix-answers-in-the-browser) · [Test results and real transcripts](STORY_RESULTS.md)

**Want to hear your own sound?** Select **Record your own**, press **Record my knocks**, allow microphone access and tap three times in two seconds. Switch stories and press **Jump to the knocks**. Your sound stays in the tab. Use the down arrow to save a WAV or **Restore original** to clear the take.

[![Play the illustrated listening room](demo/listening-room.webp)](https://harshit-0018.github.io/foley-and-co/)

**Make a sound. Change the story.** You're the sound artist in Felix's radio theatre. Three knocks become the secret signal from a locked piano. Keep the recording, change the genre and the same knocks become the verdict of a jury of hens.

[Listen to the 35-second demo](https://raw.githubusercontent.com/Harshit-0018/foley-and-co/main/demo/three-knocks.mp3) · [Download the studio](https://github.com/Harshit-0018/foley-and-co/archive/refs/heads/main.zip) · [Local setup](#start-the-studio) · [Mobile view](demo/mobile.webp)

**Twilio Voice AI Hackathon · Track 2 · Voice-first NPC**

[Live demo and recordings](#live-demo-and-recordings) · [How it works](#how-it-works-in-plain-english) · [Architecture](#system-architecture) · [Setup](#start-the-studio) · [Tests](#verification) · [Phone pilot](PHONE.md)

![Foley and Co. studio entrance](demo/cover.webp)

[Inbound pilot and offline checks](PHONE.md) · Live phone access is disabled by default.

## Live demo and recordings

**Start with [Three knocks in 35 seconds](https://raw.githubusercontent.com/Harshit-0018/foley-and-co/main/demo/three-knocks.mp3).** At 0:14 the same sound changes meaning. At 0:27 a caller asks Felix how to make rain.

| What you want to do | Where to start | What you need |
| --- | --- | --- |
| Try it online | [Open the interactive listening room](https://harshit-0018.github.io/foley-and-co/) | A browser with sound enabled |
| Listen right now | Pick any of the ten MP3s below | A browser or music player |
| Compare five stories offline | [Download the ZIP](https://github.com/Harshit-0018/foley-and-co/archive/refs/heads/main.zip), extract it and open [demo/index.html](demo/index.html) from the extracted folder | A browser. No server or microphone. The GitHub file page shows the source. |
| Direct a scene live | [Start the studio](#start-the-studio), open [127.0.0.1:8765](http://127.0.0.1:8765/) and choose **Play the demo** | Python 3.12 and FFmpeg with Flite |
| Talk to Felix | [Enable local speech](#set-up-conversational-voice) and choose **Talk to Felix** | Local Qwen and Vosk models, a microphone and preferably headphones |
| Inspect the phone integration | [Run the offline phone checks](PHONE.md#run-the-rehearsal) | A simulated caller. Public phone access is disabled. |

GitHub Pages hosts the listening room with five illustrated scenes with two performed endings each, synchronized scripts, optional in-browser recording and five extra clips. Scene narration is prerecorded. The chat labels built-in guidance and generated replies separately. [Frontend build, credits and testing](frontend/README.md). The full studio runs locally for recording, remixing and AI conversations. There is no public number to call. If an MP3 downloads instead of opening in your browser, play the downloaded file.

### Same recording, five roles

Each scene uses the same three evenly spaced knocks, the same natural treatment and the original A ending in the table. Try the B ending in the listening room. **Jump to the knocks** in the listening room to compare the reactions.

| Genre | Play the scene | Listen for |
| --- | --- | --- |
| Mystery | [The Midnight Piano](https://raw.githubusercontent.com/Harshit-0018/foley-and-co/main/demo/mystery.mp3) | A brother’s secret knock from inside a locked piano |
| Comedy | [The Great Egg Heist](https://raw.githubusercontent.com/Harshit-0018/foley-and-co/main/demo/comedy.mp3) | A jury of hens announcing its verdict |
| Fantasy | [A Knight in a Teacup](https://raw.githubusercontent.com/Harshit-0018/foley-and-co/main/demo/fantasy.mp3) | A knight raising his spoon |
| Western | [High Noon Express](https://raw.githubusercontent.com/Harshit-0018/foley-and-co/main/demo/western.mp3) | A station clock coming back to life |
| Space | [The Moon Has Mail](https://raw.githubusercontent.com/Harshit-0018/foley-and-co/main/demo/space.mp3) | A parcel tapping out a launch code |

### Reel, conversation and earlier takes

| Recording | Length | What it demonstrates |
| --- | ---: | --- |
| [Three knocks](https://raw.githubusercontent.com/Harshit-0018/foley-and-co/main/demo/three-knocks.mp3) | 35 s | Mystery, comedy with echo and a voice question |
| [Making rain](https://raw.githubusercontent.com/Harshit-0018/foley-and-co/main/demo/felix.mp3) | 9 s | A synthetic spoken question, local transcription and a generated reply |
| [Piano with echo](https://raw.githubusercontent.com/Harshit-0018/foley-and-co/main/demo/midnight.mp3) | 14 s | An earlier scripted take with a sound effect |
| [Red umbrella](https://raw.githubusercontent.com/Harshit-0018/foley-and-co/main/demo/ai-375.mp3) | 16 s | A generated ending from a mobile-width browser test |
| [Singing key](https://raw.githubusercontent.com/Harshit-0018/foley-and-co/main/demo/ai-1280.mp3) | 15 s | A second suggestion in the same mystery |

[Studio entrance](demo/cover.webp) · [Desktop studio](demo/rehearsal.webp) · [Mobile studio](demo/mobile.webp) · [Voice exchange](demo/conversation.webp) · [Earlier AI take](demo/studio.webp)

## How it works in plain English

**Foley** is the art of making sounds for a story. For example, tilting a box of dry rice can sound like rain. In this project, you supply the sound and Felix plays the director. An NPC is a character the player can interact with. Felix listens, responds and changes the scene while you play.

Imagine knocking twice on your desk, waiting a moment, then knocking harder. Here's what happens.

1. **The studio keeps the actual recording.** A *cue* is the short sound the scene needs. A *take* is the complete performance you can replay or save.
2. **Felix notices the pattern.** He can count separated sound groups and notice a pause or a louder final hit. He cannot tell that you used a desk.
3. **The story gives the pattern meaning.** In a mystery that louder hit might give away a visitor. In a courtroom full of hens it could split the jury.
4. **You can change your mind.** Add an echo, switch genres, or ask a question. The studio keeps the original sound so you can undo a direction without recording again.

### Where the AI comes in

| What you try | What decides the response | What happens if a model is unavailable |
| --- | --- | --- |
| “Make it funny with an echo” | Command rules choose comedy and echo. A small phrase classifier helps with less direct genre requests. | Commands and the five written plays still work. |
| “What does my sound mean?” | Felix reads the current reaction from the session. | The reaction is already in the transcript. |
| “How can I make rain?” | Vosk transcribes speech. Qwen uses the question, a prop suggestion and recent turns. | Type instead if Vosk is missing. General AI chat needs Qwen. |
| **Rewrite scene** | Qwen proposes three lines. The editor checks wording, the requested prop and timing clues. | Without Qwen, the button is disabled. Rejected drafts may use a labeled authored adaptation or keep the last take. |
| Listen to Felix | Piper or FFmpeg's Flite voice reads the approved lines. | Flite is the base voice. |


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

<details>
<summary>Earlier recordings, screenshots and how they were made</summary>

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

</details>

## Browser workflow

The public demo runs on GitHub Pages. The listening room and simulator share stories and timing rules, but each owns its recording. Starting a simulated call leaves the listening-room take untouched.

```mermaid
flowchart TD
    Start["Open Foley & Co."] --> Mode{"Choose an experience"}
    Mode -->|Listening room| Room["Play a scene or record a take"]
    Mode -->|Call Felix| Call["Answer with voice or buttons"]
    Room --> Guide["Direct Felix in chat or guided rehearsal"]
    Guide --> Player["Choose A or B and play or export a WAV"]
    Call --> Cue{"Pick a sound"}
    Cue -->|Microphone| Rhythm["Measure three knocks in two seconds"]
    Cue -->|Studio| Studio["Use the recorded knocks"]
    Rhythm --> Mix["Mix the selected scene at 8 kHz"]
    Studio --> Mix
    Mix --> Listen["Play the scene and take directions"]
    Listen -->|Interrupt or replay| Change["Stop current output and update the scene"]
    Change --> Mix
    Listen -->|End call| Clear["Release the mic and discard the session"]
```

The [browser architecture](ARCHITECTURE.md#call-simulator) explains the simulator. The next diagram covers the separate Python studio and phone adapter.

## System architecture

Both entrances use the same Python scene engine. The browser gets a complete take to play and save. The phone adapter sends a short piece of sound every 20 milliseconds so a caller can interrupt. Only the local studio is available by default.

```mermaid
flowchart TD
    Browser["Browser • studio.html and client.js"] -->|Local WebSocket| Studio["Studio server • server.py"]
    Caller["Synthetic caller in tests"] --> Gateway["Signed phone gateway • phone_gateway.py"]
    Gateway --> Stream["Paced audio • rehearsal_stream.py"]
    Studio --> Session["One Call per connection • studio.py"]
    Stream --> Session
    Session --> Cues["Measure and treat cues • sound.py"]
    Session --> Script["Choose a script or ask Qwen"]
    Script --> Speech["Speak lines with Piper or Flite"]
    Cues --> Mix["Mix the scene • studio.compose"]
    Speech --> Mix
    Mix --> Output{"Which connection?"}
    Output -->|Browser| Wave["Waveform, transcript and WAV"]
    Output -->|Phone| Frames["Timed audio, clear and mark"]
```

### Follow one direction through the backend

Select **Try comedy + echo** after a mystery. The browser sends a few words. The backend already has the sound, so it can build the new take without asking for another upload.

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as FastAPI
    participant C as Session
    participant M as Scene mixer
    B->>S: direction with text, session ID and request ID
    S->>C: Dispatch comedy and echo
    C->>C: Save prior settings for Undo
    C->>M: Original cue, new settings and layers
    M->>M: Time narration and apply echo
    M-->>C: Mixed samples, lines and cue times
    C-->>S: Audio frames, playback marker and state
    S-->>B: One batch with the request ID
    B->>B: Ignore stale replies and highlight the current line
    B->>S: Acknowledge the marker after playback
```

### How Felix chooses what to say

```mermaid
flowchart TD
    Input["Typed text or a local transcript"] --> Intent{"What is the request?"}
    Intent -->|Direction| Rules["Command rules and genre matching"]
    Rules --> State["Update scene settings"]
    State --> Script["Written play and measured cue reaction"]
    Intent -->|Scene question| Recall["Read current scene facts"]
    Intent -->|Open question| Chat["Qwen with recent turns and prop hints"]
    Intent -->|Rewrite| Draft["Qwen proposes three lines"]
    Draft --> Edit{"Passes editing checks?"}
    Edit -->|Yes| Accept["Keep the new lines"]
    Edit -->|No| Alternative["Labeled studio adaptation or previous take"]
    Script --> Voice["Local narration"]
    Recall --> Voice
    Chat --> Voice
    Accept --> Voice
    Alternative --> Voice
```

**Keeping your take**

Asking a question can change what you hear next without overwriting the scene you want to export. A generated sentence is treated as dialogue. Only the command handler changes studio settings.

### What the mixer does

| Part | How it sounds | Implementation |
| --- | --- | --- |
| Narration | Felix sets up the scene, reacts and delivers the reveal. | Speech is synthesized line by line. The lengths determine caption timing. |
| Lead | Your original sound plays between the opening and reaction. | The selected treatment is applied to a copy. Its start and duration mark the shaded waveform interval. |
| Ambience | A background sound continues across the scene. | The clip alternates forward and backward and drops in volume under the lead. |
| Accent | A single extra sound punctuates the action. | The mixer aims for the end of the lead and moves the hit earlier if needed to fit. |

For a full **three-second** cue, 8,000 samples per second give 24,000 mono samples. Each 20 ms frame carries 160 samples, so the browser sends **150 frames**. The audio is compressed to one byte per sample using μ-law, then encoded as text for the socket. Spoken questions take a separate transcription path. The exported WAV uses decoded 16-bit samples.

### Backend reference

[Open the backend guide](ARCHITECTURE.md) for the endpoint table, example messages, state transitions, model boundaries, storage, failure recovery and phone sequence. [PHONE.md](PHONE.md) covers the separate disabled inbound pilot.

| If you want to change… | Start here |
| --- | --- |
| Design, recording, waveform or export | [studio.html](studio.html), [studio.css](studio.css), [client.js](client.js) |
| HTTP routes and studio socket | [server.py](server.py) |
| Per-session data, playback and Undo | [studio.py](studio.py) |
| Five plays, cue reactions and genre matching | [director.py](director.py), [language.py](language.py) |
| Timing, audio effects and phone-format samples | [sound.py](sound.py), [foley.py](foley.py) |
| Conversation, writing and quality checks | [conversation.py](conversation.py), [local_ai.py](local_ai.py), [story_editor.py](story_editor.py) |
| Speech recognition and neural narration | [speech.py](speech.py), [neural_voice.py](neural_voice.py) |
| Inbound pilot, playback pacing and interruption | [phone_app.py](phone_app.py), [phone_gateway.py](phone_gateway.py), [rehearsal_stream.py](rehearsal_stream.py), [phone_voice.py](phone_voice.py) |
| Listening room and audio previews | [demo/index.html](demo/index.html), [make_gallery.py](make_gallery.py), [make_preview.py](make_preview.py), [make_showreel.py](make_showreel.py) |

### Common first-run questions

| Symptom | First check |
| --- | --- |
| The local link refuses to connect | Start Uvicorn from the repository root and keep that terminal open. The listening room works without it. |
| The listening room has no audio | Extract the entire ZIP. Keep the MP3s and `scenes.js` beside `demo/index.html`. |
| Felix cannot speak | Check that `ffmpeg -filters` includes `flite`. Try the stock knocks with the volume up. |
| Talk or rewrite is unavailable | Check the optional models below and restart the studio after installing them. |
| Felix hears the background instead of my taps | Use headphones and leave a short silence before tapping. Compare with the studio knocks. |
| I want to test a call without a number | Use [the offline phone checks](PHONE.md#run-the-rehearsal). Keep the live mode unset. |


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

The Python suite covers 120 combinations of genre, cue shape, ending and treatment, 200 synthetic timing and level variations and 500 seeded keypad actions. Integration checks cover eight isolated sessions, invalid socket input and a Node client running the page script against the actual local server. Node simulates browser controls and audio devices.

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

## Sound desk and phone rehearsal update

**25 December 2026** · [Source](https://github.com/Harshit-0018/foley-and-co/commit/ca97320644386a5e8966c0173f6b304ff7e463b0) · [Pages deployment](https://github.com/Harshit-0018/foley-and-co/actions/runs/51735614062)

| Feature | What to try |
| --- | --- |
| [Retake coaching · #9](https://github.com/Harshit-0018/foley-and-co/pull/9) | Record three taps twice. Change the gap before the last tap by at least 100 ms and ask “How did I do?” Felix compares the timing of clear takes and discards the previous audio. |
| [Scene memory and credits · #10](https://github.com/Harshit-0018/foley-and-co/pull/10) | Say “I’m nervous” for a gentler delivery, then “I’m ready” to change it. Try “Wait, make it a courtroom” and **Roll credits**. The browser simulator uses authored dialogue and keeps memory within the call. |
| [Phone rhythm endings · #11](https://github.com/Harshit-0018/foley-and-co/pull/11) | In the [offline phone rehearsal](PHONE.md), press **1** to record, **5** for the courtroom, **8** for space and **9** to switch endings. The same take follows the scene changes. |
| [Reversible sound effects · #12](https://github.com/Harshit-0018/foley-and-co/pull/12) | Compare **Rainstorm** with **Original sound** in the browser. In the phone rehearsal, enable voice with **#** when a listener is installed, then say “add rain” or “use original sound”. |

### How a recorded take reaches the scene

```mermaid
flowchart TD
    B["Browser · 2 seconds"] --> A["Analyze 8 kHz audio"]
    P["Offline phone rehearsal · 3 seconds"] --> A
    A --> T{"Three clear beats?"}
    T -->|Yes| E["Use the last gap to select an ending"]
    T -->|No| F["Suggest an effect or keep the original"]
    E --> M["Mix a copy of the take into the scene"]
    F --> M
    M --> R{"Next direction"}
    R -->|Change scene or effect| M
    R -->|Erase take| X["Clear audio and effect"]
```

A delayed third beat selects the alternate ending when the last gap is at least 350 ms and at least 1.55 times the first gap. A quiet recording prompts a retry. **Dramatic pause** is an explicit choice.

**Local verification for this update** included 61 Node tests, 75 Python tests and eight Chromium suites. [Seven synthetic examples](test_sound_desk.py) compared browser and phone effect suggestions. The signed local phone checks passed. Real handset audio, carrier latency and public Twilio access remain unverified.

## Browser release checkpoint

**24 December 2026** · [Source at 98230ac](https://github.com/Harshit-0018/foley-and-co/commit/98230aca3829ba9d44a39b1e8a98d8cfaf80ec0a) · [Pages at 1f8147b](https://github.com/Harshit-0018/foley-and-co/commit/1f8147b33e71db9047978453d8c3fa9dc2134fdc)

| Change | What to try or verify |
| --- | --- |
| [#1 · Phone audio tests](https://github.com/Harshit-0018/foley-and-co/pull/1) | Compare knock classification before and after an 8 kHz μ-law round trip, including clipping, silence and threshold cases. |
| [#2 · Branching rehearsals](https://github.com/Harshit-0018/foley-and-co/pull/2) | Name the lead, add a bell, ask who set the timer and follow either path in each genre. |
| [#3 · Spoken direction and music](https://github.com/Harshit-0018/foley-and-co/pull/3) | Review a transcript or use **Speak & send**. Enable expressive read-aloud and optional three-note scene cues. The cues stay out of WAV exports. |
| [#4 · Guided rehearsal](https://github.com/Harshit-0018/foley-and-co/pull/4) | Complete three choices by voice or button. Stop listening and resume without losing your place. |
| [#5 · Call simulator](https://github.com/Harshit-0018/foley-and-co/pull/5) | Answer, record, replay, mute the microphone, erase a take and hang up. |
| [#6 · Call memory](https://github.com/Harshit-0018/foley-and-co/pull/6) | Try “Call me Robin” and “Call them June.” Your nickname follows you across genres. Each scene keeps its own cast, props and decisions. |
| [#7 · Interruptions and replay](https://github.com/Harshit-0018/foley-and-co/pull/7) | Interrupt narration, playback or a pending scene load. Replay reuses decoded studio audio while mixing the current take afresh. |

**Verification at this checkpoint.** 52 Node tests, 8 Python rhythm tests and 8 Chromium suites passed locally. Browser checks covered 375 px and 1280 px layouts with synthetic microphone input and simulated speech events. See [reproduction commands and timing measurements](ARCHITECTURE.md#browser-regression-checkpoint).

**Still to verify.** Test with physical microphones, real speech services, room noise and different devices. A live Twilio call and independent judge access remain unverified. The simulator cannot establish end-to-end telephone performance.

## Working on the project

- **Changing a story?** Edit [director.py](director.py), then run `python -m unittest test_director test_phase8`. Check both endings. The same knock should mean something different in each genre.
- **Refreshing the gallery?** Run `python cuts_check.py` and `python gallery_check.py`. Keep the ten MP3s and [caption timings](demo/scenes.js) together. `python make_gallery.py` exports the older Flite samples to a separate folder.
- **Changing a phone event?** Run `python phone_preflight.py` with the phone dependencies installed. This uses invented credentials. Keep the live mode disabled.
- **Reporting a problem?** Include the browser and Python versions, the selected scene, the exact direction and what you heard. Use the built-in knocks to reproduce it without sharing a private recording.

Keep model weights, credentials, phone numbers and personal microphone captures out of commits. The published listening room uses studio knocks and a prerecorded AI voice cast. See [audio credits](demo/NOTICE.txt).
