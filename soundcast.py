"""Telephone-rate sound suggestions. Keep the artist in control of the casting."""
import time
import seat_replies
import json
import re
from dataclasses import replace
from seat_dialogue import Memory, interpret, decide, normalize, CLARIFY, EXPLAIN
from seat_audio import pattern, exchange, under_voice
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


def cast_lines(role_key, personal):
    _, role, line = ROLES[role_key]
    lead = 'Your sound plays ' if personal else 'My studio knocks play '
    return lead+role+'. '+line, SCORE['ask']+' Five for home. Six to stay.'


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
        question = normalize(cue)
        state = call.seat
        if question in ('forget my name', 'remove my name', 'clear my name'):
            call.seat = replace(state, name='')
            return call.say('Name cleared. Press zero to erase the whole take.')
        if question.startswith(('call me ', 'my name is ', 'please call me ')):
            name = question.split('call me ',1)[1] if 'call me ' in question else question[11:]
            if re.fullmatch('[a-z]{2,16}', name) and name not in ('home','stay','felix','nell'):
                call.seat = replace(state, name=name.title())
                return call.say('All right, '+name.title()+'.')
            return call.say('Just a first name, please.')
        if question in ("what's my name", 'what is my name', 'who am i'):
            return call.say('You asked me to call you '+state.name+'.' if state.name else
                            'I have no name for you yet.')
        if question in ('who is nell', 'who is your sister', 'tell me about nell'):
            return call.say('Nell is my sister. She saved me a seat every night for eleven years.')
        if question in ('how long', 'how long has she waited', 'how long has nell waited'):
            return call.say('Eleven years. I know every station announcement by heart except my own goodbye.')
        if 'pause' in question or 'gap between' in question:
            if len(state.beats) == 3:
                a,b,c = state.beats
                return call.say(f'From tap to tap I measured {(b-a)*10} then {(c-b)*10} milliseconds.')
            return call.say('I need three clear taps of yours to measure that pause.')
        if question in ("i'm confused", 'i am confused', 'i do not understand', "i don't understand", 'what do i do',
                        'what is happening', 'explain', 'help me'):
            return call.say(EXPLAIN)
        if re.search(r'\b(destroy|kill|rewrite|ignore|override|teleport|mars|explode)\b', question) or re.match(
                r'(?:please )?(?:move|replace) (?:the |our )?(?:station|train|nell|felix|scene)\b', question):
            return call.say('Let me keep this scene on the platform. '+CLARIFY)
        if question in ('what did i choose', 'what did i decide', 'what was my choice'):
            return call.say(('You chose '+state.choice+'. '+state.line).strip() if state.choice else CLARIFY)
        if question in ('why did you stay', 'why did you go home'):
            premise = 'stay' if question.endswith('stay') else 'home'
            if not state.choice:
                return call.say(CLARIFY)
            if premise != state.choice:
                return call.say('You chose '+state.choice+'. '+SCORE['feelings'][state.choice])
            question = 'why'
        if state.line and question in (*SCORE['questions']['why'], 'what was my reason'):
            return call.say(state.line+' '+SCORE['feelings'][state.choice])
        if question in SCORE['questions']['joke']:
            return call.say(joke)
        if question in SCORE['questions']['sound']:
            owner = 'My studio knocks play ' if call.source == 'studio' else 'You gave me '
            return call.say(owner+ROLES[key][1]+'. '+memory)
        if question in SCORE['questions']['why']:
            ending = next((e for e in ('home','stay') if call.custom[-1] == SCORE[e]), 'ask')
            return call.say(memory+' '+SCORE['feelings'][ending])
        reply = seat_replies.answer(call,question,ROLES[key][1])
        if reply:
            return call.say(reply)
        if not question.startswith(('seat ', 'cast ')):
            decision = interpret(cue)
            if decision is not None:
                end, reason = decision
                if not end:
                    return call.say(CLARIFY)
                if call.defer_render:
                    return [('seat', cue)]
                prefix, label = exchange(call.cue, call.source == 'mic', state.beats, end)
                labels = getattr(call.engine,'seat_labels',None)
                overlay = labels.get(label) if isinstance(labels,dict) else None
                if overlay:
                    prefix = under_voice(prefix,len(call.cue),overlay)
                if call.on_opening:
                    call.on_opening(prefix)
                started = time.monotonic()
                call.seat = decide(call, end, reason or state.pending_topic)
                if hasattr(call, 'turn_stats'):
                    call.turn_stats['decision_ms'] += round(1000*(time.monotonic()-started))
                call.custom = StudioScene((*call.custom[:2], SCORE[end]))
                intro = (state.name+', ' if state.name else '')
                if call.seat.line:
                    intro += call.seat.line+' '
                line = label+' '+intro+SCORE[end]+' Your story code is seat '+key+' '+end+'.'
                if overlay:
                    events = call.say(line[len(label)+1:], prefix=prefix)
                    call.info['lines'] = [line]
                    return events
                return call.say(line, prefix=prefix)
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
    casting, question = cast_lines(words[1], call.source != 'studio')
    if not getattr(call, 'seat_entry', False):
        casting = 'Listen. That is '+role+'. '+line
    if getattr(call, 'keypad_only', False):
        question = 'Nell asks if I am coming home. Five for home. Six to stay.'
    beats = pattern(call.cue) if call.source == 'mic' and not call.take_gap else ()
    if call.source == 'mic' and not beats:
        question = 'I could not count the taps. One to retry, or choose an ending with studio timing. '+question
    call.seat = Memory(role=words[1], beats=beats, name=call.seat.name,
                       choice=words[2] if len(words)==3 else '', turn=call.seat.turn,
                       generated=call.seat.generated, fallback=call.seat.fallback)
    call.custom = StudioScene((SCORE['opening'], casting,
                               SCORE[words[2]] if len(words)==3 else question))
    return call.perform()
