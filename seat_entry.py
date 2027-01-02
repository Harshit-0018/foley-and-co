"""The Last Seat on the repeat line and its offline rehearsal."""
import asyncio
import audioop
import base64
import time
import re
import json
import seat_replies
import seat_rescue
from seat_rescue import trailing_voice
from dataclasses import replace
from seat_dialogue import NEGATIVE, UNCERTAIN, interpret, normalize, phrases, CLARIFY, IMAGES, INTENT
from contextlib import aclosing

from rehearsal_stream import RehearsalStream
from soundcast import SCORE, cast_lines, seat_turn, suggest
from speech import Listener, PartialTranscript, recognize_choice, choice_result
from studio import RATE

WELCOME = 'Felix here, your AI director. Nell is holding my train. I process speech live.'
OPTIONS = 'Press one to record three seconds of taps. Say borrow or press two for studio knocks. Zero erases.'
OFFER = 'Use my studio knocks without recording. Say borrow or press two.'
CHOICE = 'Should I go home or stay on air? Say home or stay. Five for home, six to stay.'
RETRY = 'I missed the taps. Press one to record again, or two for studio knocks.'
ERASED = 'Take erased. Listening off. Press two for studio knocks, or pound to listen again.'
GOODBYE = 'The train is leaving. Thanks for stopping by the studio.'
REPAIR = 'I lost that line. Try again or press zero to erase.'
FIXED = (*seat_replies.PUBLIC, *cast_lines('steps', False), CLARIFY, SCORE['opening'], SCORE['home'], SCORE['stay'], WELCOME, OPTIONS, OFFER, CHOICE, RETRY, ERASED, GOODBYE)


def cast(call, borrowed=False):
    if borrowed:
        call.erase()
    role = suggest(call.cue) if call.cue else None
    return seat_turn(call, 'cast ' + (role or 'steps'))


def alternate_choice(model, pcm):
    """Retry short unclear commands at two rates. Require the same full phrase."""
    choices = ('go home', 'stay on air', 'stay', 'home', 'do not go home', 'do not stay',
               'take the train', 'home or stay', 'not', 'no', 'never', 'maybe')
    first = None
    for rate in (13120, 19840):
        sample = audioop.ratecv(pcm, 2, 1, 16000, rate, None)[0]
        result = recognize_choice(model, bytes(6400)+sample+bytes(9600), choices, threshold=.78)
        if result not in ('go home', 'stay on air', 'take the train'):
            return ''
        if first is not None and result != first:
            return ''
        first = result
    return first


ENDINGS = ('go home', 'stay on air', 'home', 'stay')
REFUSALS = ('do not go home', 'do not stay')


# Full commands with competing refusal, uncertainty and correction phrases.
# Do not reduce an explanation to a keyword or a single isolated verb.
DIRECTIONS = ('go home','stay on air','stay here','head home','take the train','catch the train',
              'keep broadcasting','finish the show','finish your shift','stay on the air',
              'go see your sister','stay at the station','go with nell','keep the show going',
              'take the last train','keep talking','stay put','go back home')
POLITE = tuple(prefix+' '+phrase for prefix in ('please','you should','i think you should')
               for phrase in ('go home','stay','stay on air','take the train','head home'))
REVISIONS = tuple(first+' '+marker+' '+last for marker in ('actually','wait','scratch that','make that')
                  for first,last in (('stay','go home'),('go home','stay'),('stay on air','go home'),
                                     ('go home','stay on air')))
HOLD = ('home or stay','stay or home','go home or stay','stay or go home','never mind',
        'stop','erase','cut','record','replay','help','no','not','maybe','never','or','why','what',
        'should i','should you','do not','i do not know','i cannot decide','i changed my mind')
GUARDS = tuple(prefix+' '+phrase for prefix in ('do not',"don't",'never','maybe','should you','why')
               for phrase in ('go home','stay','stay on air','take the train','head home','keep broadcasting'))
COMMANDS = DIRECTIONS + POLITE + REVISIONS
GRAMMAR = COMMANDS + GUARDS + HOLD + ('home','stay')


# Give the decoder alternatives to both sides of a revision. A marker alone
# never authorizes the first choice, or a guess at an incomplete replacement.
VETO_WORDS = ('do not','no','never','not',"don't",'maybe','stop','or','if','why','should you',
              'can you','what','unsure','cancel','help','erase','replay','record',
              'actually','wait','i mean','scratch that','make that')
REVISION_GRAMMAR = REVISIONS + VETO_WORDS + ('stay','home',*REFUSALS,'home or stay')
CHECK_GRAMMAR = GRAMMAR + ('if','can','if i','unless','what if','actually','wait')
SHORT_GRAMMAR = ('go home','head home','please go home','stay here','please stay','stay on air',
                 'stay','home','finish the show') + VETO_WORDS


def compact_pause(pcm):
    """Shorten only digital silence for a second opinion. Keep all speech samples."""
    # Preserve 16-bit alignment even if an adjacent sample has one zero byte.
    last = len(pcm.rstrip(b'\0'))
    body = pcm[:last + last%2]
    return re.sub(rb'\x00{2880,}',lambda m: bytes(960 + m.start()%2 + m.end()%2),body) + bytes(9600)


def revision_vote(model, sample):
    from vosk import KaldiRecognizer
    decoder = KaldiRecognizer(model,16000,json.dumps([*REVISION_GRAMMAR,'[unk]']))
    decoder.SetWords(True)
    decoder.AcceptWaveform(sample)
    return replacement(json.loads(decoder.FinalResult()).get('result', []))


def replacement(words):
    tokens = [w['word'] for w in words]
    # A caller can reject one option before explicitly switching to the other.
    # Only the marker and the complete replacement are used as the instruction.
    for i in (1,2,3):
        before = ' '.join(tokens[:i])
        if before not in ('stay','home','stay on air','go home','no home','no stay'):
            continue
        suffix = ' '.join(tokens[i:])
        for marker in ('actually','wait','scratch that','make that','i mean'):
            if not suffix.startswith(marker+' '):
                continue
            after = suffix[len(marker)+1:]
            if (after in ('stay','go home','stay on air') and
                    ('home' in before) != ('home' in after) and
                    all(w['conf'] >= .85 for w in words[i:])):
                return marker,after
    return None


def second_opinion(model, pcm, text, narrow):
    """Recheck a short, unclear command against the same utterance at two rates."""
    if not text or not 16000 <= len(pcm) <= 96000 or narrow in REFUSALS or '?' in text:
        return ''
    words = normalize(text)
    tokens = words.split()
    if (not tokens or len(tokens)>7 or words in HOLD or
            re.search(r"\b(because|since|unless|but|who|how|where|when|tell|my|help|cancel|erase|record|repeat|replay|forget|instead|and|either|neither|between|both|quit|delete|cut|unsure|kidding|joking)\b",words)):
        return ''
    decision = interpret(text)
    if decision and decision[0] and (not decision[1] or phrases(decision[1])):
        return ''
    # Never override a real conditional instruction. A stray internal 'if'
    # with no recognizable direction needs two complete, matching readings.
    fragment = (not decision and len(tokens) >= 3 and 'if' in tokens[1:-1]
                and not set(tokens).intersection(('you','i','we','they','he','she','it')))
    if UNCERTAIN.search(words.replace(' if ',' ') if fragment else words):
        return ''
    marker = re.search(r'\b(actually|wait|scratch that|make that|i mean)\b',words)
    if NEGATIVE.search(words):
        if not marker or NEGATIVE.search(words[marker.end():]) or NEGATIVE.search(
                re.sub(r'\bno\b','',words[:marker.start()])):
            return ''
    if narrow and not decision:
        return ''
    correction = bool(marker or len(tokens)>=3 and len(pcm)>=55000 and not fragment)
    if not correction and (len(tokens)>2 and not fragment or narrow and len(tokens)!=2):
        return ''
    compact = compact_pause(pcm)
    def sample(rate):
        return bytes(4800)+audioop.ratecv(compact,2,1,16000,rate,None)[0]+bytes(4800)

    if correction:
        first = revision_vote(model,sample(16000))
        if not first or revision_vote(model,sample(18100)) != first:
            return ''
        heard,after = first
        if marker:
            if marker.group() != heard or not words[marker.end():].strip():
                return ''
            tail = interpret(words[marker.end():])
            if tail is not None and tail[0] != interpret(after)[0]:
                return ''
        elif not INTENT.search(words) and bytes(2880) not in pcm.rstrip(b'\0'):
            return ''
        return after

    if decision and (len(tokens)!=2 or tokens[-1] not in ('home','stay')):
        return ''
    if fragment:
        # A missing verb or a conditional is not a choice. Both dictionaries
        # must return the same entire multiword command, including its verb.
        full = recognize_choice(model,sample(18100),CHECK_GRAMMAR,threshold=.85)
        if full in DIRECTIONS and len(full.split())>=3 and full == recognize_choice(
                model,sample(19200),SHORT_GRAMMAR,threshold=.85):
            return full
        return ''

    # A polite prefix can be separated from its verb by a pause. Compare
    # vocabularies at the original speed before trying a slower pronunciation.
    if tokens[0]=='please':
        first = recognize_choice(model,sample(16000),SHORT_GRAMMAR,threshold=.85)
        if first not in POLITE:
            return ''
        confirmed = recognize_choice(model,sample(16000),CHECK_GRAMMAR,threshold=.8)
        if not confirmed:
            confirmed = recognize_choice(model,sample(18100),SHORT_GRAMMAR,threshold=.85)
    else:
        first = recognize_choice(model,sample(19200),SHORT_GRAMMAR,threshold=.85)
        if first not in DIRECTIONS+POLITE:
            return ''
        confirmed = recognize_choice(model,sample(20480),SHORT_GRAMMAR,threshold=.85)
    if confirmed != first:
        return ''
    if narrow and interpret(first)[0] != interpret(narrow)[0]:
        return ''
    if decision and tokens[-1] != interpret(first)[0]:
        return ''
    return first


def command_pass(model, pcm, text):
    """Rescue a complete short direction, retaining open-speech vetoes."""
    if (len(pcm)>96000 or not text or len(text.split())>7 or '?' in text or text in HOLD
            or NEGATIVE.search(text) or UNCERTAIN.search(text)
            or text.startswith(('who ', 'how ', 'tell ', 'call ', 'my ', 'where ', 'when '))
            or any(word in text.split() for word in ('because','since','unless','but','record','erase','cancel'))):
        return ''
    decision = interpret(text)
    if decision and decision[0] and (not decision[1] or phrases(decision[1])):
        return ''
    # A competing phrase such as "maybe go home" must stop the retries.
    for rate in (16000, 17920, 13120):
        sample = pcm
        if rate != 16000:
            sample = bytes(4800)+audioop.ratecv(pcm,2,1,16000,rate,None)[0]+bytes(4800)
        result = recognize_choice(model,sample,GRAMMAR,threshold=.78)
        if result:
            if result not in COMMANDS:
                return 'clarify' if result in GUARDS+HOLD else ''
            if result in REVISIONS:
                # Require a recognizable self-correction and a matching direction.
                if not any(marker in text.split() for marker in ('wait','actually','scratch','make')):
                    # An unclear suffix might be a correction. Never play the first
                    # ending on this evidence. Ask the caller for a clean choice.
                    return 'clarify'
                corrected = interpret(result)
                if not corrected or not corrected[0]:
                    return ''
                tail = text.split('actually')[-1] if 'actually' in text else ''
                heard = interpret(tail)
                if heard and heard[0] and heard[0] != corrected[0]:
                    return 'clarify'
            elif decision:
                # The ending word alone is insufficient when a prefix is unclear.
                # Check the complete phrase independently against both grammars.
                goal = interpret(result)
                if (not goal or decision[0] or len(text.split()) != 2
                        or text.split()[-1] != goal[0] or len(pcm)>54000):
                    return ''
                confirm = recognize_choice(model,bytes(6400)+pcm+bytes(9600),
                                           DIRECTIONS+POLITE+GUARDS+HOLD,threshold=.8)
                if confirm != result:
                    return ''
            if len(text.split()) <= len(result.split())+1:
                return result
            if len(text.split())==len(result.split())+2 and len(pcm)<72000 and not decision:
                confirm = recognize_choice(model,bytes(6400)+pcm+bytes(9600),
                                           DIRECTIONS+POLITE+GUARDS+HOLD,threshold=.8)
                if result==confirm:
                    return result
            return ''
    return ''


def corroborate(model, pcm, text, narrow):
    # A single word from the small grammar can be a truncated command.
    # Require a second, longer phrase with the same meaning. Never override
    # a question, a refusal, a reason, or two competing choice words.
    words = text.split()
    if (len(pcm)>64000 or not 1 <= len(words) <= 3 or NEGATIVE.search(text)
            or UNCERTAIN.search(text) or '?' in text or len(INTENT.findall(text))>1
            or set(words).intersection({'is','are','can','but','how','when','who','because',
                                        'cancel','erase','record','help','stop','unless','instead'})):
        return ''
    candidate = interpret(narrow)
    if not candidate or not candidate[0]:
        return ''
    full = interpret(text)
    if full and full[0]:
        return ''
    if full and (len(words)!=2 or words[-1]!=candidate[0]):
        return ''
    phrase = recognize_choice(model,pcm,GRAMMAR,threshold=.80)
    if phrase in GUARDS+HOLD:
        return 'clarify'
    if phrase in DIRECTIONS+POLITE and interpret(phrase)[0]==candidate[0]:
        return phrase
    return ''


# Longer directions compete with refusals and questions on the same audio.
EXTENDED = ('catch the last train', 'catch your last train', 'head back home',
            'please catch the train', 'keep the radio on', 'keep the microphone on',
            'finish the shift', 'finish your show', 'go back to your sister',
            'keep the broadcast going', 'stay with your listeners', 'catch your train',
            'get on the train', 'get on board', 'board the train', 'go and see your sister')
ROOM_GRAMMAR = GRAMMAR + EXTENDED + VETO_WORDS


def room_command(model, pcm, text, narrow):
    """Require agreement on complete commands. Never repair an explicit veto."""
    if (not text or '?' in text or not 18000<=len(pcm)<=96000 or len(text.split())>6
            or text in HOLD or narrow in REFUSALS or UNCERTAIN.search(text)
            or NEGATIVE.search(text) or len(INTENT.findall(text))>1
            or re.search(r'\b(because|since|unless|but|who|how|where|when|tell|my|help|cancel|erase|record|repeat|replay|forget|instead|and|either|neither|between|both|quit|delete|cut|unsure|kidding|joking|stop|can|is|are)\b',text)):
        return ''
    decision = interpret(text)
    if decision and decision[0]:
        return ''
    compact = compact_pause(pcm)
    vote = None
    for rate in (16000,18100,14400):
        sample = audioop.ratecv(compact,2,1,16000,rate,None)[0]
        heard = recognize_choice(model,bytes(4800)+sample+bytes(4800),ROOM_GRAMMAR,threshold=.78)
        if not heard:
            continue
        if heard not in COMMANDS+EXTENDED:
            return ''
        goal = interpret(heard)
        if not goal or not goal[0] or len(heard.split())<3:
            return ''
        if narrow and interpret(narrow)[0]!=goal[0] and heard not in REVISIONS:
            return ''
        if decision and not re.search(r'\b'+goal[0]+r'\b',text):
            return ''
        if vote and heard != vote:
            return ''
        if heard == vote:
            return heard
        vote = heard
    return ''


class SeatDecoder:
    """One provisional result per utterance. Only reuse an exact audio match."""
    STREAM_LIMIT = 160_000  # Keep the refusal pass streaming for five seconds.
    SHORT_LIMIT = 54_400  # 1.7 seconds at 16 kHz, signed 16-bit

    def __init__(self, model, short_model=None):
        self.model = model
        self.open = PartialTranscript(short_model or model)
        self.expected = self.result = None
        self.prepared = self.reader = None
        self.allocated = False
        self.attempted = False
        self.latest = None
        self.buffer = b''
        self.converted = b''
        self.rate_state = None
        self.constrained = None
        self.stream_choices = short_model is not None
        self.consumed = 0
        self.unmatched_tail = False

    def resample(self, audio, padding=0):
        """Convert only new input. Speculative silence never enters the live buffer."""
        if not audio.startswith(self.buffer):
            self.buffer = self.converted = b''
            self.rate_state = None
        chunk, self.rate_state = audioop.ratecv(audio[len(self.buffer):],2,1,RATE,16000,self.rate_state)
        self.buffer = audio
        self.converted += chunk
        if padding:
            silence, _ = audioop.ratecv(bytes(padding*320),2,1,RATE,16000,self.rate_state)
            return self.converted + silence
        return self.converted

    def check_tail(self, pcm, words):
        # Both narrow paths have 200 ms of leading padding.
        self.unmatched_tail = trailing_voice(pcm, words[-1]['end']-.20)

    def feed_choices(self, pcm, final):
        # Process the refusal grammar on the same worker as open speech.
        # Avoid decoding the whole command again after the caller stops.
        from vosk import KaldiRecognizer
        choices = ENDINGS + REFUSALS
        if self.constrained is None:
            self.constrained = KaldiRecognizer(self.model, 16000, json.dumps([*choices, '[unk]']))
            self.constrained.SetWords(True)
            self.constrained.AcceptWaveform(bytes(6400))
        self.constrained.AcceptWaveform(pcm[self.consumed:])
        self.consumed = len(pcm)
        if final:
            self.constrained.AcceptWaveform(bytes(9600))
            result = choice_result(self.constrained, choices,
                                   inspect_words=lambda words: self.check_tail(pcm, words))
            self.constrained = None
            return result

    def advance(self, pcm, complete):
        if self.expected is not None:
            if self.expected.startswith(pcm):
                return
            # A breath, correction or continued speech invalidates the prediction.
            self.expected = self.result = self.prepared = None
            self.stream_choices = False
            self.reader = None
            self.open = PartialTranscript(self.model)
        # After 1.12 s of continuing audio, the Seat endpoint's remaining
        # silence will put the complete utterance over the short-model limit.
        # Start the wider search while the caller is still speaking.
        if (len(pcm) > self.SHORT_LIMIT or
                (self.buffer and len(pcm) >= 35840 and not complete
                 and audioop.rms(self.buffer[-320:],2)>300)) and self.open.model is not self.model:
            self.open = PartialTranscript(self.model)
        # Extend a live pass only. Starting a new constrained decoder on
        # an already long buffer would replay the whole utterance.
        if len(pcm) > self.SHORT_LIMIT and self.constrained is None:
            self.stream_choices = False
        if complete and not self.attempted:
            self.attempted = True
            raw = self.open.feed(pcm, final=True)
            narrow = (self.feed_choices(pcm,True) if self.stream_choices and len(pcm)<=self.STREAM_LIMIT
                      else recognize_choice(self.model, bytes(6400)+pcm+bytes(9600), ENDINGS+REFUSALS,
                                            inspect_words=lambda words: self.check_tail(pcm, words)))
            self.result = raw, narrow
            self.expected = pcm
            # Check the complete predicted sentence on this same worker. Never
            # mutate call state or play a reply before the actual endpoint.
            if self.buffer and len(pcm) > self.SHORT_LIMIT and not narrow:
                missing = len(pcm) - len(self.converted)
                if missing >= 0 and missing % 640 == 0:
                    predicted = self.buffer + bytes(missing // 2)
                    reader, self.reader = self.reader, None
                    self.prepared = check_sentence(self.model,predicted,raw.lower().strip(' .!,'),reader)
        else:
            self.open.feed(pcm)
            # Allocate one blank acoustic reader for this utterance while the
            # caller is still speaking. No decoding or shared caller history.
            if (not self.allocated and len(self.buffer) >= 17920
                    and audioop.rms(self.buffer[-320:],2) > 300):
                self.allocated = True
                try:
                    self.reader = seat_rescue.acoustic_reader(revision_only=True, streaming=True)
                except (ImportError, OSError, RuntimeError, ValueError):
                    pass
            # Wait for 250 ms before allocating a second decoder for a fragment.
            if self.stream_choices and 8000 <= len(pcm) <= self.STREAM_LIMIT and len(pcm)>self.consumed:
                self.feed_choices(pcm,False)
            elif len(pcm)>self.STREAM_LIMIT:
                self.constrained = None
                self.stream_choices = False

    def finish(self, pcm):
        if self.expected == pcm:
            return self.result
        self.unmatched_tail = False
        decoder = self.open
        if self.expected is not None or (len(pcm)>self.SHORT_LIMIT and decoder.model is not self.model):
            decoder = PartialTranscript(self.model)
        text = decoder.feed(pcm, final=True)
        if (self.expected is None and self.stream_choices and self.constrained is not None
                and self.consumed <= len(pcm) <= self.STREAM_LIMIT):
            return text, self.feed_choices(pcm,True)
        return text, None


def corroborated(audio, options, allowed, reader=None):
    """Require two identical full readings with competing non-actions."""
    try:
        reader = seat_rescue.decoder(options + GRAMMAR + VETO_WORDS + seat_rescue.FRAGMENTS +
                                     ('hold on', 'stay off air', 'go away'), revision_only=True, reader=reader)
        def reading(rate):
            heard = seat_rescue.read(reader,audio,rate)
            return re.sub(r'^stay on the air because ', 'stay on air because ', heard)
        first = reading(16000)
        if first in allowed and reading(17200) == first:
            return first
        # An empty hypothesis on a longer explanation can reflect pace.
        # Never retry a competing phrase or an incomplete correction here.
        if not first and options:
            slower = reading(17600)
            if slower in allowed and reading(18600) == slower:
                return slower
    except (ImportError, OSError, RuntimeError, ValueError):
        pass
    return ''


def reason_command(audio, text, reader=None):
    """Check an unclear opening against a grounded suffix heard in open speech."""
    words = normalize(text)
    if (not 24000 <= len(audio) <= 56000 or '?' in text or NEGATIVE.search(words)
            or UNCERTAIN.search(words) or len(words.split()) > 12
            or re.search(r"\b(?:who|how|when|where|is|but|unless|stop|cut|record|erase|cancel|"
                         r"wait|actually|instead|scratch|help|tell|repeat|please|can|should)\b", words)):
        return ''
    # Only recover a broken lead-in. Keep a usable decision or a competing
    # instruction out of this path. Require part of the direction in open speech.
    decision = interpret(words)
    if decision and decision[0]:
        return ''
    match = re.fullmatch(r"(go [a-z]+|stay on [a-z]+|[a-z]+ on air) (?:because|the [a-z]+|[a-z]+) (.+)", words)
    if not match:
        return ''
    lead, reason = match.groups()
    if (not phrases(reason) or INTENT.search(reason) or len(reason.split()) < 2
            or not re.fullmatch('[a-z ]+',reason)):
        return ''
    expected = 'go home' if lead.startswith('go ') else 'stay on air'
    if not words.startswith(lead+' because ') and not (
            lead.endswith(' on air') and not seat_rescue.PROTECTED.search(words)):
        return ''
    suffix = ' because '+reason
    candidate = expected+suffix
    options = tuple(cmd+suffix for cmd in DIRECTIONS+GUARDS)
    return corroborated(audio, options, (candidate,), reader)


def spoken_revision(audio, text, reader=None):
    # A leading "no" may retract the first choice. Never ignore a negative,
    # uncertain or missing replacement, or infer a direction from a marker.
    words = normalize(text)
    if '?' in text or not 16000 <= len(audio) <= 48000:
        return ''
    match = re.fullmatch(r"(?:no )+(actually|wait) ([a-z]+)", words)
    if not match or NEGATIVE.search(match[2]) or UNCERTAIN.search(match[2]):
        return ''
    if match[2] in HOLD+VETO_WORDS or seat_rescue.PROTECTED.search(match[2]):
        return ''
    choices = tuple(line for line in REVISIONS if ' '+match[1]+' ' in line)
    heard = corroborated(audio, (), choices, reader)
    if heard:
        tail = interpret(match[2])
        if tail is None or tail[0] == interpret(heard)[0]:
            return heard
    return ''


# Model the whole spoken direction, including the rejected option. Ambiguous
# alternatives compete acoustically but are never authorized as decisions.
TRAVEL = ('go home', 'take the train')
RADIO = ('stay', 'stay on air')
SWITCHES = tuple(first+' '+marker+' '+last
                 for before,after in ((TRAVEL,RADIO),(RADIO,TRAVEL))
                 for first in before for last in after for marker in ('wait','actually'))
FORMATS = TRAVEL + RADIO + ('catch the train','head home','stay here','keep broadcasting','finish the show')
QUALIFIED = tuple(line for phrase in FORMATS
                  for line in ('please '+phrase, phrase+' please', phrase+' tonight')) + (
                      'take the train home','catch the train home')
ALTERNATIVES = tuple(a+' or '+b for a in TRAVEL+RADIO for b in TRAVEL+RADIO)
FULL_GRAMMAR = tuple(dict.fromkeys(GRAMMAR+SWITCHES+QUALIFIED+ALTERNATIVES+VETO_WORDS))


def longer_direction(model, audio, text, reader=None):
    words = normalize(text)
    if (not 15000 <= len(audio) <= 56000 or not 3 <= len(words.split()) <= 9
            or '?' in text or NEGATIVE.search(words) or UNCERTAIN.search(words)
            or seat_rescue.PROTECTED.search(words)
            or re.search(r"\b(?:help|how|when|where|should|hold|pause|back up|let me|"
                         r"cancel|ignore|name|about|do|did|sorry|hang|again)\b", words)
            or re.search(r"\b(?:wait|actually|scratch that|make that)$", words)):
        return ''
    decision = interpret(words)
    if decision and decision[0] and (not decision[1] or phrases(decision[1])):
        return ''
    # A clear correction marker with a garbled opening can use the existing
    # full-switch check. Never accept a replacement that contradicts the tail.
    marker = re.search(r'\b(wait|actually)\b', words)
    if marker and not decision:
        tail = interpret(words[marker.end():])
        choices = tuple(s for s in REVISIONS if ' '+marker.group()+' ' in s)
        heard = corroborated(audio, (), choices, reader)
        if heard and (tail is None or tail[0] == interpret(heard)[0]):
            return heard
    vote = None
    rates = (16000,17600,21000,22000)
    if words.endswith(' tonight'):
        rates += (14000,15000)
    for rate in rates:
        pcm = audioop.ratecv(audio,2,1,8000,rate,None)[0]
        heard = recognize_choice(model,bytes(4800)+pcm+bytes(4800),FULL_GRAMMAR,threshold=.85)
        if not heard and rate < 16000:
            # A shifted frame boundary can recover a quiet final syllable.
            # It replaces an empty reading and never adds a second vote at
            # the same rate. Keep the full vocabulary and confidence floor.
            heard = recognize_choice(model,bytes(3360)+pcm+bytes(4800),FULL_GRAMMAR,threshold=.85)
        if not heard:
            continue
        if rate < 16000 and not heard.endswith(' tonight'):
            return ''
        if heard not in QUALIFIED+SWITCHES or (vote and heard != vote):
            return ''
        if vote == heard:
            break
        vote = heard
    else:
        return ''
    target = interpret(vote)
    if not target or not target[0]:
        return ''
    if vote in SWITCHES:
        marker = 'wait' if ' wait ' in vote else 'actually'
        if re.search(r'\b(wait|actually)\b',words) and marker not in words.split():
            return ''
        if marker in words.split():
            final = interpret(words.split(marker,1)[1])
            if final and final[0] != target[0]:
                return ''
    elif (re.search(r'\b(wait|actually)\b',words) or
          any(m.lastgroup != target[0] for m in INTENT.finditer(words))):
        return ''
    return vote


def unfinished(text):
    # A dropped question word or a final homophone of "wait" must not
    # be trimmed away by a later pass that only sees short commands.
    return bool(re.search(
        r"^(?:should|could|would|can|and|that|do|did) (?:you|i) (?:finish|stay|go|keep|take|catch|head)\b|"
        r"^(?:(?:should|could|can|do|would) )?we (?:finish|stay|go|keep|take|catch|head)\b|"
        r"\b(?:train|home|stay|air|show|broadcasting|here) (?:wait|weight|white|way|wade|wide|weigh|like|actually)$|"
        r"^(?:the |a )?(?:train|trade|drain|dream) (?:wait|weight|white|way|wade|wide|weigh|like)$",
        normalize(text)))


# Full competing questions matter here. A generic "no" in the decoder's
# vocabulary alone cannot distinguish a refusal from a short homophone.
TRAIN = 'catch the last train'
TRAIN_BLOCKERS = tuple(prefix+' '+TRAIN for prefix in
                       ('can you',"can't you","don't",'never','maybe','should i',
                        'should you','do not','what if you'))
RECHECK = ROOM_GRAMMAR + TRAIN_BLOCKERS + ('do not finish the show','never finish the show')


def unclear_phrase(model, audio, text):
    """Resolve fragments only when an independent reading supports the command."""
    words = normalize(text)
    if '?' in text or not 12000 <= len(audio) <= 40000 or INTENT.search(words):
        return ''
    if (re.fullmatch(r"can't you last [a-z]+",words)
            and not words.endswith(' train')):
        # Never strip a negation from a recognizable request. For an otherwise
        # unparsed fragment require a positive verb in another open decode,
        # then two complete readings against the original words and refusals.
        shifted = audioop.ratecv(audio,2,1,8000,14000,None)[0]
        other = PartialTranscript(model).feed(shifted,final=True)
        if not re.fullmatch(r'catch (?:your|the|you) last [a-z]+',other):
            return ''
        try:
            reader = seat_rescue.decoder(RECHECK+(words,))
            if all(seat_rescue.read(reader,audio,r)==TRAIN for r in (16000,17200)):
                return TRAIN
        except (ImportError, RuntimeError, OSError, ValueError):
            pass
        return ''
    # Check an unclear lead only if the open decoder can reproduce an
    # explicit correction marker and the same replacement verb. The acoustic
    # pass must still identify both sides of the switch at two rates.
    if (re.fullmatch(r"(?:[a-z]+ ){1,2}can [a-z]+ go [a-z]+",words)
            and not NEGATIVE.search(words) and not UNCERTAIN.search(words)
            and not seat_rescue.PROTECTED.search(words.replace(' can ', ' '))):
        if ' actually ' not in words:
            shifted = audioop.ratecv(audio,2,1,8000,15000,None)[0]
            other = PartialTranscript(model).feed(shifted,final=True)
            if (not re.fullmatch(r"[a-z]+ actually go [a-z]+",other)
                    or NEGATIVE.search(other) or UNCERTAIN.search(other)):
                return ''
        choices = tuple(s for s in REVISIONS if s.endswith(' actually go home'))
        return corroborated(audio, (), choices)
    if words == 'no known':
        rates = (19200,21000)
        allowed = ('go home',)
    elif (not NEGATIVE.search(words) and not words.startswith('if ')
          and ' if ' in words and len(words.split()) <= 4
          and not re.search(r'\b(?:how|who|where|when|should|do|did|tell|help)\b',words)
          and not UNCERTAIN.search(words.replace('if',''))
          and not seat_rescue.PROTECTED.search(words.replace('if',''))):
        rates = (16000,17600)
        allowed = DIRECTIONS
    else:
        return ''
    vote = None
    for rate in rates:
        sample = audioop.ratecv(audio,2,1,8000,rate,None)[0]
        result = recognize_choice(model,bytes(4800)+sample+bytes(4800),RECHECK,threshold=.86)
        if result not in allowed or (vote and vote != result):
            return ''
        vote = result
    if words == 'no known':
        return vote
    try:
        reader = seat_rescue.decoder(RECHECK)
        if seat_rescue.read(reader,audio,16000)==vote:
            return vote
    except (ImportError, RuntimeError, OSError, ValueError):
        pass
    return ''


def check_sentence(model, audio, text, reader=None):
    recovered = unclear_phrase(model,audio,text)
    if recovered:
        return recovered
    # These paths are disjoint. A reader is never reconfigured after use.
    if NEGATIVE.search(normalize(text)):
        return spoken_revision(audio,text,reader)
    if re.search(r'\b(wait|actually)\b',text):
        return longer_direction(model,audio,text,reader)
    return reason_command(audio,text,reader) or longer_direction(model,audio,text)


def bridge_dropout(audio):
    """Remove one isolated 20 ms digital gap only from the verification copy."""
    gaps = list(re.finditer(rb'\x00{320,}',audio.rstrip(b'\0')))
    if len(gaps) != 1:
        return audio
    start, end = gaps[0].span()
    start += start % 2
    end -= end % 2
    if end-start != 320 or start < 320 or end+320 > len(audio):
        return audio
    # Never trim a natural pause or low-level consonant. Require active
    # speech on both sides of a single frame of exact zero samples.
    if min(audioop.rms(audio[start-320:start],2),audioop.rms(audio[end:end+320],2)) <= 300:
        return audio
    return audio[:start]+audio[end:]


def repair_fragment(model, audio, pcm, text, narrow):
    """Resolve a broken negative-sounding lead only with full competing readings."""
    if (not 16000 <= len(pcm) <= 96000 or not re.fullmatch(r"no [a-z' ]+",text)
            or seat_rescue.PROTECTED.search(text) or UNCERTAIN.search(text)
            or NEGATIVE.search(text[3:]) or INTENT.search(text)):
        return ''
    paused = bytes(2880) in pcm.strip(b'\0')
    if (not narrow and not paused and len(pcm)<48000 and re.fullmatch('no [a-z]+',text)):
        # Recheck a missing constrained result at a different frame offset.
        # Keep unknown words, both commands and both refusals in competition.
        narrow = recognize_choice(model,bytes(3360)+pcm+bytes(6400),ENDINGS+REFUSALS)
    if narrow == 'go home' and len(pcm) < 48000 and re.fullmatch('no [a-z]+',text):
        # Include the literal reading and common non-actions in the same
        # search. A single positive hypothesis never overrules a refusal.
        options = GRAMMAR+(text,'no known','no home','no one','no go home','not home')
        try:
            reader = seat_rescue.decoder(options,revision_only=True)
            rates = (17200,18000) if paused else (19200,21000)
            check = audio if paused else bridge_dropout(audio)
            if all(seat_rescue.read(reader,check,rate) == narrow for rate in rates):
                return narrow
        except (ImportError, RuntimeError, OSError, ValueError):
            pass
    elif paused and not narrow:
        # A pause can mask a switch. Require an open correction marker and
        # two agreeing constrained readings of the complete replacement.
        other = PartialTranscript(model).feed(bytes(4800)+compact_pause(pcm),final=True)
        if re.fullmatch(r'(?:no )+(?:actually|wait) [a-z]+',other):
            return second_opinion(model,pcm,other,'')
    return ''


def seat_voice(call, listener, audio):
    """Only reversible choices use constrained recognition. No speech starts capture."""
    started = time.monotonic()
    previous_topic = call.seat.pending_topic
    if previous_topic:
        call.seat = replace(call.seat, pending_topic='')
    pcm = audioop.ratecv(audio, 2, 1, RATE, 16000, None)[0]
    choices = ENDINGS if call.cue else ('borrow', 'borrow yours')
    try:
        decoder = getattr(call, 'partial_transcript', None)
        call.partial_transcript = None
        if decoder:
            raw, narrow = decoder.finish(pcm)
        else:
            raw, narrow = listener.transcribe(base64.b64encode(pcm).decode()), None
        text = raw.lower().strip(' .!,')
        # Handle operating questions before the short choice vocabulary
        # can reinterpret them. Never act on a spoken request to erase.
        if text:
            guidance = seat_replies.studio_help(call,normalize(text))
            if guidance:
                return call.say(guidance)
        if isinstance(listener, Listener):
            if call.cue and unfinished(text):
                return call.say(CLARIFY)
            negatives = REFUSALS if call.cue else ('do not borrow',)
            tail = getattr(decoder, 'unmatched_tail', False) is True
            if narrow is None or not call.cue:
                def inspect(words):
                    nonlocal tail
                    tail = trailing_voice(pcm, words[-1]['end']-.20)
                narrow = recognize_choice(listener.model, bytes(6400)+pcm+bytes(9600), choices+negatives,
                                          inspect_words=inspect if call.cue else None)
            if (call.cue and not tail and (not narrow or narrow == 'go home' and text != 'no known')
                    and getattr(listener,'short_model',None)):
                repaired = repair_fragment(listener.model,audio,pcm,text,narrow)
                if repaired:
                    text = narrow = repaired
            if call.cue and not narrow and getattr(listener,'short_model',None):
                full = (decoder.prepared if isinstance(decoder,SeatDecoder)
                        and decoder.expected == pcm and decoder.prepared is not None
                        else check_sentence(listener.model,audio,text))
                if full:
                    text = narrow = full
                    tail = False
            if (call.cue and narrow not in negatives and getattr(listener,'short_model',None)
                    and (not narrow or tail or interpret(text)==('', '')
                         or len(text.split())>len(narrow.split()))):
                recovered = seat_rescue.recover(audio,text,narrow,tail,ROOM_GRAMMAR,
                                               COMMANDS+EXTENDED,REVISIONS)
                if recovered:
                    text = narrow = recovered
                    tail = False
            if not narrow and call.cue and text == 'no known' and len(pcm) < 48000:
                # Shift the frame boundary, keeping the same refusal grammar and threshold.
                narrow = recognize_choice(listener.model, bytes(3360)+pcm+bytes(6400), choices + negatives)
            if (call.cue and (not narrow or interpret(text)==('', '')) and
                    getattr(listener,'short_model',None) is not None):
                revised = second_opinion(listener.model,pcm,text,narrow)
                if revised:
                    text = narrow = revised
            if call.cue and narrow in ENDINGS and tail:
                if text == narrow or not interpret(text) or not interpret(text)[0]:
                    return call.say(CLARIFY)
            if (call.cue and narrow in ENDINGS and
                    (len(text.split())>len(narrow.split()) or interpret(text)==('', ''))):
                complete = corroborate(listener.model,pcm,text,narrow)
                if complete == 'clarify':
                    return call.say(CLARIFY)
                if complete:
                    text = narrow = complete
            # Rechecking an already usable short choice adds a whole decoder
            # pass after the endpoint. Leave the normal veto checks below intact.
            unclear = (narrow in ENDINGS and (interpret(text)==('', '') or
                       len(text.split())>len(narrow.split()) or len(pcm)>=64000))
            if (call.cue and (not narrow or unclear)
                    and getattr(listener,'short_model',None) is not None):
                recovered = room_command(listener.model,pcm,text,narrow)
                if recovered:
                    text = narrow = recovered
            if not narrow and call.cue:
                rescue = command_pass(listener.model,pcm,text)
                if rescue == 'clarify':
                    return call.say(CLARIFY)
                if rescue:
                    text = rescue
                    narrow = rescue
            # An alternative pronunciation can rescue a short miss. A longer
            # sentence, a refusal or a question must never be reduced to a guess.
            if (not narrow and call.cue and 0 < len(text.split()) <= 2 and len(pcm) < 60000
                    and not INTENT.search(text) and not NEGATIVE.search(text)
                    and not UNCERTAIN.search(text) and '?' not in text
                    and text not in ('stop', 'cut', 'replay', 'erase', 'help', 'record', 'borrow')):
                narrow = alternate_choice(listener.model, pcm)
            if narrow in negatives:
                return call.say(CLARIFY if call.cue else OFFER)
            if narrow:
                # Never discard a longer utterance, a refusal or a conflicting choice.
                full = normalize(text)
                decision = interpret(text) if call.cue else None
                if decision is not None:
                    if decision[0] != interpret(narrow)[0]:
                        return call.say(CLARIFY)
                elif full == 'no known' and narrow == 'go home' and len(pcm) < 48000:
                    # Telephone homophone with no choice word in the open pass.
                    text = narrow
                elif NEGATIVE.search(full) or UNCERTAIN.search(full) or '?' in text:
                    return call.say(CLARIFY if call.cue else OFFER)
                elif len(full.split()) <= len(narrow.split()) and len(pcm) < 64000:
                    text = narrow
    except (ValueError, OSError, RuntimeError):
        text = ''
    finally:
        if hasattr(call, 'turn_stats'):
            call.turn_stats['recognition_finish_ms'] = round(1000*(time.monotonic()-started))
    if text in ('borrow', 'borrow yours', 'borrow knocks', 'studio knocks', 'use yours'):
        if not call.cue:
            return cast(call, borrowed=True)
        return call.say('Press two to replace this take with studio knocks.')
    if not text or not call.cue:
        return call.say(seat_replies.vary(call,seat_replies.REPAIR) if call.cue else OFFER)
    if text in ('stop', 'cut'):
        return call.direct('stop')
    if text in ('replay', 'play it again'):
        return call.perform(replay=True)
    if text in ('erase', 'forget', 'delete', 'erase my take'):
        return call.say('Press zero to erase this take and turn listening off.')
    if text in ('help', 'record', 'record my sound', 'record ambience'):
        return call.say('One records three seconds. Two borrows. Zero erases. '+CHOICE)
    decision = interpret(text)
    if (isinstance(listener,Listener) and decision and decision[0] and decision[1]
            and not phrases(decision[1]) and not re.search(r'\b(because|since|so that)\b',text)):
        # An ungrounded trailing fragment can be a badly decoded change of mind.
        # A second instruction must never accidentally become the first one's reason.
        return call.say(CLARIFY)
    if previous_topic and decision and decision[0] and not decision[1]:
        call.seat = replace(call.seat, pending_topic=previous_topic)
    if decision is None and ' because ' in text and not NEGATIVE.search(text):
        words = normalize(text.split(' because ', 1)[1]).split()
        # Hold one safe keyword for one clarification, never a raw transcript.
        topic = next((w for w in words if any(w in keys.split() for keys, _, _ in IMAGES)), '')
        if topic:
            call.seat = replace(call.seat, pending_topic=topic)
            return call.say('I heard the part about '+topic+'. '+CLARIFY)
    if not text.startswith(('seat ', 'cast ')) or (text.startswith('cast ') and len(text.split()) == 2):
        events = seat_turn(call, text)
        if events is not None:
            return events
    if len(text) > 160 or text.startswith(('seat ', 'cast ')):
        return call.say(CHOICE)
    if isinstance(listener, Listener) and not text.startswith((
            'what scene', 'which scene', 'what is the scene', 'what are we making', 'what is our scene',
            'what object', 'what prop', 'what was my prop', 'why that sound','why those knocks',
            'what does my sound mean','what is my cue','what was my cue','i have ')):
        options = (seat_replies.BOUNDARY if text.startswith(('who ', 'what ', 'when ', 'how ',
                   'why ', 'where ', 'tell ', 'can ')) else seat_replies.REPAIR)
        return call.say(seat_replies.vary(call,options))
    # Keep free questions on the current take. Never dispatch studio commands.
    return call.converse(text)


class SeatStream(RehearsalStream):
    idle_seconds = 8

    def __init__(self, call, listener):
        super().__init__(call, listener)
        self.window.phrase_grace = True
        self.first_output_timeout = 1.55
        self.partial = self.feeding = None
        self.unconfirmed = None
        self.sent_at = None
        if isinstance(listener, Listener):
            self.window.on_progress = self.progress
        self.call.welcome = WELCOME
        self.call.seat_entry = True
        self.voice_turn = seat_voice
        self.disclosed = False
        self.deadline = None
        self.hinted = False
        self.erased = False

    def progress(self, frames, remaining=0):
        # Only the event loop touches latest. Coalesce updates during a slow
        # feed so the worker can catch up immediately without an audio backlog.
        if self.partial is None:
            short = getattr(self.listener,'short_model',None) if self.call.cue else None
            self.partial = SeatDecoder(self.listener.model, short)
        decoder = self.partial
        decoder.latest = (b''.join(frames), remaining)
        if self.feeding and not self.feeding.done():
            return

        async def feed():
            try:
                while decoder.latest is not None:
                    audio, padding = decoder.latest
                    decoder.latest = None
                    # Only speculate over digital silence. Never send the
                    # provisional result to the renderer or story state.
                    # Once the long-speech reader is warm, overlap both
                    # verification passes with the existing endpoint pause.
                    # Cold long turns retain the conservative 200 ms gate.
                    size = len(audio)+padding*320
                    quiet = 320 if size <= 32000 else (960 if decoder.reader is not None else 3200)
                    predict = bool(self.call.cue and padding and not decoder.attempted
                                   and size <= 80000 and audio.endswith(bytes(quiet)))
                    pcm = decoder.resample(audio, padding if predict else 0)
                    if decoder.expected is not None and decoder.expected.startswith(pcm):
                        continue
                    if not predict and decoder.expected is None and len(pcm)<decoder.open.offset+4000:
                        continue
                    await self.run_native(decoder.advance, pcm, predict)
            except (OSError, RuntimeError, ValueError):
                if self.partial is decoder:
                    self.partial = None

        self.feeding = asyncio.create_task(feed())

    async def render_voice(self, draft, audio, send, began, seat_cue=None):
        draft.turn_stats = dict(recognition_finish_ms=0, decision_ms=0, narration_ms=0)
        if self.feeding:
            try:
                async with asyncio.timeout(self.first_output_timeout):
                    await self.feeding
                draft.partial_transcript = self.partial
            finally:
                self.partial = self.feeding = None
        return await super().render_voice(draft, audio, send, began, seat_cue)

    def commit(self, draft):
        # Keep one snapshot until the matching acknowledgement. A cut before
        # that point must not teach Felix an unheard answer.
        c = self.call
        if draft.pending and c.seat.role and (draft.seat != c.seat or draft.dialogue.turns != c.dialogue.turns):
            self.unconfirmed = (c.seat, c.custom, c.dialogue, c.info, c._audio)
        self.metrics.update(draft.__dict__.pop('turn_stats', {}))
        super().commit(draft)

    async def play(self, events, send, began=None):
        generation = self.generation
        await super().play(events, send, began)
        if generation == self.generation and events and events[-1]['event']=='mark':
            self.sent_at = time.monotonic()

    def accepts_key(self, digit):
        return digit == '0' or (self.disclosed and digit in '123567*#')

    def process(self, msg):
        c = self.call
        event = msg['event']
        if event == 'mark' and c.pending and msg['mark']['name'] == c.pending:
            self.unconfirmed = None
            if self.sent_at is not None:
                self.metrics['mark_return_ms'] = round(1000*(time.monotonic()-self.sent_at))
                self.sent_at = None
            if c.seat.mark == c.pending:
                c.seat = replace(c.seat, heard=True)
            events = c.handle(msg)
            if not self.disclosed:
                # Only a completed disclosure may unlock input, never a stale mark.
                if c.info.get('lines') != [WELCOME]:
                    return c.say(WELCOME)
                self.disclosed = True
                if self.erased:
                    return c.say(ERASED)
                self.chat = bool(self.listener)
                return c.say(OPTIONS)
            if not self.erased and (not c.custom or c.custom[-1] not in (SCORE['home'], SCORE['stay'])):
                self.deadline = asyncio.get_running_loop().time() + self.idle_seconds
            return events
        if event == 'dtmf':
            key = msg['dtmf']['digit']
            if c.seat.pending_topic and key not in '56':
                c.seat = replace(c.seat, pending_topic='')
            self.deadline = None
            self.hinted = False
            if key == '0':
                self.chat = False
                self.erased = True
                c.keypad_only = True
                self.window.reset()
                self.window.floor = 100
                c.erase()
                return c.say(ERASED if self.disclosed else WELCOME)
            if key == '*':
                return c.direct('stop')
            self.erased = False
            if key == '#':
                self.chat = bool(self.listener) and not self.chat
                c.keypad_only = not self.chat
                return c.say(('Listening on. ' if self.chat else 'Listening off. ') +
                             ('Five for home. Six to stay.' if c.cue else 'One records. Two borrows.'))
            if key == '1':
                c.erase()
                return c.direct('capture')
            if key == '2' or (key == '7' and not c.cue):
                return cast(c, borrowed=True)
            if not c.cue:
                return c.say('No take yet. Press one to record three seconds or two to borrow.')
            if key == '7':
                return cast(c)
            if key in '56':
                return seat_turn(c, 'home' if key == '5' else 'stay')
            return c.perform(replay=True)
        if event == 'media' and c.state == 'recording':
            if msg.get('_missing_samples'):
                c.take_gap = True
            # Call.handle trims and measures the completed take. Rendering is
            # deferred, so replace the general studio scene before any audio plays.
            events = c.handle(msg)
            if events:
                return cast(c) if c.cue else c.say(RETRY)
            return events
        return c.handle(msg)

    async def interrupt(self, send):
        self.deadline = None
        self.hinted = False
        self.sent_at = None
        if self.unconfirmed:
            c = self.call
            c.seat, c.custom, c.dialogue, c.info, c._audio = self.unconfirmed
            self.unconfirmed = None
        if self.feeding:
            self.feeding.cancel()
        self.partial = self.feeding = None
        await super().interrupt(send)

    async def timed_input(self, source, send):
        """Keep one receive outstanding across the reminder. Never count narration."""
        it = aiter(source)
        pending = None
        loop = asyncio.get_running_loop()
        try:
            while True:
                if self.deadline is None and pending is None:
                    yield await anext(it)
                    continue
                if pending is None:
                    pending = asyncio.ensure_future(anext(it))
                delay = None if self.deadline is None else max(0, self.deadline-loop.time())
                if delay is not None and (delay == 0 or not (await asyncio.wait([pending], timeout=delay))[0]):
                    self.deadline = None
                    if self.hinted:
                        self.chat = False
                        await self.answer(None, send, ('say', GOODBYE))
                        if self.playback:
                            await self.playback
                        return
                    self.hinted = True
                    reminder = CHOICE if self.call.cue else OFFER
                    if not self.chat:
                        reminder = 'Five for home. Six to stay.' if self.call.cue else 'Press two for studio knocks.'
                    await self.answer(None, send, ('say', reminder))
                    continue
                msg = await pending
                pending = None
                yield msg
        except StopAsyncIteration:
            return
        finally:
            if pending is not None:
                pending.cancel()
                await asyncio.gather(pending, return_exceptions=True)

    async def run(self, incoming, send):
        try:
            async with aclosing(self.timed_input(incoming, send)) as messages:
                await super().run(messages, send)
        finally:
            if self.feeding:
                self.feeding.cancel()
                await asyncio.gather(self.feeding,return_exceptions=True)
            self.unconfirmed = self.partial = self.feeding = self.sent_at = None
            self.deadline = None
            self.disclosed = False
            self.window.floor = 100
