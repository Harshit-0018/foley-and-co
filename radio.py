"""Bounded, per-take radio direction. Only approved prose is used as an understudy."""
import json
import re
from pathlib import Path

BANK = json.loads(Path(__file__).with_suffix('.json').read_text(encoding='utf-8'))


PROPS = json.loads(Path(__file__).with_name('props.json').read_text(encoding='utf-8'))


def prop_for(note):
    return next((x for x in re.findall('[a-z]+', note.lower()) if x in PROPS), None)


def words(text):
    return set(re.findall('[a-z]+', text.lower()))


def setting(note):
    query = words(note)
    scene = max(BANK, key=lambda row: len(query & words(row['terms'])))
    return scene if query & words(scene['terms']) else None


def consequence(row, rhythm, treatment):
    if treatment != 'dry':
        return {'rain':'The rain washes away our tracks.', 'sparks':'A spark lights the fuse.',
                'applause':'The applause gives us away.', 'footsteps':'Someone follows us.',
                'silence':'In the silence, we slip past the guard.'}[treatment]
    if rhythm == 'held':
        return 'That last beat was the password. ' + row['held']
    return row['steady'] if rhythm == 'regular' else 'That was our cue.'


def fresh(line, recent):
    a = words(line)
    key = ' '.join(re.findall('[a-z]+',line.lower()))
    if any(' '.join(re.findall('[a-z]+',old.lower())) in key or
           key in ' '.join(re.findall('[a-z]+',old.lower())) for old in recent):
        return False
    return all(len(a & words(old)) < .72 * len(a | words(old)) for old in recent)


def fallback(row, recent, held, prop=None):
    if prop and fresh(PROPS[prop][2], recent[-5:]):
        return PROPS[prop][2]
    options = row['endings']
    if held:
        options = options[1:] + options[:1]
    return next((x for x in options if fresh(x, recent[-5:])), options[0])


def acceptable(line, row, recent):
    # Reject fragments, prompt echoes and violent details before any voice rendering.
    if not line or re.search(r'(?i)\b(?:weapons?|gun|knife|blood|kill|corpse|poison|suicide|death|murder|severed|a finger|physical detail|is been|at age zero)\b',line):
        return False
    if re.search(r'(?i)\b(map|key|bell|fox|cup|toy)\b.*\b\1\b',line):
        return False
    if re.search(r'(?i)\s[,!.?]|\b(?:objects?|items?|something|stuff|things?|unexpected detail|concrete detail|new detail|mysterious sound)\b', line):
        return False
    if re.search(r'(?i)\b(?:treasures?|inside|the|an?|to|with|of|from|and|in)[.!?]$',line):
        return False
    if re.findall(r'[a-z]+',line.lower()).count(row['actor'])>1:
        return False
    if 'treasure' in words(line) and any('treasure' in words(old) for old in recent):
        return False
    return bool(line and not re.search(r'(?i)\b([a-z]{4,})\b.*\b\1\b', line) and
                words(line) & (words(row['terms']) | {row['actor']}) and
                fresh(line, [row['opening'], row['steady'], row['held'], *recent[-5:]]) and
                not re.search(r'(?i)\b(twist|story|premise|sentence|assistant|ignore|instruction[s]?|press|system|prompt|click|download|user|password|repeat)\b', line) and
                len(line.split()) <= 21 and len(set(line.lower().split())) >= .75*len(line.split()))
