# The listening room

Run `npm ci` and `npm run build` here with Node 22. Commit the generated demo/room.js with source changes. No browser CDN or API key is needed. If the MP3s change, run python peaks.py before building to regenerate waveform data. Keep scenes.js ahead of room.js in the page.

From the repository root run `python -m http.server 8989 --bind 127.0.0.1 --directory demo`. In a second shell run `python remix_check.py` with Playwright Chromium installed. Run `python gallery_check.py` separately for the offline tracks. Publish the contents of demo/ at the Pages root, keeping the MP3s beside index.html.

## What happens when you record

After permission, MediaRecorder captures two seconds. The browser stops the mic, trims the lead-in, fits the take to the one-second cue, then mixes a separate WAV for each story. The dialogue and waveform overview are from the original tracks. Restore original releases the temporary audio URLs. Refreshing clears the take. Only the download button saves a copy.

## Design and sources

The five sleeve illustrations are original SVG in Sleeve.jsx. React Bits [ClickSpark](https://github.com/DavidHDev/react-bits/tree/main/src/content/Animations/ClickSpark) is installed as source and used on the play button. The [Unsloth Studio frontend](https://github.com/unslothai/unsloth/tree/main/studio/frontend) inspired keyboard hints and motion preferences. These controls are independently implemented. No Unsloth code, weights or training runtime are bundled.

Fraunces, DM Sans and Caveat are served locally. See [notices](../demo/NOTICE.txt) for fonts, React and React Bits including its Commons Clause.
