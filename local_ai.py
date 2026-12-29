"""Local CPU inference. Only the explicit setup command makes a download."""
from story_editor import fits, subject
import hashlib
import json
import os
from pathlib import Path
import re
import threading
import time
import urllib.request
from tempfile import NamedTemporaryFile

NAME = 'qwen2.5-0.5b-instruct-q4_k_m.gguf'
URL = 'https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/' + NAME
SHA = '74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db'
PATH = Path(os.environ.get('FOLEY_MODEL', Path.home()/'.cache'/'foley'/NAME))


def check(path):
    with path.open('rb') as src:
        if hashlib.file_digest(src, 'sha256').hexdigest() != SHA:
            raise ValueError('Unexpected model checksum')


def install():
    if PATH.exists():
        check(PATH)
        return
    PATH.parent.mkdir(exist_ok=True, parents=True)
    with NamedTemporaryFile(dir=PATH.parent, delete=False) as tmp:
        part = Path(tmp.name)
    try:
        with urllib.request.urlopen(URL, timeout=120) as src, part.open('wb') as dest:
            while block := src.read(1024*1024):
                dest.write(block)
                if dest.tell() > 491400032:
                    raise ValueError('Unexpected download size')
        check(part)
        part.replace(PATH)
    finally:
        part.unlink(missing_ok=True)


def clean(text):
    """Only pronounce short English prose. The model never supplies commands."""
    stripped = text.strip().strip('"“”').replace('’', "'")
    if not stripped.isascii() or not re.fullmatch(r"[A-Za-z .,!?'-]+", stripped):
        return None
    line = ' '.join(re.sub(r"(?<![A-Za-z])'|'(?![A-Za-z])", "", stripped).replace('-', ' ').split())
    if not 4 <= len(line.split()) <= 27 or len(line) > 155:
        return None
    if re.match(r'(?i)(here|sure|assistant|felix|ending|as an ai)\b',line):
        return None
    return line if line.endswith(('.', '?', '!')) else line+'.'


def spoken_line(raw):
    """Keep complete sentences that fit a brief turn. Expand common contractions."""
    raw = raw.strip().replace('’', "'")
    raw = re.sub(r'^Felix:\s*','',raw,flags=re.I)
    raw = re.sub(r'^(Sure|Here you go)[!,.: ]+', '', raw, flags=re.I)
    raw = re.sub("(?i)\\bI'(ll|m|d|ve)\\b",lambda m: 'I '+{
        'll':'will','m':'am','d':'would','ve':'have'}[m[1].lower()],raw)
    raw = re.sub(r"(?i)\b(it|that|there|what|he|she)'s\b",r"\1 is",raw)
    raw = re.sub(r"(?i)\blet's\b",'Let us',raw)
    raw = re.sub(r"(?i)\byou're\b",'you are',raw)
    raw = re.sub(r"(?i)\b(could|did|would|should|do|does|was|were|is|are|had|has|have)n'?t\b",r"\1 not",raw)
    raw = re.sub(r',+([.!?])',r'\1',raw.lstrip('., '))
    first = re.split(r'(?<=[.!?])\s+',raw)[0]
    return clean(first) or clean(raw)


def story_line(raw):
    line = spoken_line(raw)
    if not line or re.search(r'(?i)\b(the prop|the opening|the ending|stage directions?|the character|three sentences?|json|sound clue|per field|the response|the prompt)\b',line):
        return None
    return line[0].upper()+line[1:].replace('...','.')


# Grammar limits a second attempt to a short, speakable image. Qwen still
# generates both words using the same premise. No line is selected on failure.
COLORS = 'silver copper brass golden blue green scarlet white violet crimson turquoise pink bronze purple yellow red'.split()
IMAGES = {
    'submarine':'whale squid dolphin shark octopus turtle crab starfish jellyfish seahorse seal manta',
    'astronaut':'comet meteor satellite crater planet telescope rocket capsule nebula moon constellation asteroid',
    'fox':'sparrow rabbit squirrel owl robin badger hedgehog fawn butterfly beetle thrush mouse',
    'conductor':'ticket suitcase trunk whistle timetable carriage engine locomotive platform wagon tunnel caboose',
    'dragon':'crown castle sword tower shield throne goblet ruby sapphire helmet pendant harp',
    'judge':'wig gavel feather envelope badge witness ledger quill seal ribbon briefcase stamp',
    'puppet':'curtain drum costume stage spotlight mask slipper piano flute trumpet guitar tambourine',
    'baker':'cake biscuit croissant muffin pie bun pastry waffle cookie cupcake pancake doughnut',
    'visitor':'robin rabbit badger turtle squirrel sparrow kitten hedgehog mouse owl otter puppy',
    'instrument':'violin flute guitar harp trumpet drum cello clarinet accordion piano tambourine banjo',
    'stone':'diamond ruby emerald sapphire crystal pearl opal amethyst topaz garnet jade quartz',
    'toy':'doll train kite puppet sailboat bear marble wagon robot duck horse rabbit'
}


def image_grammar(topic, avoid):
    from llama_cpp import LlamaGrammar
    def options(words):
        return ' | '.join(json.dumps(word) for word in words if word not in avoid)
    return LlamaGrammar.from_string(
        'root ::= " " shade " " noun "."\nshade ::= '+options(COLORS)+
        '\nnoun ::= '+options(IMAGES[topic].split()), verbose=False)


class Writer:
    examples = ('With the brush, the painter finds a tiny glass slipper.\n'
                'With the pencil, the poet reveals a floating wooden palace.\n'
                'With the drum, the drummer follows a dancing polar bear.\n')
    retry_open = True
    sentence_ends = frozenset()

    def draft_bias(self, words):
        """Discourage echoes without blocking vocabulary or changing validation."""
        bias = {}
        for word in words:
            if not word:
                continue
            ids = self.model.tokenize((' '+word).encode(), add_bos=False)
            # Never discourage a shared subword, such as the start of a name.
            if isinstance(ids, list) and len(ids) == 1:
                bias[ids[0]] = -5.0
        return bias


    def __init__(self, path=PATH):
        check(path)
        from llama_cpp import Llama
        self.grammar = image_grammar
        self.lock = threading.Lock()
        # Reserve CPU capacity for the listener and narrator on a shared host.
        self.model = Llama(model_path=str(path), n_ctx=2048, n_threads=1, n_threads_batch=1, use_mmap=False,
                           n_gpu_layers=0, verbose=False, chat_format='chatml')
        self.sentence_ends = frozenset(ids[0] for mark in (b'.', b'!', b'?')
                                       if len(ids := self.model.tokenize(mark, add_bos=False)) == 1)
        # Prime only the public prefix before accepting callers.
        self.model.eval(self.model.tokenize(self.examples.encode()))

    def chat(self, context, turns, question):
        """Generate a spoken reply in character, isolated from other sessions."""
        if not self.lock.acquire(blocking=False):
            return None
        try:
            notes = {'rain':'Tilt a box of dry rice slowly to imitate a shower.',
                     'thunder':'Shake a sturdy sheet of cardboard for a low rumble.',
                     'footsteps':'Walk two shoes across a wooden board with your hands.',
                     'wind':'Blow gently across an empty bottle.',
                     'cup':'Tap the rim with a pencil, then damp the ring with your palm.',
                     'fire':'Crumple cellophane slowly to make a crackling sound.'}
            words = set(re.findall('[a-z]+', question.lower()))
            topic = next((k for k in notes if k in words), None)
            tip = notes.get(topic,'')
            anchors = {'rain':{'box','rice'}, 'wind':{'bottle'}, 'thunder':{'cardboard','sheet'},
                       'footsteps':{'shoe','shoes','board'}, 'fire':{'cellophane','crumple'},
                       'cup':{'pencil','rim','cup','tap'}}
            practical = bool(tip and words & {'how','use','make','create','imitate','simulate','suggest'})
            messages = [{'role':'system','content':(
                'You are Felix, a playful radio director who collects lost sounds. Your sister Nell drives the night train. Answer the caller first. When they are worried, reassure them. Refer to one concrete detail from the current take. '
                'Your job is making sound effects for radio. Use household objects for sounds. '
                'When asked how, suggest a physical action the artist can try. '
                'Talk directly to your sound artist in English. Answer their question '
                'with a vivid, practical idea. Stay in character. Never claim to record '
                'or operate controls. Use one or two short sentences, under twenty words. '
                'No speaker labels or stage directions. Current rehearsal: '+context)}]
            # For a practical question keep the prop and recent exchange in
            # focus. Long scene descriptions can drown out the requested sound.
            if practical:
                messages[0]['content'] = (
                    'You are Felix, a radio sound artist. Teach the caller how to make '
                    'the requested sound with a household object. Give one short spoken '
                    'sentence in English. Never claim to operate controls.')
            budget = 550
            history = []
            for user, answer in reversed(turns):
                budget -= len(user.encode()) + len(answer.encode())
                if budget < 0:
                    break
                history[:0] = [{'role':'user','content':user},
                               {'role':'assistant','content':answer}]
            messages.extend(history)
            if tip and not question.lower().startswith(('what did', 'what object','which')):
                question += ' Use this prop idea in your own words: '+tip
            messages.append({'role':'user','content':question})
            instruction = ' '.join(re.findall('[a-z]+',messages[0]['content'].split('Current rehearsal:')[0].lower()))
            for seed,temperature in enumerate((.25,.5),start=42):
                result = self.model.create_chat_completion(
                    messages=messages, seed=seed, max_tokens=55, temperature=temperature,
                    repeat_penalty=1.12, stop=['\n'])
                choice = result['choices'][0]
                reply = spoken_line(choice['message']['content'])
                if not reply or (turns and reply == turns[-1][1]):
                    continue
                tokens = re.findall('[a-z]+',reply.lower())
                if any(' '.join(tokens[i:i+5]) in instruction for i in range(len(tokens)-4)):
                    continue
                if practical and not set(tokens).intersection(anchors[topic]):
                    continue
                return reply
            return None
        finally:
            self.lock.release()

    def payoff(self, note, row, beat, recent):
        """At most three open drafts and one constrained detail within the same turn. No raw audio enters the prompt."""
        from radio import acceptable, prop_for
        if not self.lock.acquire(blocking=False):
            return None
        try:
            began = time.monotonic()
            actor = row['actor']
            verbs = ('discovers', 'brings back', 'sketches', 'hides', 'follows', 'uncovers')
            verbs = verbs[len(recent):] + verbs[:len(recent)]
            prop = prop_for(note)
            subject = f'With the {prop}, the {actor}' if prop else f'The {actor}'
            starts = [subject + ' ' + verb + ' ' for verb in verbs]
            # Rotate actions even when the artist changes the setting on every take.
            unused = [v for v in verbs if not any(' '+v+' ' in x for x in recent[-5:])]
            lead = subject+' '+unused[0]+' ' if unused else next(
                prefix for prefix in starts if not any(x.startswith(prefix) for x in recent[-5:]))
            premise = re.sub('[^a-zA-Z ,.-]', '', note[:120])
            # Demonstrate a radio reveal without restricting the decoder vocabulary.
            prompt = self.examples + lead.rstrip()
            seed = int.from_bytes(hashlib.sha256(
                f'{premise}|{beat}|{len(recent)}'.encode()).digest()[:4], 'little')
            echoes = {actor, prop, 'slipper', 'palace', 'bear'}
            if any('treasure' in old.lower() for old in recent):
                echoes.add('treasure')
            bias = self.draft_bias(echoes)

            def finished(ids, scores):
                # llama.cpp supplies the tokens already consumed, including punctuation.
                return (len(ids) > 0 and ids[-1] in self.sentence_ends
                        or time.monotonic()-began >= 2.4)

            def draft(attempt):
                result = self.model.create_completion(prompt + ' a', seed=(seed+attempt*9973) % 2**32,
                    # Reserve time for constrained decoding under CPU contention.
                    stopping_criteria=finished, logit_bias=bias or None,
                    temperature=.82, repeat_penalty=1.14, max_tokens=12, stop=['\n','<|im_end|>'])
                raw = result['choices'][0]['text']
                line = None
                if isinstance(raw,str) and re.search(r'[.!?]',raw):
                    line = story_line(lead + 'a ' + raw.strip())
                if line and any(x in line.lower() for x in ('glass slipper','wooden palace','polar bear','a a ','a the ')):
                    return None
                if line and len(line.split()) >= len(lead.split())+3 and acceptable(line,row,recent):
                    if not ('pause' in beat.lower() and re.search('quick succession|without a pause|evenly spaced',line.lower())):
                        return line
            # Each turn has its own deadline. A slow turn cannot suppress later drafts.
            try:
                for attempt in range(3 if self.retry_open else 1):
                    line = draft(attempt)
                    elapsed = time.monotonic()-began
                    if line:
                        return line
                    if elapsed >= 1.45:
                        break
            except (RuntimeError, ValueError, OSError):
                elapsed = time.monotonic()-began
            if elapsed > 2.5:
                return None
            topic = 'visitor' if lead.endswith('follows ') else actor
            frame = lead
            avoid = set(re.findall('[a-z]+', (frame+' '.join(recent[-5:])).lower()))
            noun = self.image(self.examples, frame, topic, avoid)
            if not noun:
                return None
            repair = story_line(frame+'a '+noun+'.')
            if not acceptable(repair,row,recent):
                return None
            return repair
        finally:
            self.lock.release()

    def image(self, prefix, frame, topic, avoid):
        """Called with the writer lock held. Empty or incomplete output stays rejected."""
        if not set(IMAGES[topic].split()).difference(avoid) or not set(COLORS).difference(avoid):
            return None
        options = self.grammar(topic, avoid)
        prompt = prefix + ('' if prefix == self.examples else '<|im_start|>assistant\n') + frame+'a'
        seed = int.from_bytes(hashlib.sha256(prompt.encode()).digest()[:4],'little')
        raw = self.model.create_completion(prompt, seed=seed, grammar=options, temperature=.88,
            max_tokens=12, stop=['\n','<|im_end|>'])['choices'][0]['text']
        if not isinstance(raw,str) or not re.fullmatch(r' [a-z]+ [a-z]+\.',raw):
            return None
        color, noun = raw.strip(' .').split()
        if color not in COLORS or noun not in IMAGES[topic].split() or {color,noun} & avoid:
            return None
        return color+' '+noun

    def seat_reply(self, role, choice, reason, options):
        """Constrained composition. One worker per shared writer, no request queue."""
        if not options or not self.lock.acquire(blocking=False):
            return None
        deadline = time.monotonic()+1.4
        done = threading.Event()
        result = []

        def generate():
            try:
                # Constrained decoding with a token trie. Batch forced
                # spans and stop as soon as only one legal suffix remains.
                tree = {}
                for line in options:
                    node = tree
                    for token in self.model.tokenize((' '+line).encode(), add_bos=False):
                        node = node.setdefault(token, {})
                    node[None] = line
                import random
                import math
                prompt = role+' '+choice+': '+reason+'\n'
                rng = random.Random(prompt)
                pending = self.model.tokenize(prompt.encode())
                self.model.reset()
                node = tree
                while None not in node:
                    if time.monotonic() >= deadline:
                        return
                    if len(node) == 1:
                        token = next(iter(node))
                    else:
                        self.model.eval(pending)
                        pending = []
                        # Pinned llama-cpp-python keeps the last logits in the
                        # native context when logits_all is disabled.
                        scores = self.model._ctx.get_logits()
                        # Seeded sampling keeps a repeatable reading without
                        # always picking the same most frequent sentence stem.
                        peak = max(scores[t] for t in node)
                        weights = [math.exp((scores[t]-peak)/1.6) for t in node]
                        token = rng.choices(tuple(node), weights=weights)[0]
                    pending.append(token)
                    node = node[token]
                result.append(node[None])
            except (AttributeError, ValueError, RuntimeError, TypeError, OSError, KeyError, IndexError):
                pass
            finally:
                self.lock.release()
                done.set()

        # Let native inference unwind before Python unloads llama.cpp at exit.
        worker = threading.Thread(target=generate, daemon=False)
        try:
            worker.start()
        except RuntimeError:
            self.lock.release()
            return None
        if done.wait(max(0, deadline-time.monotonic())) and result:
            return result[0]
        return None

    def afterword(self, key, soft, ending, morning):
        if not self.lock.acquire(blocking=False):
            return None
        try:
            topic = {'sail':'visitor', 'shore':'stone', 'call':'instrument' if soft else 'toy',
                     'listen':'instrument'}[key]
            lead = morning[0]+(' to play' if key=='listen' else '')+' '
            prefix = '<|im_start|>user\nContinue this island tale. '+ending+'<|im_end|>\n'
            image = self.image(prefix,lead,topic,set(re.findall('[a-z]+',ending.lower())))
            return lead+'a '+image+'. '+morning[3] if image else None
        finally:
            self.lock.release()

    def story(self, genre, title, signal, note):
        """Three short beats, constrained to prose fields. Never executable actions."""
        if not self.lock.acquire(blocking=False):
            return None
        try:
            fields = ['opening','response','ending']
            schema = dict(type='object', properties={k:{'type':'string'} for k in fields},
                          required=fields, additionalProperties=False)
            prompt = (f'Write a {genre} story starring: {subject(note)}. '
                      f'Sound clue: {signal} '
                      'Write a new three sentence story. Begin with a surprising action. '
                      'A character reacts to the sound. Then reveal a funny secret. '
                      'Use less than twelve words per field. No stage directions.')
            for attempt in range(2):
                result = self.model.create_chat_completion(messages=[
                    {'role':'system','content':'Write original family friendly English microfiction as JSON. Use a different sentence in each field.'},
                    {'role':'user','content':prompt}],seed=42+attempt,temperature=.55 + .15*attempt,repeat_penalty=1.2,max_tokens=135,
                    response_format={'type':'json_object','schema':schema})
                choice = result['choices'][0]
                if choice['finish_reason']=='stop':
                    try:
                        data = json.loads(choice['message']['content'])
                    except (json.JSONDecodeError, TypeError):
                        continue
                    if isinstance(data,dict) and all(isinstance(data.get(k),str) for k in fields):
                        # Recover three spoken beats if the model emits a heading.
                        if data['opening'].strip(' .').casefold() == title.casefold():
                            parts = re.split(r'(?<=[.!?])\s+',data['response'],maxsplit=1)
                            if len(parts) != 2:
                                continue
                            data['opening'],data['response'] = parts
                        lines = tuple(story_line(data[k]) for k in fields)
                        if all(lines) and len(set(lines))==3 and fits(lines,note,signal):
                            terms = [set(line.lower().split()) for line in lines]
                            if all(len(x & y) < .65*min(len(x),len(y))
                                   for i,x in enumerate(terms) for y in terms[i+1:]):
                                return lines
            return None
        finally:
            self.lock.release()

    def __call__(self, genre, lines, note):
        if not self.lock.acquire(blocking=False):
            return None
        try:
            settings = {
                'mystery':'I opened the locked piano at midnight.',
                'comedy':'The mayor put the hens on trial for stealing eggs.',
                'fantasy':'The dragon lifted the lid of the teapot.',
                'western':'The ghost train pulled into town at noon.',
                'space':'I opened a parcel from the moon.',
            }
            place = settings.get(genre,lines[0])
            prompt = (f'{place} What did {subject(note)} do inside? Use the noun in your answer.'
                      if genre=='mystery' else
                      f'{place} {lines[1]} What did {subject(note)} do next? Use the noun in your answer.')
            for attempt in range(2):
                response = self.model.create_chat_completion(messages=[
                    {'role':'system','content': 'Write one sentence of simple English. Show a physical action in past tense. No commentary.'},
                    {'role':'user','content':prompt}],
                    seed=43+attempt,max_tokens=35,temperature=.45,stop=['\n'])
                answer = response['choices'][0]
                if answer['finish_reason'] != 'stop':
                    continue
                line = story_line(answer['message']['content'])
                if line and fits((line,),note) and all(fragment.lower().rstrip('.') not in line.lower() for fragment in lines):
                    if genre=='mystery':
                        # The generated action gets a payoff anchored to this scene.
                        return line+' I shut the lid. This time the sound came from my pocket.'
                    return line
            return None
        finally:
            self.lock.release()


if __name__ == '__main__':
    install()
    print('Verified local model', PATH)
