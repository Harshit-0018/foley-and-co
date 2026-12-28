"""Telephone-rate sound suggestions. Keep the artist in control of the casting."""
import json
from pathlib import Path
from struct import iter_unpack

SCORE = json.loads(Path(__file__).with_name('seat.json').read_text())
ROLES = {row[0]: row[1:] for row in SCORE['roles']}


def suggest(pcm):
    samples = [s for s, in iter_unpack('<h', pcm)]
    frames = [samples[i:i+80] for i in range(0, len(samples), 80)]
    powers = [sum(x*x for x in frame) for frame in frames]
    peak = max(powers, default=0)
    if not peak:
        return None
    count = edges = bursts = 0
    last = -10
    for i, (frame, power) in enumerate(zip(frames, powers)):
        if power < peak*.05:
            continue
        bursts += i-last > 5
        last = i
        count += 1
        edges += sum((a < 0) != (b < 0) for a, b in zip(frame, frame[1:]))
    if bursts >= 2:
        return 'steps'
    if count <= 12:
        return 'ticket'
    if edges/count >= 30:
        return 'rain' if count > 42 else 'wire'
    return 'bell' if edges/count >= 10 else 'engine'


def seat_turn(call, cue):
    from foley import knocks
    from story_editor import StudioScene
    from director import Director
    active = isinstance(call.custom, tuple) and call.custom[0] == SCORE['opening']
    if cue in ('soundcast', 'cast my sound', 'the last seat', 'play the last seat'):
        key = suggest(call.cue) if call.cue else 'steps'
        if not key:
            return call.say('I need a louder take. Press one to record.')
        return call.say('Try '+ROLES[key][1]+'. Say cast '+key+
                        ', or press seven. You can cast ticket, bell, rain, engine, steps or wire.')
    if active:
        # Derive memory from the current cut so a retake or erasure cannot leak old cues.
        key = next(k for k, role in ROLES.items() if call.custom[1].endswith(role[2]))
        memory, joke = SCORE['asides'][key]
        question = cue.rstrip('?.!')
        if question in SCORE['questions']['joke']:
            return call.say(joke)
        if question in SCORE['questions']['sound']:
            return call.say('You gave me '+ROLES[key][1]+'. '+memory)
        if question in SCORE['questions']['why']:
            ending = next((e for e in ('home','stay') if call.custom[-1] == SCORE[e]), 'ask')
            return call.say(memory+' '+SCORE['feelings'][ending])
    if active and cue in ('home', 'stay', 'go home', 'stay on air'):
        end = cue.split()[-1] if 'home' in cue else 'stay'
        call.custom = StudioScene((*call.custom[:2], SCORE[end]))
        return call.say(SCORE[end]+' Your story code is seat '+key+' '+end+'.')
    words = cue.split()
    if len(words) not in (2, 3) or words[0] not in ('seat','cast') or words[1] not in ROLES:
        return None
    if len(words)==3 and words[2] not in ('home','stay'):
        return None
    if not call.cue:
        call.cue = knocks()
        call.source = 'studio'
    _, role, line = ROLES[words[1]]
    call.treatment = {'rain':'rain','wire':'sparks','steps':'footsteps'}.get(words[1], 'dry')
    call.director.effect = Director().effect
    lead = 'Listen. That is '
    if getattr(call, 'seat_entry', False):
        lead = 'My studio knocks play ' if call.source == 'studio' else 'Your sound plays '
    question = SCORE['ask']+' Five for home. Six to stay.'
    if getattr(call, 'keypad_only', False):
        question = 'Nell asks if I am coming home. Five for home. Six to stay.'
    call.custom = StudioScene((SCORE['opening'], lead+role+'. '+line,
                               SCORE[words[2]] if len(words)==3 else question))
    return call.perform()
