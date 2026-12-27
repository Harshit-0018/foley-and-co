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


class Writer:
    def __init__(self, path=PATH):
        check(path)
        from llama_cpp import Llama
        self.lock = threading.Lock()
        self.model = Llama(model_path=str(path), n_ctx=2048, n_threads=2, n_threads_batch=2,
                           n_gpu_layers=0, verbose=False, chat_format='chatml')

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
                'You are Felix, the playful director of a radio theatre. '
                'Your job is making sound effects for radio. Use household objects for sounds. '
                'When asked how, suggest a physical action the artist can try. '
                'Talk directly to your sound artist in English. Answer their question '
                'with a vivid, practical idea. Stay in character. Never claim to record '
                'or operate controls. Use one or two short sentences, under twenty words. '
                'No speaker labels or stage directions. Current rehearsal: '+context)}]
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
        """One scene and at most one short repair for the phone. No raw audio enters the prompt."""
        from radio import acceptable, prop_for
        if not self.lock.acquire(blocking=False):
            return None
        try:
            began = time.monotonic()
            actor = row['actor']
            verbs = ('discovers', 'brings back', 'finds a message inside', 'hides', 'invites', 'uncovers')
            verbs = verbs[len(recent):] + verbs[:len(recent)]
            prop = prop_for(note)
            subject = f'With the {prop}, the {actor}' if prop else f'The {actor}'
            starts = [subject + ' ' + verb + ' ' for verb in verbs]
            # Rotate actions even when the artist changes the setting on every take.
            unused = [v for v in verbs if not any(' '+v+' ' in x for x in recent[-5:])]
            lead = subject+' '+unused[0]+' ' if unused else next(
                prefix for prefix in starts if not any(x.startswith(prefix) for x in recent[-5:]))
            premise = re.sub('[^a-zA-Z ,.-]', '', note[:120])
            focus = ' Reveal a surprising physical detail in six words.' if prop else ''
            prompt = ('<|im_start|>system\nWrite one short playful sentence with an unexpected concrete detail. English only.<|im_end|>\n'
                      f'<|im_start|>user\nSetting: {premise}. {beat}{focus} What happens next?<|im_end|>\n'
                      f'<|im_start|>assistant\n{lead.rstrip()}')
            result = self.model.create_completion(prompt, seed=73+len(recent),
                temperature=.76, repeat_penalty=1.15, max_tokens=23, stop=['\n','<|im_end|>'])
            raw = result['choices'][0]['text']
            line = None
            if isinstance(raw,str) and re.search(r'[.!?]',raw):
                line = story_line(lead + raw.strip())
            if line and len(line.split()) >= len(lead.split())+3 and acceptable(line,row,recent):
                if not ('pause' in beat.lower() and re.search('quick succession|without a pause|evenly spaced',line.lower())):
                    return line
            # Leave room for narration. A slow model should not queue another attempt.
            if time.monotonic()-began > 2.5:
                return None
            hints = {'submarine':'sea creature','astronaut':'planet','fox':'woodland animal',
                     'conductor':'piece of luggage','dragon':'gemstone','judge':'farm animal',
                     'puppet':'musical instrument','baker':'pastry'}
            hint = 'small animal' if lead.endswith('invites ') else hints.get(actor,'musical instrument')
            prompt = ('<|im_start|>system\nAnswer with just one noun. English only.<|im_end|>\n'
                      f'<|im_start|>user\nName a {hint}.<|im_end|>\n<|im_start|>assistant\nA')
            raw = self.model.create_completion(prompt, seed=107+len(recent),
                temperature=.35, max_tokens=10, stop=['\n','<|im_end|>'])['choices'][0]['text']
            if not isinstance(raw,str):
                return None
            match = re.match(r'A(n?) ([a-zA-Z][a-zA-Z -]{1,30}?)(?:[.!]| is )','A'+raw)
            if not match:
                return None
            noun = match[2].lower()
            if noun == hint or actor in noun.split() or len(noun.split())>4 or re.search(r'\b(?:of|or|and|a|the|an|in|to|for|with|very|small|red|blue|called|name|noun|answer|unknown|gun|knife|poison|blood|death)\b',noun):
                return None
            if any(noun in old.lower() for old in recent):
                return None
            repair_lead = lead.replace('finds a message inside ', 'finds a sketch of ')
            repair = story_line(repair_lead+'a'+match[1]+' '+noun+'.')
            return repair if acceptable(repair,row,recent) else None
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
