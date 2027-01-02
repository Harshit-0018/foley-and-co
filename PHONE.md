# Inbound phone service

**Status — disabled.** The one-call pilot and repeat-call service have separate factories. It has never dialed a number, connected to the public Twilio service or verified a credit balance. Keep it disconnected while spending must stay at zero. Getting credits alone is insufficient to rule out a charge for a number, hosting, caller airtime or other services.

## The Last Seat by phone

The repeat factory and the default in-process rehearsal now open on the same scene. The pilot still has its original one-call lock and keypad greeting. All telephone work here is local.

> Felix here, your AI director. Nell is holding my train. I process speech live.

Felix waits for the playback acknowledgement before opening speech input. The caller can interrupt the next prompt as soon as they know what to do.

> Press one to record three seconds of taps. Say borrow or press two for studio knocks. Zero erases.

| Caller action | What happens |
| --- | --- |
| Press **1**, then tap | Capture starts immediately and lasts three seconds. The take becomes part of the scene automatically. A quiet take gets a retry prompt. |
| Say **borrow** or press **2** | Use clearly identified studio knocks. No personal take is required. Pressing 2 replaces an existing take. |
| Say **go home** or **stay on air**, or press **5** or **6** | Felix performs the chosen ending. The other choice changes it. |
| Ask **what did you hear?** | Felix recalls the current sound role. These asides and endings are scripted. Other open questions can use the local model. |
| Press **3** or say **replay** | Play the current scene again. |
| Press **7** | Cast the current take again, or borrow knocks if there is no take. This shortcut is optional. |
| Press **star** or **pound** | Star interrupts. Pound toggles speech recognition. Keypad choices remain available. |
| Press **0** | Stop playback, erase the take and story, and turn off recognition. Pound turns recognition back on. |

After eight seconds of silence following the options or an unanswered story question, Felix gives one reminder. Eight more seconds after the reminder finishes, he signs off. The gateway also has independent transport timeouts. The wider studio menu described later in this guide belongs to the original pilot and simulator.

### Nell answers the taps

Press **1** after the disclosure. Tap twice quickly and let the third tap arrive late. Press **5** to hear the original take and then a platform bell with the same timing. Press **6** for transmitter clicks. Listen for Felix acknowledging the longer final pause. Press **3** to replay, or interrupt with **0** to erase the recording and derived timing.

The 8 kHz detector measures 10 ms frames. It accepts two to four short attacks separated by at least 130 ms and a quiet gap. Sustained sounds, crowded hits, extra taps and reported packet loss use a named studio pattern. Press 1 to try again. Borrowed knocks never receive personal credit. The sound role remains independent of the measured timing.

The unaltered rhythm plays before the reflection. Bell tails shorten for close hits, and no speech plays over the pair. The adapter can start sending that audio while the writer and narrator finish. A cut cancels pending playback and discards an unfinished draft. The browser preview and rendered episode use the same timing rules. A story code carries the branch only.

Run these checks from the repository root.

```sh
python -m unittest test_seat_audio
python seat_timing_check.py
node --test frontend/answer.test.mjs
```

The wire test measures both the source and the response after G.711 mu-law encoding and decoding. Its two three-tap fixtures use 0, 180, 820 ms and 0, 600, 820 ms. Each interval must stay within 60 ms. The timing probe measures keypad choice to first audible local frame with a synthetic narrator. It deliberately interrupts every reply. It excludes speech recognition, network transport and handset playback.

For a browser check, build with `cd frontend && npm run build`, serve with `python serve_demo.py` from the repository root, then run `python seat_browser_check.py` in another terminal with Chromium and Playwright installed. This uses a synthetic microphone at 375 and 1280 px.

For a separate listening check, have five people each tap one of the two patterns in the local rehearsal. Hide the captions and ask whether the longer gap in Nell’s reply came first or second. Alternate patterns and endings. Count correct answers out of five, aiming for at least four. Synthetic timing checks cannot establish listener recognition.

### Decisions and reasons

In the repeat rehearsal, try “Take the train”, “I think you should stay”, or “Stay. Actually, go home.” With “Don't go home” or “Home or stay, I can't decide”, Felix asks for a choice and leaves the cut alone. Press 5 or 6 if speech recognition struggles. A revision replaces the current reason. Felix keeps the first choice and the last distinct choice in the take. Try “What was my first choice?” or “Did I change my mind?” after hearing both endings. “Remind me” brings back your sound role and current decision. “Forget my name” clears the name field. Press zero to erase the take.

For short telephone phrases, Felix compares the open transcript with a small set of possible commands. If the short check is inconclusive, a second vocabulary includes complete directions, corrections, questions and refusals. A final pronunciation check requires agreement at two playback rates. Unclear corrections can trigger a request to repeat the choice. A longer explanation can include a half-second pause. When Felix hears only a recognizable reason after “because”, he can hold one topic word for the next choice and ask which ending you want. Recognition can still miss words.

Try two versions of the same choice.

* “Go home. She saved you a plate.” Listen for a reference to supper or a place at the table.
* “Go home because the station can survive without you.” Listen for a reference to a replacement or the station without Felix.

The parser confirms the choice and keeps up to 14 normalized words of explanation. The writer gets the sound role, choice and reason. A small English vocabulary maps familiar themes to safe images. Local Qwen scores the next token at each branching point in a tree of permitted phrasings. Forced words are filled in directly. This is constrained generation within authored language. The model cannot edit the scene, direct the phone, or change the ending. The browser uses the authored text and recomputes the audio reply from the current take.

Ask “Why?” to hear the current reflection. “Call me Mira” sets a session name after casting. “What was the pause?” reports tap-to-tap intervals at 10 ms resolution only for three detected onsets from a personal take without a reported frame gap. An original take can include noise, so treat these as estimates.

For synthetic tests, inspect `call.seat.source` for `generated`, `fallback` or `authored` (a plain choice). The writer has a 1.4 second inference budget. Under load a late native worker can finish privately while newer calls use the fallback. A busy or missing writer, unrecognized theme, invalid result or deadline uses an authored response. The deadline excludes recognition, synthesis and transport. The session keeps counts, a decision number and an acknowledgement flag. Only the matching playback mark confirms completion of the decision response. A mark cannot prove a human listened. Zero or disconnect clears this memory. Keep names, reasons and session state out of logs.

### Response time and interruptions

The Seat adapter feeds local Vosk while the caller speaks. Each call has at most one active recognition job. While it runs, each new snapshot replaces the pending one. The decoder picks up all missing samples as soon as the current job finishes. The bundled English model loads two search configurations at startup. The shorter search still uses the full vocabulary. It applies only after a take exists and for utterances up to 1.7 seconds including the buffer and pause. Longer utterances restart from the first sample with the wider search. After 250 ms of buffered audio, the same worker starts a second decoder for short choices and refusals using the wider configuration. It consumes only new samples. A changed prediction requires a fresh pass. Both streamed and batch results must match a complete phrase and pass the same word-confidence check. Both models share the original files on disk but add startup and memory cost. Custom layouts and machines without directory symlinks use the usual decoder.

During a pause containing digital silence, the stream can finish recognition provisionally with zero padding. It tries this once per short utterance. It only uses the result if the final audio matches byte for byte. A breath, correction or continuing background noise invalidates the prediction. No decision or playback starts before the real endpoint. No audio or transcript is reused across turns.

The Seat line waits for 420 ms of quiet after a typical command and 580 ms after a longer phrase. For a fragment shorter than 560 ms it waits 640 ms so a pause after “do not” is less likely to separate the refusal from its verb. After the pause it allows 1.55 seconds for the first audio from speech or an ending choice. If the worker misses that deadline, Felix plays a prepared retry prompt. The overall render limit remains 24 seconds. Hearing the first tap does not mean all narration has finished. Cutting off a decision before its playback mark restores the previous choice. A late mark cannot confirm a cancelled reply. The initial cast stays available so callers can interrupt the question to choose an ending.

Run these separately on an idle machine. The speech probe needs the installed Vosk model and FFmpeg with Flite.

```sh
python -m unittest test_phase44 test_phase45 test_phase46 test_phase47 test_phase48
python seat_stress_check.py
python seat_speech_timing.py
python seat_speech_timing.py --concurrent
python seat_speech_timing.py --suite
```

The stress probe shares three render slots across 34 batches of three synthetic choices. It interrupts each reply at the first audible frame, injects a stale mark, erases the take and checks for late output. The speech probe sends two Flite voices saying “go home” and “stay on air” in paced 8 kHz mu-law frames. It measures from the last active input frame to the first audible reply and checks which sound follows the original taps. It counts misses separately and excludes one initial trial. Both probes use a silent stand-in for narration. The concurrent speech run shares one listener and a three-slot render budget across ten groups of three independent streams. These checks exclude network and handset delays.

The suite runs four groups of 30 warm choices, with three streams in the second group and a single stream in each other group. Each group starts a new listener, prints model startup time and excludes one cold turn. The suite fails if a branch is wrong, any request times out, or any warm response takes at least a second. A separate voice check exercises refusals, ambiguity and explanations.

#### Phase 54 speech and timing

These are local 8 kHz synthetic speech checks. No live calls, carrier timing or human recordings are included. The timing clock starts at the last active input frame and stops at the first audible Foley tap. We measure the start of narration separately.

**First attempts**

| Voice set | Correct directions | Controls left undecided |
| --- | ---: | ---: |
| SLT, RMS, British and Indian English, five conditions | 240/240 | 80/80 |
| AWB and Kal, three room conditions | 72/72 | 24/24 |
| Ryan and Southern English Female | 32/32 | 16/16 |
| Additional wording on those two voices after the fix | 24/24 | 24/24 |
| Lessac and Cori | 24/24 | 12/12 |
| Northern English Male and Amy | 24/24 | 12/12 |

The first three probes used three audio mixers sharing four logical CPUs (71.6%, 74.6% and 74.8% background CPU respectively). The first two included 40 and 12 mid-sentence corrections, all correct. A second four-voice run scored 240/240 with 80/80 controls at 63.4% background CPU. The last three rows had no dedicated mixer load. Separate question and refusal tests held 42/42 and the fallback check held 96/96.

Phase 53's missed “go home” now survives a single 20 ms digital dropout in the fixture. Only the verification copy bridges the gap, with voiced frames on both sides and two matching readings required. In an initial extra wording run, “take the train, wait” was transcribed as “the train like” and triggered a wrong ending. The unfinished-direction check now asks for clarification. These are regression fixtures, so a perfect score here cannot predict accuracy for new callers.

Thirty additional **transcript** requests cover trouble hearing, pausing, replacing a take, asking for both endings and replay. Felix gives keypad guidance and preserves the confirmed take. For example, “How can I erase everything?” explains which key to use. It cannot erase the sound by voice.

**Latency under load**

Each 500-turn round uses four groups of 125 paced turns, up to three concurrent streams throughout. Each fresh listener has one unscored warm-up. SLT and RMS say “go home” and “stay on air.” The test checks the reply pulse against the chosen ending.

| Staggered load | Under 1 s | Median | p95 | Maximum | Background CPU |
| --- | ---: | ---: | ---: | ---: | ---: |
| Round 1 | 490/500 | 438 ms | 880 ms | 1,337 ms | 68.6% |
| Round 2 | 481/500 | 436 ms | 921 ms | 1,330 ms | 68.6% |
| Round 3 | 493/500 | 436 ms | 905 ms | 1,206 ms | 68.3% |

All 1,500 choices resolved correctly, with zero timeouts. **36 taps were late.** The first two rounds overlapped with other suites on separate CPUs. Linux reported 21–25% CPU steal across the rounds. Two additional continuous-load series were interrupted by workspace disconnections. Their completed first rounds reached 499/500 (1,008 ms maximum, 70.7% background CPU) and 490/500 (1,533 ms maximum, 70.9% background CPU). Neither qualifies as a completed streak.

The eight complex turns used one caller at a time, with spoken corrections or reasons, local recognition, narration and playback through the final loopback mark. All eight decisions and story details were correct in each probe.

| Complex directions | Tap under 850 ms | Slowest tap | Narration under 2 s |
| --- | ---: | ---: | ---: |
| Continuous mixers, initial run | 6/8 | 920 ms | 8/8 |
| Staggered mixers during concurrent testing | 4/8 | 1,473 ms | 7/8 |
| Continuous mixers, other suites finished | 4/8 | 1,266 ms | 7/8 |

These results describe the local development build. A workspace disconnection required restoring edits from captured code against the Phase 53 baseline. The restored files need a fresh run before treating these measurements as verification of this commit.

**Reproduce locally**

Install the [speech dependencies](#phase-49-timing) and fixtures from [Phase 53](#phase-53-speech-and-timing) and earlier checks. Run each probe separately on a Linux machine with four available CPUs. A failed round fails the streak. The runner never substitutes a later round for a failed one.

```sh
python seat_load_check.py --select-four --accuracy --perfect --background-nice 19
python seat_load_check.py --select-four --complex --background-nice 19
python seat_load_check.py --select-four --streak --background-nice 19
python seat_load_check.py --select-four --streak --balanced --background-nice 19
```

The default load uses three continuous resampling workers. The optional balanced profile uses four workers, one per CPU, staggered by 5 ms with 15 ms of work per 20 ms period. It requires at least 65% measured background CPU. Both profiles share the same CPUs with recognition. Niceness 19 gives foreground speech priority.

#### Phase 53 speech and timing

The strict four-voice run scored **239/240 (99.58%)** on first attempts and **40/40** on mid-sentence corrections. Three audio workers consumed 73.0% of four shared logical CPUs. One SLT “go home” sample with a 20 ms dropout needed clarification. There were no wrong endings. All 80 controls held. An earlier run also scored 239/240 with a 71.3% background share.

| Additional synthetic checks | First attempt | Controls held |
| --- | ---: | ---: |
| AWB and Kal in three room conditions | 72/72 | 24/24 |
| Ryan and Southern English Female | 32/32 | 16/16 |
| Extra wording after fixes | 24/24 | 24/24 |
| Lessac and Cori | 24/24 | 12/12 |
| Northern English Male and Amy on first exposure | 23/24 | 12/12 |
| Northern English Male and Amy after adding “go on air” | 24/24 | 12/12 |

The room run included 12 corrections and used 73.7% background CPU. The Ryan and Southern English Female run used 72.1%. The remaining rows used no dedicated background mixers. The two new voices are now regression fixtures. There are no human recordings in this benchmark.

One development run acted on “take the train, wait” in the extra wording check. Another held all controls but missed “keep broadcasting tonight.” The final checks cover more unfinished correction endings and retry an empty time-qualified hypothesis at a shifted frame boundary. Two rates still have to agree. All 42 separate question and refusal cases held. The fallback-only probe held all 96 controls.

**Complex turns**

The separate-core run used four directions in two voices, one turn at a time. All eight reached the correct acknowledged ending and retained the expected detail. All eight first taps arrived under 850 ms. All eight spoken labels began under two seconds. Times start at the last active 8 kHz frame and include the normal endpoint pause.

| Direction | SLT tap | RMS tap | SLT voice | RMS voice |
| --- | ---: | ---: | ---: | ---: |
| Stay actually go home | 684 ms | 590 ms | 1,665 ms | 1,571 ms |
| Go home actually stay | 667 ms | 584 ms | 1,647 ms | 1,565 ms |
| Go home because family matters | 800 ms | 583 ms | 1,783 ms | 1,563 ms |
| Stay on air because people are listening | 806 ms | 825 ms | 1,787 ms | 1,806 ms |

Median time to first tap was 675.5 ms. Median time to the first spoken label was 1,656 ms. The label describes the sound. The personalized ending follows it. The full performances took 14.9 to 20.9 seconds through the final playback mark.

**Load sensitivity.** An earlier run overlapped the accuracy benchmark on the same CPUs after the first two turns. All eight decisions were correct, but only five first taps met 850 ms. The slowest took 2,042 ms. The first separate-core run passed 8/8 with an 830 ms maximum on CPUs 4–7. The table shows the final run on CPUs 0–3 while the sustained load test ran on CPUs 4–7. Keep separate CPU capacity for complex speech. These are local synthetic measurements. They exclude network, handset and carrier delay and provide no guarantee for spontaneous callers.

**Short commands under load**

| Development run | Under 1 s | Clarifications | Timeouts | Median | p95 | Slowest resolved | Background CPU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mixed, before short-command repair | 499/500 | 1 | 0 | 424 ms | 588 ms | 804 ms | 73.0% |
| Sustained, first repair | 499/500 | 1 | 0 | 426 ms | 592 ms | 836 ms | 70.8% |
| Sustained, revised recognition | 498/500 | 0 | 0 | 427 ms | 826 ms | 1,151 ms | 71.7% |
| Sustained, same code on separate CPUs | 498/500 | 0 | 0 | 426 ms | 821 ms | 1,214 ms | 72.1% |
| Sustained, isolated from other suites | 500/500 | 0 | 0 | 427 ms | 822 ms | 970 ms | 72.0% |

The first two runs each missed one SLT “go home” turn. An ambiguous reading prompted clarification. The short-command repair retries a missing constrained result with a shifted frame boundary and keeps explicit refusals in the same vocabulary. These are separate runs. No retries count as successful first attempts. The revised run included two late replies in one batch on CPUs 4–7. The repeat on CPUs 0–3 used the same code, workload and thresholds. The two runs overlapped for about two minutes on disjoint CPUs. The mixed schedule was measured before the last repair. The last sustained test ran alone with three mixers, using the built-in five-second CPU selection probe and niceness increment 19. That gives foreground recognition higher priority when jobs contend. The other rows use increment 10. The CPU column measures the actual share consumed by the mixers in each run.

**What changed**

The Seat line keeps its 420, 580 and 640 ms pause rules. After at least 1.2 seconds of speech span and 60 ms of inactivity, the input window zeros only frames with RMS at most 36 and peak at most 160 in signed 16-bit PCM. Both streaming and final recognition see the same frames. A provisional result still needs an exact match. The prewarmed PocketSphinx reader uses a smaller acoustic search while checking long directions.

The new recovery path for a short, unclear negative-sounding fragment needs a narrow command plus two matching acoustic readings against competing phrases, including the literal transcript. For a correction obscured by an internal digital pause, a separate open reading must recover a correction marker before two constrained readings can confirm the switch. Questions, incomplete switches and refusals have dedicated tests. “Go on air” can now direct Felix to keep broadcasting.

The local phone renderer precomputes four public labels at startup. The caller's original taps play alone. Felix describes Nell's reply over softer answering effects. The timing probe checks the first spoken sound inside the 180 ms gap before Nell's first hit. This prevents a bell or click from counting as speech. The complete ending and loopback acknowledgement still have to pass, including the expected story detail.

**Reproduce the checks**

Use the [existing speech setup](#phase-49-timing) and the extra voices from [Phase 52](#phase-52-speech-and-timing). The two new test-only voices use the pinned [Northern English Male](https://huggingface.co/rhasspy/piper-voices/tree/b35e8d70c72a6e090b48d2886a80bce91d8a9593/en/en_GB/northern_english_male/medium) and [Amy](https://huggingface.co/rhasspy/piper-voices/tree/b35e8d70c72a6e090b48d2886a80bce91d8a9593/en/en_US/amy/medium) files. Run the first command once to install and verify their checksums. Run the probes separately. The load tests require four available Linux CPUs.

```sh
python seat_fixtures.py --holdout
python seat_unseen_check.py --holdout
python seat_question_check.py
python seat_complex_check.py --strict
python seat_load_check.py --select-four --accuracy --strict
python seat_load_check.py --select-four --background-nice 10 --extended
python seat_load_check.py --select-four --background-nice 10 --sustained
python seat_load_check.py --select-four --background-nice 19 --sustained
```

The extended test runs four groups of 125 warm turns with concurrent callers in the second group. The sustained test runs all four groups in batches of up to three. Each group loads a new listener and exercises one unscored warmup. Both modes use two short commands, “go home” and “stay on air,” in SLT and RMS. Both verify the selected branch from the audio, count clarifications as misses and fail on any measured turn at or above one second. Three background workers continuously process audio on the same four CPUs with the indicated niceness increment. They must consume at least half of the four CPUs' combined capacity.

#### Phase 52 speech and timing

| Synthetic directions | First attempt | Controls held | Wrong endings | Mixer CPU share |
| --- | ---: | ---: | ---: | ---: |
| Original four voices | 237/240 (98.75%) | 80/80 | 0 | 71.8% |
| AWB and Kal, three room conditions | 72/72 | 24/24 | 0 | 64.5% |
| Ryan and Southern English Female | 32/32 | 16/16 | 0 | 74.4% |
| Additional wording | 24/24 | 24/24 | 0 | No mixers |
| Lessac and Cori after fixes | 24/24 | 12/12 | 0 | No mixers |

The first development matrix scored 235/240. The rerun reached 237/240, including 39/40 mid-sentence corrections. The remaining three needed one clarification. All three affected SLT, twice on “go home” and once on “go home actually stay.” All 12 room-test corrections passed, including all three noise conditions for each voice and direction. The loaded accuracy tests used three equal-priority audio mixers on four logical CPUs.

**Complex spoken turns**

All eight turns reached the correct ending, retained the required story detail and started within a second. The test used two synthetic voices and four directions per voice, one caller at a time. Times start at the last active input frame. The final frame includes the length of the performance.

| Local measurement | Fastest | Median | Slowest |
| --- | ---: | ---: | ---: |
| First audible Foley tap | 585 ms | 801 ms | 998 ms |
| First audible narration | 2,777 ms | 3,058.5 ms | 3,416 ms |
| Playback complete | 16,811 ms | 19,036 ms | 21,621 ms |

The previous run had four of eight first taps under one second and a 913 ms median. A 998 ms maximum leaves little margin. These are observations on one host, with no carrier or handset latency.

**Short commands under load**

All 120 warm turns began within one second with zero timeouts. The median was 433.5 ms, p95 was 604 ms and the maximum was 921 ms. The 30 turns with three simultaneous callers also had a 604 ms p95. Three background audio workers at +10 niceness used 73.9% of four logical CPUs. The suite checks the reply pulse after “go home” and “stay on air” in two voices. It measures time to the first audible tap and excludes four cold starts.

**Recognition and interruptions**

When the long-speech reader is ready, Felix can prepare a reply after 60 ms of digital silence. A cold long turn still waits 200 ms before prediction. The speech endpoint stays unchanged. The decoder reuses its prediction only if the final audio matches exactly. A resumed sentence invalidates the prediction. The response preserves the caller’s taps and the final faded sound effect, with a fixed 120 ms gap before narration. Removing unused padding saves 40 ms for the bell and 290 ms for the transmitter clicks.

A failed open transcript may sound like a question or refusal. A broken train fragment requires a positive verb from another open reading and two matching acoustic readings that compete with the original words and explicit refusals. The [question check](seat_question_check.py) initially exposed two false decisions on “should you” and “can’t you” questions. After guarding against damaged question prefixes, all 26 cases held. The separate fallback check held all 96 controls.

**New callers and limits**

The first [Lessac and Cori probe](seat_unseen_check.py) recognized 23/24 directions and held 11/12 controls. One question changed the ending. The recognizer heard “should you stay here” as “that you stay here.” The revised code guards that fragment and checks pace variants on longer explanations. The rerun recognized 24/24 and held 12/12. The separate wording check improved from 23/24 to 24/24 after adding two pace variants for directions ending in “tonight.” All 24 controls held.

The new recordings now serve as regression cases. These synthetic tests score the chosen ending. The complex probe also checks the required story detail. No spontaneous human calls or live carrier measurements are included.

**Reproduce the additional checks**

Install the [existing dependencies](#phase-49-timing) and [Phase 50 fixtures](#phase-50-conversation-and-timing). The extra test-only [Lessac](https://huggingface.co/rhasspy/piper-voices/tree/b35e8d70c72a6e090b48d2886a80bce91d8a9593/en/en_US/lessac/medium) and [Cori](https://huggingface.co/rhasspy/piper-voices/tree/b35e8d70c72a6e090b48d2886a80bce91d8a9593/en/en_GB/cori/medium) voices require one explicit download. Their SHA-256 checksums are pinned in the fixture installer. The server never installs them.

```sh
python seat_fixtures.py --unseen
python -m unittest test_phase52
python seat_question_check.py
python seat_unseen_check.py
```

Run the [existing regression and load commands](#phase-51-speech-and-corrections) separately for comparison.

#### Phase 51 speech and corrections

| Synthetic test | First attempt | Controls held | Unintended endings | Background CPU share |
| --- | ---: | ---: | ---: | ---: |
| Original four voices | 233/240 (97.08%) | 80/80 | 0 | 73.9% |
| AWB and Kal in three room conditions | 69/72 (95.83%) | 24/24 | 0 | 72.6% |
| Ryan and Southern English Female in two conditions | 32/32 (100%) | 16/16 | 0 | 73.7% |
| Additional wording in the last two voices | 23/24 (95.83%) | 24/24 | 0 | No mixers |

All seven primary misses resolved with one clarification. First-attempt corrections reached 38/40 in the primary benchmark and 12/12 in the room test. AWB still missed “catch the last train” in all three room conditions. The extra wording miss was “keep broadcasting tonight” in the Southern English Female voice. The first three probes each shared four logical CPUs with three equal-priority audio mixers.

**Loaded short commands**

All **120/120** warm responses began within one second, with no timeouts. The median was 430.5 ms, p95 was 702 ms and the maximum was 852 ms. All 30 turns in the three-caller group passed with an 844 ms p95. Three background audio mixers at +10 niceness used 73.2% of four logical CPUs. Linux reported 20.2–24.5% CPU steal across those CPUs.

The [timing suite](seat_speech_timing.py) repeats “go home” and “stay on air” in two synthetic voices. It measures the time from the last active input frame to the first audible Foley tap and checks the reply pulse against the expected ending. It excludes four cold starts, narration and carrier latency. Host contention can change the result between runs.

**Longer spoken directions**

All eight [complex spoken turns](seat_complex_check.py) reached the correct ending with the requested details. Four began within a second, up from three in Phase 50. The median time from the last active input frame to the first audible tap fell from 1,157.5 ms to 913 ms. The slowest took 1,097 ms. The median time from the same input frame to audible narration was 3,390.5 ms. The taps and answering rhythm play first. The probe runs one caller at a time and includes local recognition, writing, narration and paced playback. These examples informed development.

**How Felix handles a correction**

Try “Stay, wait, take the train” or “Take the train, wait, stay on air.” Compare those with “Stay or take the train” and “Take the train, wait.” An alternative or a trailing pause should leave the ending open. A partial question such as “we finish the show” can be the end of “should we finish the show?” Felix asks for clarification.

When a short reading misses the instruction, the recognizer can check the entire phrase at different playback rates. A new direction needs two matching complete readings. Refusals and alternatives compete in the same vocabulary. The streaming decoder starts the wider search during longer utterances and prepares a fresh acoustic reader while the caller speaks. A prediction during digital silence stays private until the actual audio matches byte for byte. If speech resumes, the provisional result is discarded.

**What the results cover**

The [Ryan and Southern English Female recordings](seat_holdout_check.py) scored 14/32 in Phase 50. They informed this change and now serve as regression cases. The [additional wording check](seat_transfer_check.py) uses different sentences in the same two synthetic voices with clean 8 kHz mu-law audio. The initial run understood 23/24 directions but made two unintended choices. The final check guards against the dropped question word in “should we finish the show?” and the trailing “wait” in “take the train, wait.” Both sets now require more than 95% first-attempt accuracy, all controls held and no unintended choices.

Unfamiliar human speech remains unmeasured. The rooms, caller voices and signed phone traffic are simulated. No test uses the public telephone network.

**Reproduce locally**

Install the [Phase 50 fixtures and local models](#phase-50-conversation-and-timing) and [base speech dependencies](#phase-49-timing). Use four available Linux CPUs for each fixed-affinity command. Run the timing check separately from the other tests.

```sh
python verify.py
node --test frontend/*.test.mjs
python seat_transfer_check.py
python seat_voice_check.py
python seat_stress_check.py
python seat_guard_check.py
python phone_socket_check.py --seat
taskset -c 1,2,4,7 python -c "from seat_load_check import run; run(['seat_holdout_check.py'])"
taskset -c 1,2,4,7 python -c "from seat_load_check import run; run(['seat_field_check.py'])"
taskset -c 1,2,4,7 python seat_load_check.py --accuracy
python seat_complex_check.py
python seat_load_check.py --select-four --background-nice 10
```

#### Phase 50 conversation and timing

Try this conversation in the offline Seat rehearsal. Let each answer finish unless you want to interrupt it.

| Say | Listen for |
| --- | --- |
| “Call me Mira.” | Felix addresses you by name. |
| “Go home because dinner is ready.” | A place at Nell’s table. |
| “Where does my sound fit in?” | Your cast sound on the way to the train. |
| “Hold on, stay on air because of the storm.” | The warning on the radio. |
| “And her?” | Nell at the second microphone. |
| “I feel homesick.” | A moment of quiet together. |
| “Why did I originally choose that?” | The first reason, even after the switch. |
| “What changed between the two?” | Dinner and the storm, in order. |

Interrupt a new ending with “Wait, let me finish.” Felix should refer to the last acknowledged ending. An old playback mark cannot confirm a canceled answer. Try another direction once you’re ready. Press **0** to erase.

These are bounded story responses. A caller can refer back to topics with questions like “And the storm?” The two extra memory fields store only phrases from the story vocabulary for the first and previous distinct choices. Felix uses the current reason for the latest choice. Overlapping topics resolve to the most recent match. He cannot recover every prior turn. The [dialogue tests](test_phase50.py) inject transcripts and also simulate a real playback interruption. They do not measure spontaneous human speech recognition.

For longer utterances up to five seconds including endpoint padding, the streaming decoder can use 200 ms of digital silence to prepare a provisional transcript. It still waits for the normal endpoint and requires an exact match with the final audio. A pause followed by more speech invalidates the prediction.

**Reproduce the additional checks**

Install the [existing speech dependencies and fixtures](#phase-49-timing) first. The following setup commands download missing assets. The two extra Piper voices are test fixtures only. See the pinned [Ryan](https://huggingface.co/rhasspy/piper-voices/tree/b35e8d70c72a6e090b48d2886a80bce91d8a9593/en/en_US/ryan/medium) and [Southern English Female](https://huggingface.co/rhasspy/piper-voices/tree/b35e8d70c72a6e090b48d2886a80bce91d8a9593/en/en_GB/southern_english_female/low) sources. Their checksums are in [seat_fixtures.py](seat_fixtures.py).

```sh
python seat_fixtures.py --extra
python neural_voice.py
python local_ai.py
```

Run the checks offline after setup.

```sh
python -m unittest test_phase50
python seat_holdout_check.py
python seat_complex_check.py
# Use four available logical CPUs on Linux. Run each probe separately.
taskset -c 1,2,4,7 python seat_load_check.py --accuracy
taskset -c 1,2,4,7 python -c "from seat_load_check import run; run(['seat_field_check.py'])"
python seat_load_check.py --select-four --background-nice 10
```

The [new voice probe](seat_holdout_check.py) pairs each phrase with clean and 18 dB room conditions. It reports first attempts separately from controls. The [complex timing probe](seat_complex_check.py) sends 20 ms frames of 8 kHz mu-law audio through the local listener, story engine and narrator. It times the first audible tap, first audible narration and end of paced playback from the last active input frame. It loops the mark back immediately and checks the acknowledged choice and any requested story detail. The final timestamp includes the duration of the performance.

**Established benchmarks**

| Synthetic directions | Correct first attempt | Corrections on first attempt | Controls held | Wrong endings |
| --- | ---: | ---: | ---: | ---: |
| Original four voices under CPU load | 231/240 (96.25%) | 36/40 | 80/80 | 0 |
| AWB and Kal in clean and noisy rooms | 69/72 (95.83%) | 12/12 | 24/24 | 0 |

The first development run reached 233/240. The final run recovered all nine misses after one clarification. Three equal-priority audio mixers used 72.2% of four shared logical CPUs. AWB missed “catch the last train” in all three conditions on the separate room test. The room test scored 69/72 both alone and with three equal-priority background mixers using 74.8% of four CPUs. The fallback-only control check had zero false directions in 96 cases. The writer grounded 20/20 prompts. All 102 simulated interruptions cleared playback, with a 3 ms maximum clear time.

**Loaded short-command timing**

Each run used the unchanged [120-turn suite](seat_speech_timing.py), three background audio workers at +10 niceness, and four shared logical CPUs. Each group excludes one cold turn. The second group has three simultaneous callers. Timing starts at the last active speech frame and ends at the first audible Foley tap for “go home” or “stay on air” in two synthetic voices. The test checks the ending’s audio pulse.

| Complete run | Under 1 s | Median | p95 | Slowest resolved | Mixer CPU share | CPU steal range |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First | 116/120 | 428 ms | 644 ms | 1,379 ms | 73.7% | 20.3–28.1% |
| Repeat | 120/120 | 425 ms | 593 ms | 951 ms | 74.0% | 8.9–13.0% |

The first run had three late replies and one clarification in group three. Both runs recorded zero timeouts. The repeat passed all 30 concurrent turns with a 734 ms p95. The same code and thresholds produced different results on a shared host. A passing run does not guarantee sub-second performance on every run or a live call.

**Complex spoken directions**

The final solo run used four prompts in each of two synthetic voices, SLT and RMS. Both voices completed all four prompts with the correct acknowledged ending, including the expected family or listener detail in each reason-based direction. Two earlier development runs completed only four of eight, with missed words and timeouts while other jobs were running. These examples informed the recovery logic.

| Measured from last active frame | Fastest | Median | Slowest |
| --- | ---: | ---: | ---: |
| First audible Foley | 603 ms | 1,157.5 ms | 1,417 ms |
| First audible narration | 3,065 ms | 3,621 ms | 3,879 ms |
| Playback complete | 16,767 ms | 19,238 ms | 22,447 ms |

Only **3/8** complex responses began within a second. The performance includes the caller’s taps and Nell’s answering rhythm before the first spoken line. These figures exclude the carrier, network and handset.

When the open transcript contains an unclear lead and a known story detail, Felix can ask PocketSphinx to check the whole sentence at two playback rates. The candidate must agree with the partial direction and the reason. A separate recovery handles a retracted choice followed by an explicit correction. It requires a complete switch with the same correction marker in both readings. Competing refusals, uncertainty and control phrases stay in the decoder vocabulary.

**New voices and unfamiliar wording**

The independent first run scored **14/32 (43.75%)** on directions. Ryan scored 9/16 and Southern English Female scored 5/16. All 16 controls held. There were no wrong endings. The test changes both voices and wording, so it cannot isolate the effect of accent. Both voices missed the two longer train corrections in both audio conditions. Keep this set separate from the established benchmarks. The new probe reports misses and exits with an error on a wrong ending or a failed control.

#### Phase 49 speech recovery

The extra voice test runs the same 96 cases as Phase 48. Each of the 72 directions gets one utterance. The other 24 cases are refusals and ambiguous requests. The test uses synthetic speech for AWB and Kal over an 8 kHz mu-law channel. These examples informed development, so they measure regression performance. Accuracy with unfamiliar human callers is still unknown.

| Additional speech cases | Phase 48 | Phase 49 |
| --- | --- | --- |
| First attempt | 47/72 (65.28%) | 69/72 (95.83%) |
| AWB | 32/36 | 33/36 |
| Kal | 15/36 | 36/36 |
| Clean | 15/24 | 23/24 |
| Room noise, 18 dB | 16/24 | 23/24 |
| Room noise, 12 dB | 16/24 | 23/24 |
| Mid-sentence corrections within the directions | 7/12 | 12/12 |
| Wrong endings | 0 | 0 |
| Controls left unchanged | 24/24 | 24/24 |

All three misses involved AWB saying “catch the last train.” The open transcript sounded like a negative request, so Felix held the decision. The speech check now requires over 95% first attempts, every correction, all 24 controls and zero wrong endings.

The primary Vosk path can ask [PocketSphinx](seat_rescue.py) to check an unclear direction once a take exists. It uses a fresh decoder for each turn. Only complete multiword directions heard at two different playback rates can pass. If a short reading leaves more speech, the fallback considers only a full correction. It can suppress stationary noise in a temporary copy of the audio. Explicit negations, questions and control requests cannot authorize recording or erasure. Without the second decoder the original recognition path remains available.

A [separate test](seat_guard_check.py) withholds the useful primary transcript so the fallback must handle 24 control phrases in four synthetic voices. It covers requests such as “keep the radio off,” questions about Nell and incomplete revisions. All 96 probes held. In development the secondary decoder misheard “off” as “on” and confused a question about Nell with a request to visit her. Both now compete directly in its grammar.

The original matrix scored **232/240 (96.67%)** on the first attempt, including 37/40 mid-sentence corrections, with eight clarifications, zero wrong endings and 80/80 controls held. Three equal-priority background mixers used 57.0% of the four logical CPUs. An earlier 231/240 run fell below the load requirement with only 32.5% background CPU. The final grammar adjustment for story questions was verified on the additional voices and the separate control suite.

The local rehearsal server now renders its welcome and three public studio-knocks lines during startup when Piper is available. The shared lookup never adds a caller’s words or audio. This trades extra startup time for less work during the opening exchange.

#### Phase 49 timing

The complete run after restart passed **120/120 under one second** with no timeouts. Median latency was **434.5 ms**, the 95th percentile was **618 ms** and the slowest reply started at **932 ms**. All 30 turns in the three-caller group passed with a 697 ms 95th percentile. Three background mixers ran at +10 niceness and used 73.7% of four shared logical CPUs (1, 3, 4 and 6). Linux reported 20.8–26.3% steal across those CPUs.

Two earlier runs during development reached 115/120 and 86/120 under a second. The latter recorded 10 timeouts and between 48.9% and 56.5% CPU steal on the four selected CPUs. A subsequent run was interrupted in the fourth group during a workspace restart and is excluded. Host load varied and choosing CPUs once cannot guarantee that they stay available.

The speed check measures 120 warm turns from the last active input frame to the first audible Foley tap, including a group of 30 with three simultaneous streams. It repeats “go home” and “stay on air” in two voices. It does not time all the harder recovery cases, startup, narration, the telephone network or a handset.

To reproduce on Linux, install the dependencies and speech fixtures, then run each probe separately. The timing command samples Linux steal time for five seconds, selects four allowed logical CPUs and holds that selection fixed for the whole probe. Steal time estimates how often the virtual CPUs were unavailable to the guest. The background share uses worker process CPU time divided by four times elapsed wall time. These counters measure different things and should not be added.

```sh
python -m pip install -r requirements-phase7.txt
python speech.py
python seat_fixtures.py
python -m unittest test_phase49
python seat_field_check.py
python seat_guard_check.py
taskset -c 1,2,4,7 python seat_load_check.py --accuracy
python seat_load_check.py --select-four --background-nice 10
```

Choose four CPU IDs available to your process for the fixed-affinity accuracy run. Installation requires downloads when dependencies are missing. The checks themselves can run offline.

#### Phase 48 under CPU load

During a call, Felix now resamples only the new input frames. The speculative silence used to anticipate a pause stays out of that buffer. A unit test checks the incremental result byte for byte against converting the whole recording, including when the caller resumes speaking.

Try “Honestly, I reckon you should go home” or “Go home, hang on, um, stay on air.” Follow with “What if I pick the other one?” to hear the alternative without changing the cut. The dialogue tests include 100 combinations of conversational prefixes and commands. These use text and do not measure how accurately a microphone captures spontaneous speech.

On Linux with four available logical CPUs, run each command separately. Substitute four allowed CPU IDs for the ones below. Install the [speech fixtures](#phase-46-conversation-checks) first.

```sh
taskset -c 1,2,4,7 python seat_load_check.py --accuracy
taskset -c 0,3,6,8 python seat_load_check.py
taskset -c 4,5,7,8 python seat_load_check.py --background-nice 10
python seat_field_check.py
```

Three background processes continuously resample and mix audio. They run at the same priority as speech by default. The third command lowers only the background workers’ priority by 10 nice points. Use `nice -n 10` when launching noninteractive audio jobs alongside the server on Linux to apply that policy. This leaves the live service at its normal priority. Each probe shares the same four logical CPUs with those workers. The harness divides the workers’ combined process CPU time by four times the elapsed wall time. It rejects a failed worker or a background share below 50%. This measures contention on one host. It does not simulate a carrier or guarantee a response time on a different host.

| Existing probe | Result under load | Background CPU share |
| --- | --- | --- |
| 240 directions plus 80 controls | 230/240 first attempts (95.83%), 240/240 after one clarification, 80/80 held | 68.5% |
| 120 warm choices | 120/120 under one second, zero deadlines missed | 74.0% |

The accuracy probe used two decoding workers. Before the final optimization a separate run without the three background workers scored 230/240 (95.83%) on first attempts. Both runs resolved 37/40 corrections on the first attempt, with three clarifications. No direction was inverted. The latency probe separately replays two commands in two voices, using four groups of 30 warm turns. The second group runs three calls at once. Each group excludes one cold turn. The clock runs from the last active frame to the first audible Foley tap, with the selected branch checked in the audio. It excludes model startup, spoken narration and network transit.

Two development runs missed the timing target. With equal priority, 118/120 were under one second (maximum 1,062 ms, 73.8% background CPU). Lowering worker priority alone yielded 113/120 (one clarification, maximum 1,413 ms, 71.2% background CPU). Both used CPUs 0, 3, 6 and 8.

The final version skips extra phrase recovery when a short choice can already follow the normal validation path. After the endpoint detector has observed at least three quiet frames, one final frame of digital silence allows speculative decoding. The completed input must still match byte for byte before playback. For the final timing run, we picked four CPUs with lower recent Linux steal time and used the same three background jobs with a +10 nice adjustment. Host conditions varied, so the runs do not isolate the impact of any one change.

The final median was **426.5 ms**, the 95th percentile **588 ms** and the slowest response **686 ms**. All four groups passed 30/30. The three-caller group had a 424.5 ms median and a 586 ms 95th percentile. These figures describe the tested configuration. They do not establish a worst-case bound under arbitrary CPU contention.

#### Two additional voices

The extra 96 cases use Flite AWB and Kal, absent from the earlier matrix. Each speaks 12 directions and four controls in clean audio and with low rumble plus filtered noise at 18 and 12 dB signal-to-noise ratios. The signal passes through the 8 kHz mu-law pipeline. The same examples were used for diagnosis and retesting, so this is a regression set. There are no recordings from human callers.

| Additional cases | Phase 47 | Phase 48 |
| --- | --- | --- |
| AWB first attempts | 28/36 | 32/36 |
| Kal first attempts | 14/36 | 15/36 |
| All first attempts | 42/72 | 47/72 (65.28%) |
| Mid-sentence corrections within those directions | 5/12 | 7/12 |
| Wrong endings | 2 | 0 |
| Refusals and ambiguous choices held | 24/24 | 24/24 |

The additional voices fall short of 95%. Kal accounts for 21 of the 25 unresolved directions. The two earlier errors came from “go home, wait, stay.” Felix now checks for more voiced audio after the narrow decoder's final word and can ask again instead of playing the first ending. For unclear longer commands, two readings at different speeds must agree before the new recovery path accepts a direction. Press **5** for home or **6** to stay if speech remains unclear.

#### Phase 47 speech accuracy

Try “Go home. Actually, stay.” Then reverse it with “Stay. Actually, go home.” Felix should play only the final choice. Try “Go home. Actually, maybe stay.” Felix should ask for clarification and keep the previous ending.

For unclear short commands, the Seat recognizer can take a second look at the same recording. It shortens digital silence in a working copy, leaving the original turn and endpoint untouched. Two readings of a correction must agree on the marker and the replacement. Every word from the marker onward needs at least 0.85 confidence. The discarded first direction never becomes the reason for the new one. A recognized refusal after the marker blocks this recovery. For short directions without a correction, Felix checks agreement across playback rates or vocabularies. All recognition uses the existing local Vosk model.

| Same synthetic cases | Phase 46 | Phase 47 |
| --- | ---: | ---: |
| Correct on first attempt | 201/240 | **230/240 (95.83%)** |
| First-attempt corrections, included above | 20/40 | 37/40 |
| Needed one repeat | 39 | 10 |
| Correct after at most one repeat | 240/240 | 240/240 |
| Refusals and ambiguous choices held | 80/80 | 80/80 |
| Wrong endings | 0 | 0 |

The Phase 47 run used the [same phrases, voices and conditions](#phase-46-conversation-checks) in a loopback-only environment. First attempts by voice were 51/60 for US SLT, 60/60 for US RMS, 59/60 for UK Alba and 60/60 for the Indian English voice. Three corrections still needed clarification, all with US SLT. One had added noise, one was sped up and one included a pause. This is a regression test on fixtures used during development. It does not measure accuracy with unseen speakers, end-to-end call timing or real telephone audio.

#### Phase 46 conversation checks

Ask “What if nobody listens?” or “What scares you?” before deciding. Felix answers from the story without choosing for you. These are authored replies. The unit tests exercise 100 questions, 100 directions, 100 ambiguous or negative suggestions, 100 memory and erasure cycles and 100 interruptions with late playback marks. These checks bypass speech recognition.

The separate speech test sends 16 phrases through four synthetic voices and five conditions each. It uses two US Flite voices and optional Piper voices for [British English](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_GB/alba/medium) and [Indian English](https://huggingface.co/navgurukul-ai-labs/text-to-speech-en-IN-piper). Review the voice providers’ terms before downloading. With the local phone dependencies, Vosk and FFmpeg with Flite installed, run the first command once online to install and verify the two test voices. The second needs only local files. For strict isolation, disconnect external networking after setup and allow only loopback during tests. The server never downloads or uses these fixtures.

```sh
python seat_fixtures.py
python seat_speech_matrix.py --workers 3
```

Each phrase is tested clean, with noise, sped up by resampling, with 20 ms of missing audio and with a 220 ms pause. The test uses 8 kHz mu-law, the speech detector, local recognizer and decision handler. It measures choice accuracy without real-time pacing. Only a request for clarification permits a second spoken attempt in the same voice and condition. A wrong ending fails immediately in the score, even if a later turn corrects it. The first-attempt target now requires more than 95% of 240 positive directions (at least 229 correct), with all 80 refusals or ambiguous choices held. Four synthetic voices cannot establish performance for human callers.

The Phase 46 run reused the 64 locally synthesized waveforms and ran recognition in an isolated network namespace. **201/240 (83.8%)** were correct on the first attempt. The 95% check failed. All 39 remaining directions succeeded after one spoken clarification, with no wrong endings. Twenty of those repeats came from the two self-corrections and nine from “finish the show”. These results describe the same synthetic fixtures used during development. Test with new speakers before drawing conclusions about accents.

| Voice | First attempt | Needed a repeat | Correctly held |
| --- | ---: | ---: | ---: |
| US Flite SLT | 45/60 | 15 | 20/20 |
| US Flite RMS | 57/60 | 3 | 20/20 |
| UK Piper Alba | 49/60 | 11 | 20/20 |
| Indian English Piper | 50/60 | 10 | 20/20 |

#### Phase 47 timing

The final run used the unchanged Phase 46 command and deadlines in a fresh Linux environment. It measured the first audible tap after the last active speech frame. The corrections and distorted phrases above are tested separately for accuracy.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 taskset -c 0,3,6,8 python seat_speech_timing.py --suite
```

| Group | Streams | Under 1 second | Median | 95th percentile |
| --- | ---: | ---: | ---: | ---: |
| First | 1 | 30/30 | 426.5 ms | 587 ms |
| Concurrent | 3 | 30/30 | 428 ms | 592 ms |
| Repeat | 1 | 30/30 | 429 ms | 588 ms |
| Final | 1 | 30/30 | 425.5 ms | 593 ms |
| Overall | | **120/120** | **427 ms** | **588 ms** |

All 120 choices were correct with no timeouts. The slowest took 637 ms. Model loading took 1.00–3.96 seconds per group. The four excluded first turns took 438, 423, 426 and 421 ms.

**Observed variability.** Four previous complete runs of this revision on a contended virtual machine reached 112, 90, 83 and 89 responses under one second, with 1, 23, 32 and 23 timeouts respectively. The first used the command above. Changing core assignments, including an experimental dynamic assignment in the third run, did not reliably solve contention. No scheduling changes are installed by the application. The final result came from one full run after the environment restarted. Reserve CPU capacity and repeat the benchmark on the intended host before making a latency commitment.

#### Phase 46 timing

The final run used the same suite and deadlines as Phase 45. On Linux the command was `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 taskset -c 0,3,6,8 python seat_speech_timing.py --suite`. These four virtual CPUs had relatively low contention on this host. Choose available cores on your machine. This setting applied only to the test process.

| Group | Streams | Under 1 second | Median | 95th percentile |
| --- | ---: | ---: | ---: | ---: |
| First | 1 | 30/30 | 441 ms | 649 ms |
| Concurrent | 3 | 30/30 | 597 ms | 925 ms |
| Repeat | 1 | 30/30 | 483.5 ms | 664 ms |
| Final | 1 | 30/30 | 443 ms | 599 ms |
| Overall | | 120/120 | 460 ms | 723 ms |

The maximum was 939 ms with zero timeouts. Model startup took 2.97–3.17 seconds. The four excluded first turns took 426, 539, 432 and 585 ms. Before streaming the second decoder, 108/120 met the target. With the new code and unrestricted CPU scheduling, 116/120 met it, two responses took over a second and two timed out. The passing result is a controlled measurement. Host contention can still affect latency.

#### Phase 45 results

Run `python seat_speech_timing.py --suite` with installed models to repeat the test. The Phase 45 run resolved **120/120** choices with zero retries. All 120 started playing the caller’s tap in under a second. The slowest response took 741 ms.

| Group | Streams | Under 1 second | Median | 95th percentile |
| --- | ---: | ---: | ---: | ---: |
| First | 1 | 30/30 | 501.5 ms | 641 ms |
| Concurrent | 3 | 30/30 | 505.5 ms | 677 ms |
| Repeat | 1 | 30/30 | 448 ms | 604 ms |
| Final | 1 | 30/30 | 437.5 ms | 585 ms |
| Overall | | 120/120 | 464 ms | 645 ms |

Model loading took 2.52–3.51 seconds. The four excluded first turns took 699, 482, 522 and 424 ms after loading. An earlier revision resolved all 120 but missed the one-second goal twice (1,110 and 1,210 ms). The final revision picks up pending input immediately and starts provisional recognition earlier. The endpoint and retry deadline stayed the same. These results apply to the four synthetic samples on this machine. Test noisy speech, human corrections and actual telephone playback separately.

A separate 102-choice stress run measured 16.3 ms at the 95th percentile from a known choice to the first audible tap and 1 ms from interruption to a local clear. The keypad probe resolved 30/30 warm choices under one second. Neither figure includes speech recognition.

#### Phase 44 baseline

| Probe | Result | Median | 95th percentile |
| --- | --- | ---: | ---: |
| Last active speech frame to first audible tap | 30/30 warm choices correct, 24 under one second | 704 ms | 1,251 ms |
| Three simultaneous speech streams to first audible tap | 30/30 warm choices correct, 30 under one second | 753.5 ms | 922 ms |
| Single caller repeat | 28/30 correct, 24 under one second, two retries | 768 ms | 1,456 ms |
| Single caller with recognition timing instrumentation | 30/30 correct, 26 under one second | 735 ms | 1,100 ms |
| Keypad choice to first audible tap | 30/30 warm choices under one second | 1.6 ms | 2.7 ms |
| Three concurrent choices to first audible tap | 102/102 interrupted and erased | 9.0 ms | 22.3 ms |
| Interruption request to local clear | 102/102 cleared | 0.3 ms | 1.7 ms |

The four speech runs resolved 118/120 warm choices. Percentiles include successful replies only. The repeat run failed its all-choices assertion when two “stay on air” turns reached the deadline. Both produced the repair signal. The harness uses silence in place of the spoken retry. The next instrumented run passed without changing the deadline. This variability rules out a one-second guarantee.

Before the effect optimization, a preliminary run during other test activity resolved 28 of 30 warm speech turns. Two turns produced no audible choice. The isolated run above followed the sound rendering optimization and used the same four speech samples. Machine load and the code both changed. The difference cannot be attributed to either alone. The samples cover two phrases in two synthetic voices. A real caller test still needs a quiet room, background noise, varied voices, interruptions, and separate timestamps for the first cue and the first spoken word.

Session counters report endpoint silence (`endpoint_ms`), final recognition and choice checking (`recognition_finish_ms`), decision writing (`decision_ms`), synthesis on cache misses (`narration_ms`) and time from sending a mark to its return (`mark_return_ms`). Work overlaps playback, so these times should not be added together.

### Audio and privacy

The stream may deliver frames from connection time. Before the initial acknowledgement, the gateway validates framing and the adapter discards audio. It ignores early recording keys. After the notice, live speech detection uses a temporary audio window and local recognition. **Only keypad 1 starts a take.** Speech, background noise and story choices cannot start one. Borrowing avoids creating a personal take. It does not disable live speech processing.

Zero, stop and disconnect clear session audio, derived timing, dialogue, buffered speech and pending output. A cancelled native worker can finish privately with its own draft. It cannot restore erased state. This is application-level cleanup, not guaranteed memory overwriting. Application counters exclude phone numbers, audio and transcripts. The admission service temporarily keeps call identifiers to suppress retries. Test tools can print synthetic dialogue.

No provider account or hosted logs were accessed. Before activation, verify carrier metadata retention, recording settings, proxy logs, crash reports and access logs separately. Do not log request bodies, audio, signature headers, tickets, transcripts or caller identities. Erasing in Foley cannot remove any independent provider records.

### Reproduce the entry checks

Run from the repository root with the dependencies below. The first command uses synthetic audio only. The second uses Vosk and Flite. The third adds local Piper, Qwen and a disposable TLS certificate. The fourth exercises 20 fixed text prompts with local Qwen, counts fallbacks separately and requires at least 16 grounded model lines. These fixtures are regression tests. Human listening and blind paraphrases need separate evaluation.

```sh
python -m unittest test_seat_entry test_inbound_slots test_seat_dialogue test_seat_audio
python seat_voice_check.py
python phone_socket_check.py --seat
python seat_reason_check.py
```

The local reference run resolved 20 direct or revised text decisions and asked for clarification on 10 ambiguous or negated inputs. The separate Qwen run produced 20 of 20 model responses with a matching topic word, with no fallback on that run. Concurrent heavy tests caused earlier timeouts. Topic matching does not score acting or conversational quality. The open recognizer missed some longer reasons in synthetic telephone audio, and can confuse “can” with “can't”. Treat these as text results and test speech separately.

The encrypted loopback rehearsal measured 5.60 seconds of audio before speech enabled and 12.70 seconds for both prompts combined. Those are packet durations at 8 kHz, excluding network delay and model startup. The automated checks do not establish first-time usability. For a separate listening test, let five new callers try without coaching. Measure from the first audible greeting to a valid recording or borrowing action. Report the number who start within 15 seconds, with a target of at least four. Keep only anonymous counts and elapsed times.

## Repeat inbound calls

The default configuration exposes no phone routes. Leave `FOLEY_PHONE_MODE` unset for local work. These checks use synthetic callers and local connections only.

```sh
python -m unittest -v test_inbound_slots
python inbound_load_check.py
python phone_preflight.py --tls
python phone_preflight.py --models --tls
```

The load check requires a Unix host. It measures process peak memory and timer lag during two rounds of three concurrent ASGI streams with synthetic narration. Each stream records its own knock pattern and replays its own mix. The model preflight separately exercises the pilot and repeat gateway over loopback HTTPS and WSS with real local models. These checks cannot measure handset delay, carrier billing or simultaneous model quality.

| Factory | Gate | Capacity | Stream deadline |
| --- | --- | --- | --- |
| `create_app` | `one-inbound-test`, specific caller, persistent marker | One attempt | 90 s |
| `create_inbound_app` | `repeat-inbound`, signed inbound request to configured account and number | Three pending or active calls combined | 180 s |
| `rehearsal_app` | In-process fixtures only, never expose | Four per instance | 90 s |

The repeat factory requires the configured HTTPS origin, account SID, destination number and private auth token listed below. It accepts callers without a caller allowlist. Only enable it after verifying funding, consent, proxy configuration and spending controls. The service initiates no outbound calls. Its deadline cannot cap carrier charges.

**Single worker.** The factory loads the speech, narration and writing models before serving. Keep the signed POST and socket upgrade on the same event loop. Every reservation expires after 30 seconds without a successful start. Expired entries are reclaimed on admission, claim or drain checks. The stream must present the original call SID and one-use ticket. A short in-memory history suppresses duplicate webhook admissions for up to five minutes or 4,096 entries. Reconnecting with a new call SID needs no reset.

**Shutdown and recovery.** Before stopping a worker, call `app.state.drain()` on its event loop and wait for `app.state.drained()` to become true. These controls have no HTTP route. Already issued tickets remain valid until expiry. Allow active calls to finish. Native work can outlive cancellation and stays counted until completion. Three concurrent jobs are permitted. An overloaded turn uses the existing retry recording. A forced restart loses active calls, tickets and retry history. Restart the same build, wait for model loading and use a fresh call. Verify this sequence on the intended host before accepting real callers.

## Original pilot and general studio controls

Use **#** to enable voice in the original pilot. Ask Felix to “cast my sound”. Say “cast rain” or “cast bell” to confirm a role. For The Last Seat, say “go home” or “stay on air”. If recognition misses, **7** outside The Last Broadcast starts the suggested role and **5** or **6** chooses the ending. **3** replays and **0** erases. The spoken code recreates the branch in the browser. Audio is never transferred by the code.

Run `python -m unittest test_soundcast` for the local fixtures. The separate `rehearsal_app()` factory uses a reserved invalid hostname and a public dummy signing key exclusively for in-process tests. Never expose it on a network. Its default session waits for the disclosure acknowledgement and admits four sessions per instance. The tests overlap three simulated WebSockets, return for a fourth session and check rejection after the allowance is spent. They use fixture narration. They do not establish capacity for simultaneous model inference. The external pilot stays disabled by default with its original one-call gate.

## Verify the phone path locally

Run these checks with Python 3.12, the pilot dependencies and the OpenSSL CLI. The second command also needs the local models described below and FFmpeg with Flite.

```sh
python phone_preflight.py --tls
python phone_preflight.py --models --tls
```

The encrypted test uses a disposable loopback certificate, synthetic credentials, a signed HTTPS webhook and a secure WebSocket. With models enabled it sends a three-knock take, interrupts playback, speaks a submarine pitch, checks the returned audio and story, acknowledges playback, erases the take and hangs up. It cannot validate a public reverse proxy, carrier audio or real Twilio delivery.

The adapter prepares fixed lines at startup. It keeps reading input while a reply renders, discards interrupted replies and uses a retry line after a 24-second processing timeout. A cancelled worker can finish computing privately. Session counters track missing audio samples, interruptions and stale playback acknowledgments. For speech, `last_first_frame_ms` measures time from the end of speech detection to the first outbound frame, excluding caller network and handset delay.

### Early audio and scene writing

For a first improvisation in a known setting with a single sound, the adapter starts sending complete 20 ms frames of the actual opening while Qwen writes. It checks those frames against the final mix and sends only the remainder, including any partial frame and a single completion mark. Layered mixes and retakes that could restore an older scene wait for the completed mix. A cut or timeout clears pending audio. The first frame measures responsiveness, not the time needed to finish generating the story.

In the ready state, a short recognition pass checks eight explicit “improvise a …” requests. Only a complete match with sufficiently confident words can take this path. Other speech goes through open transcription. The endpoint detector waits for 21 quiet frames (420 ms) before recognition. Measure that wait separately from server processing, transport and handset playback.

In The Last Seat, try “what did you hear”, “how do you feel” or “make me laugh”. The active role and ending determine Felix’s aside. The response uses the shared script in seat.json and does not replace the current cut.

The local writer primes a shared example prompt at startup. Each scene gets an independent open draft with a 2.4 second budget checked between tokens. Prompt processing and repairs can take longer. A failed draft can use up to two more seeds if less than 1.45 seconds have elapsed before each retry. All drafts share the original deadline. The writer declines simultaneous access. Opening audio can play while the reveal is being written.
The writer discourages single-token echoes of the prop, actor and demonstration objects. It checks for sentence punctuation between tokens to stop decoding after a complete line. Validation still applies to every draft.

A rejected draft has one opportunity for a short model-generated repair if the first pass took at most 2.5 seconds. A grammar constrains the color and noun to words that fit the scene and excludes recent words. The result passes the same scene checks. The optional afterword uses a related vocabulary and the shared score. If the model is unavailable, slow or returns unusable text, the authored alternatives stay available.

For the separate browser rehearsal, run `python serve_demo.py` and then `python keypad_check.py` with Playwright and Chromium installed. The test supplies a synthetic microphone and mocked browser speech controls at two viewport widths. The browser keypad never connects to the pilot.

## The Last Broadcast

In the local media rehearsal, press **1** and knock three times or use the studio sound. Press **#** for speech, then say “play the last broadcast” or press **4**. While the story is active in voice mode, **5** and **6** select the first and second choices, **7** rewinds, and **3** replays. Leave voice mode with **#** to use the standard genre keys. **0** clears the take and exits voice mode.

- Try “light the lamp, actually ring the bell”, “why”, “story so far”, “make it gentler”, “rewind” and “what happens next”. The final question adds a short afterword outside the recorded scene. The four authored routes have alternate resolutions for a delayed third knock.
- With a lead cue loaded, say “record atmosphere” or “record reply” and make a sound for three seconds. Say “clear atmosphere” or “clear reply” to remove just that layer. A quiet input asks for another take. “Use silence” is an intentional treatment.
- Say “bookmark” after choosing a branch. “Resume lamp” or “resume bell” recreates act two in any call. This is a public story address, not stored caller history.
- [The shared score](broadcast.json) contains text. The similarly named file in the demo folder holds prerecorded browser audio. Regenerate that pack after editing dialogue. Browser downloads and generated prop details remain browser features.
- Run `python story_voice_check.py` with Vosk and FFmpeg installed to test two synthetic voices through mu-law encoding. A second speech pass can select reversible story directions only. The call still needs explicit input for recording or deletion. The local gateway tests use independent sessions and a finite synthetic allowance. The real pilot still admits one authorized caller once.

## Line 13 on the phone adapter

With speech enabled via **#**, say “Play line thirteen”. The adapter uses your current signal or supplies studio knocks. Say “answer” or “trace” to hear the ending alone. Press **3** to replay the full story with that ending. **0** erases it. This is an authored branch, separate from model improvisation. The pilot uses the same [script](line13.json) as the browser. The browser's compressed voice pack is built with `python make_line13.py` using FFmpeg with Flite and libmp3lame. Regenerate the pack when editing the script. WAV downloads are browser-only.

## One take, two scenes

This sequence is implemented in the offline phone rehearsal. The live pilot stays disabled by default.

1. Press **1** and make three taps within three seconds. Try two quick taps and a longer wait before the last. Felix chooses the second ending when the last gap is at least 350 ms and at least 1.55 times the first gap. Other takes use the first ending. If the timing is unclear, Felix keeps usable audio without claiming to hear three taps.
2. Press **5** for the courtroom or **8** for space. The same recording becomes a gavel or launch code. **3** replays, **9** switches endings manually and **0** erases the session content and disables chat.
3. With a listener installed, press **#** to enable speech. Try “Wait, make it a courtroom”, “Turn my knocks into a launch code” or “How did I do?” The timing note describes the original selection even after a manual switch. Recording and erasure remain keypad actions.

The standard browser recorder uses two seconds. Keypad 1 and the phone use three. Both measure onsets in 10 ms frames. The phone uses its own scripts and synthesized narration. The local studio retains manual ending control.

Run `python -m unittest test_phone_story test_rhythm_parity` with Node on PATH to compare synthetic input with the browser classifier. The default preflight below also passes a delayed take through a signed local session and checks the returned caller audio across two scenes with a silent test narrator.

## Sound effects

With chat enabled and a cue loaded, say “add rain”, “add sparks”, “add applause”, “add footsteps”, “use silence” or “use original sound”. These treatments leave the captured cue intact. A quiet capture still requests a retry. A pause is intentional. A new recording, studio take or erasure clears the previous treatment.

Run `python -m unittest test_sound_desk` with Node on PATH for seven synthetic browser and phone comparisons and an audio replay check. These fixtures do not measure recognition accuracy on real handsets.

## Run the rehearsal

Use the Python 3.12 and FFmpeg environment described in [the README](README.md). Install the dependencies in `requirements-phase7.txt` and the three model files using the README's optional setup. Once installed, these commands run locally.

```sh
python verify.py
python phone_preflight.py
python phone_preflight.py --models
```

The first command uses loopback port 8765. The phone checks use a reserved .invalid hostname for signature fixtures. They exercise the in-process ASGI client and a real WebSocket on a temporary loopback port with proxies disabled. They strip provider configuration from child processes, invent signatures and store an empty admission marker in a temporary folder. They do not need a Twilio login. The model run also sends a synthetic voice question to the signed stream and interrupts playback. No audio captures are requested.

## How a future pilot would work

1. The operator verifies credit eligibility, spending restrictions, caller permission and transport costs before provisioning anything. If coverage cannot be confirmed, keep using the rehearsal.
2. Use a single process with a persistent writable volume and a trusted TLS proxy. The local studio and its WebSocket must remain private. Route only POST `/voice` and the WebSocket upgrade at `/media` to the phone service. Disable request body, query, WebSocket payload and signature logging. Preserve the original paths and signature header. Do not put secrets in a URL.
3. The ASGI entry point is `phone_app:create_app` in factory mode. A local launch for an already configured environment is `python -m uvicorn phone_app:create_app --factory --host 127.0.0.1 --port 8766 --workers 1 --no-access-log --ws-max-size 8192`. With the default environment it exposes no phone routes. Keep single-worker routing because the matching stream ticket lives in memory.
4. For a future authorized test only, use the exact public HTTPS origin plus `/voice` as the inbound POST handler. The handler returns either Reject or Connect with a bidirectional Stream, followed by Hangup. On connection, the signed handshake and start frame must bind to the account, call, stream and unused ticket. The ticket expires after 30 seconds.
5. Press 2 for studio knocks, 5 for comedy, 3 to replay and 1 to record three seconds. Press # to opt into voice chat, ask how to make rain, then interrupt Felix. Press # again to disable chat or 0 to erase the session and disable chat. Star interrupts playback. Phone audio is processed in memory. Twilio transports inbound audio as soon as the stream connects, even while the application is ignoring it.
6. Confirm the call ended, restore the previous inbound handler, disconnect ingress, unset the mode and stop the worker. Review provider usage separately. Preserve the consumed marker. A failed handshake also consumes the slot. Do not remove it or switch volumes to retry automatically.

## Configuration reference

Keep values outside the repository and supply them privately through the environment. The tests never require real values.

| Variable | Meaning |
| --- | --- |
| FOLEY_PHONE_MODE | Leave unset. Only `one-inbound-test` enables the pilot factory. |
| FOLEY_PUBLIC_ORIGIN | Fixed HTTPS hostname without a path, slash or port |
| TWILIO_ACCOUNT_SID | Expected account identifier |
| TWILIO_AUTH_TOKEN | Primary validation token, kept private |
| FOLEY_ALLOWED_CALLER | One expected calling number in international format |
| FOLEY_PHONE_NUMBER | One expected destination in international format |
| FOLEY_SLOT_FILE | Absolute path to an initially absent file inside a private persistent directory |

The service admits one matching webhook by exclusive file creation. The caller check filters traffic, it does not authenticate a person. After startup the idle timeout is 15 seconds, extended to 35 seconds while generating speech. The 90-second WebSocket deadline starts after the upgrade. It is not a carrier billing cap. The admission marker requires durable storage. Replacing a container with an empty volume removes its protection. A proxy must allow the connection to stay open long enough for the pilot.

## What remains unverified

Real TLS termination, carrier signatures and audio timing, speech in a noisy room, handset echo, billed duration and teardown all need a supervised live test. If the callback is rejected, check the exact URL, signature forwarding and primary token privately. Never turn signature checks off. If a call drops during speech generation, check CPU contention and the idle deadline before trying another call.

[Twilio Media Streams events](https://www.twilio.com/docs/voice/media-streams/websocket-messages) · [Stream TwiML](https://www.twilio.com/docs/voice/twiml/stream) · [Webhook validation](https://www.twilio.com/docs/usage/security)

### Rehearse casting locally

With the offline recognition model installed and FFmpeg built with Flite, run
`python casting_voice_check.py`. Two synthetic voices exercise six roles, both
endings and negative controls through 8 kHz mu-law audio. In the original pilot,
a low-confidence “go home” needs agreement between two command vocabularies.
This check makes no calls and does not measure carrier delay.
