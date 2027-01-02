"""Independent, local full-command check for unclear reversible directions."""
import audioop
import re

from seat_dialogue import INTENT, NEGATIVE, UNCERTAIN, interpret, normalize

# These compete with commands but are never executable.
OPPOSITES = ('keep the radio off','turn the radio off','do not keep the radio on',
             'do not finish your shift','never stay on air','leave the radio off',
             'what if you take the train')
FRAGMENTS = ("go home wait", "stay wait", "go home actually", "stay actually")
BLOCKERS = (
    'tell me about your sister', 'tell me about nell', 'who is your sister',
    'tell me about the train', 'tell me about the station', 'tell me about yourself',
    'did you say go home', 'do you want to stay', 'please stop', 'should i go home',
    'what if i stay', 'can i stay', 'how do i get home', 'stay or go home',
    'may i stay', 'go somewhere else', 'can you hear me', 'i am not sure',
    'can you go home', 'what happens next', 'you should not stay', 'you should not go home',
    'take me home', 'what is your name', 'can i try again', 'call me', 'play it again',
    'maybe stay', 'not now', 'can i change my mind', 'i need more time', 'i want to go home',
    'come back tomorrow', 'what was my choice', 'hang on', 'stop recording', 'erase my take',
)
PROTECTED = re.compile(
    r"\b(?:if|unless|but|why|what|who|would|could|can|which|whether|maybe|perhaps|"
    r"tell|ask|explain|off|cancel|erase|delete|forget|record|borrow|cut|replay|repeat|stop|unsure|"
    r"either|neither|both|instead|because|since|joking|kidding|changed my mind)\b")


def acoustic_reader(revision_only=False, *, streaming=False):
    # Keep the mutable acoustic state and word timings local to this turn.
    from pocketsphinx import Decoder
    # Keep more competing word paths for noisy directions. Corrections
    # already have an acoustic anchor and use the smaller search.
    beam, phone, word = ((1e-54,1e-50,1e-46) if revision_only else (1e-85,1e-70,1e-65))
    return Decoder(lm=None, loglevel='FATAL', remove_noise=False, bestpath=False,
                     ds=2 if streaming else 1, topn=2 if streaming else 4,
                     beam=beam, pbeam=phone, wbeam=word)


def decoder(grammar, revision_only=False, *, reader=None):
    if reader is None:
        reader = acoustic_reader(revision_only)
    # A short-command search needs incomplete alternatives. When the main
    # recognizer already found trailing speech, only a complete revision can win.
    fragments = () if revision_only else FRAGMENTS
    phrases = dict.fromkeys(OPPOSITES + grammar + fragments + BLOCKERS)
    known = [p for p in phrases if all(reader.lookup_word(w) for w in p.split())]
    reader.add_jsgf_string('seat', '#JSGF V1.0; grammar seat; public <choice> = '
                           + ' | '.join(known) + ' ;')
    reader.activate_search('seat')
    return reader


def trailing_voice(pcm, end):
    """Ignore a short final consonant and stationary noise after a narrow match."""
    start = int((end + .16)*16000)*2
    levels = [audioop.rms(pcm[i:i+640],2) for i in range(start,len(pcm)-639,640)]
    floor = max(450, audioop.rms(pcm,2)*.55)
    return sum(level>floor for level in levels)>=4


def suppress_noise(audio):
    """Estimate steady room noise from the quieter windows within this turn."""
    import numpy as np
    end = (len(audio.rstrip(b'\0')) + 1) // 2
    if end < 1024 or sum(audioop.rms(audio[i:i+320],2) < 100
                         for i in range(0,2*end-319,320))>=2:
        return audio
    samples = np.frombuffer(audio,'<i2').astype(float)
    window = np.sqrt(np.hanning(257)[:-1])
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(samples,(128,256)),256)[::128]
    spectrum = np.fft.rfft(frames*window)
    power = abs(spectrum)**2
    floor = np.percentile(power[:end//128],20,axis=0)
    gain = np.sqrt(np.maximum(.02,1-3*floor/np.maximum(1,power)))
    output = np.zeros(len(samples)+384)
    for i, frame in enumerate(np.fft.irfft(spectrum*gain)*window):
        output[i*128:i*128+256] += frame
    return np.clip(output[128:128+len(samples)],-32767,32767).astype('<i2').tobytes()


def read(reader, audio, rate):
    # Discard at most 340 ms of *digital* silence, never a quiet consonant.
    last = len(audio.rstrip(b'\0'))
    audio = audio[:max(last + last%2, len(audio)-5440)]
    pcm = audioop.ratecv(audio,2,1,8000,rate,None)[0]
    reader.reinit_feat()
    reader.start_utt()
    try:
        reader.process_raw(bytes(3200)+pcm+bytes(1600),False,True)
    finally:
        reader.end_utt()
    result = reader.hyp()
    if not result or result.score < .42:
        return ''
    # A partial hypothesis can leave a correction labelled as silence.
    words = [s.end_frame for s in reader.seg() if not s.word.startswith(('<','(','['))]
    if not words or trailing_voice(pcm,(words[-1]+1)*.01-.10):
        return ''
    return result.hypstr


def eligible(text, narrow, tail):
    words = normalize(text)
    if (not words or len(words.split())>6 or '?' in text or NEGATIVE.search(words)
            or PROTECTED.search(words) or words in ('help','wait','or','actually')):
        return False
    decision = interpret(text)
    if decision and (decision[0] or UNCERTAIN.search(words) or len(INTENT.findall(words))>1):
        return False
    if re.search(r'\b(wait|actually|scratch that|i mean|hang on|make that)$',words):
        return False
    if not tail and narrow and not decision and len(words.split())<=len(narrow.split()):
        return False
    return True


def recover(audio, text, narrow, tail, grammar, commands, revisions):
    if not 9000 <= len(audio) <= 48000 or not eligible(text,narrow,tail):
        return ''
    try:
        reader = decoder(grammar,tail)
        # Only a complete correction can explain speech after the narrow match.
        if tail:
            audio = suppress_noise(audio)
        vote = None
        rates = (16000,16400,14400) if tail else (16000,15200,14400,12800)
        for rate in rates:
            if rate == 12800 and not vote:
                break
            heard = read(reader,audio,rate)
            if not heard:
                continue
            if heard not in commands or len(heard.split())<2:
                return ''
            if tail and heard not in revisions:
                return ''
            if heard not in revisions:
                goal = interpret(heard)
                if not goal or not goal[0]:
                    return ''
                if any(m.lastgroup != goal[0] for m in INTENT.finditer(normalize(text))):
                    return ''
                if narrow and len(narrow.split())>1 and interpret(narrow)[0]!=goal[0]:
                    return ''
            if vote and heard != vote:
                return ''
            if vote == heard:
                return heard
            vote = heard
    except (ImportError, OSError, ValueError, RuntimeError):
        # Keep Vosk usable on installations without the optional decoder.
        return ''
    return ''
