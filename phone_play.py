"""The Last Broadcast. Carry a branch by saying its name, without storing caller IDs."""
import json
import re
from pathlib import Path

from director import Director
from foley import knocks
from story_editor import StudioScene

SCORE = json.loads(Path(__file__).with_name('broadcast.json').read_text())


class Broadcast(StudioScene):
    """Immutable dialogue with a path of act keys. Contains no recordings."""


def play(call, path, soft=False):
    if not call.cue:
        call.cue, call.source = knocks(), 'studio'
    key = path[-1]
    opening, bridge, ending, options, *_ = SCORE['acts'][key]
    if soft:
        opening = SCORE['soft'][key]
    if key == 'start':
        signal = call.rhythm or 'regular'
        if call.treatment != 'dry':
            signal = 'silence' if call.treatment == 'silence' else 'effect'
        bridge = SCORE['signals'][signal]
    if call.rhythm == 'held' and call.treatment != 'silence':
        ending = SCORE['held'].get(key, ending)
    if options:
        ending += ' ' + ' or '.join(options) + '?'
    call.director.effect = Director().effect
    scene = Broadcast((opening, bridge, ending))
    scene.path, scene.soft = path, soft
    call.custom = scene
    return call.perform()


def redirect(words):
    """Resolve the last artistic revision without turning it into a recording command."""
    parts = re.split(r'(?:^|[,; —-]+)(?:no[, ]+wait|actually|scratch that|i mean|on second thought|no|wait)[, —-]+', words)
    last = parts[-1].strip()
    if re.match(r'(?:(?:the |a )?(?:first|second|one|two|lamp|bell|boat|shore|listen|call|ring|light|board|stay)|improvise|make it|take us to|set it in|switch to|try|turn my knocks into)\b', last):
        return last
    return words


def route(call, cue):
    if cue == 'start the story' or re.fullmatch(r'(?:play |start )?(?:the )?last broadcast', cue):
        return play(call, ('start',))
    resume = re.fullmatch(r'resume (?:at )?(lamp|bell)', cue)
    if resume:
        return play(call, ('start', resume[1]))
    scene = call.custom
    if not isinstance(scene, Broadcast):
        return None
    path = scene.path
    key = path[-1]
    options = SCORE['acts'][key][3]
    if cue in ('what happens next', 'the next morning', 'tomorrow', 'and then', 'afterword'):
        if options:
            return call.say('We have a choice to make first. ' + ' or '.join(options) + '?')
        context = 'Pip is a girl running an island radio station. ' + ' '.join(scene)
        if hasattr(type(call.writer), 'afterword'):
            try:
                line = call.writer.afterword(key, scene.soft, scene[-1], SCORE['morning'][key])
            except (ValueError, RuntimeError, OSError, TypeError, IndexError, KeyError):
                line = None
            generated = isinstance(line, str) and bool(line)
        else:
            line, generated = call.dialogue.reply(call.writer, 'Tell me one kind thing Pip does the next morning.', context)
        if not generated or not re.search(r'\bpip\b', line, re.I) or re.search(
                r'[?]|\b(?:he|his|himself|blood|death|dead|dies|kill|gun|knife|murder|terror|suicide|press|button|prompt|story)\b', line, re.I):
            line, generated = SCORE['tomorrow'][key], False
        events = call.say(line)
        call.info['conversational'] = generated
        return events
    if cue in ('rewind', 'go back', 'previous take', 'undo'):
        if len(path) == 1:
            return call.say('We are at the opening. Light the lamp or ring the bell?')
        return play(call, path[:-1], scene.soft)
    if cue in ('why', 'how does pip feel', 'why did that happen', 'what changed'):
        if key in SCORE['held'] and scene[-1] == SCORE['held'][key]:
            return call.say('That pause was your signature. ' + scene[-1])
        return call.say(SCORE['why'][key])
    if cue in ('story so far', 'recap', 'what happened', 'what do you remember'):
        choices = [SCORE['acts'][a][3][SCORE['routes'][a].index(b)].lower()
                   for a, b in zip(path, path[1:])]
        return call.say(('You chose to ' + ', then '.join(choices) + '. ' if choices else '') + scene[-1])
    if cue in ('bookmark', 'save my place'):
        return call.say('Next time, say resume ' + path[1] + ' to return to act two.' if len(path)>1
                        else 'Choose the lamp or bell first.')
    if cue in ('softer tone', 'make it gentler', 'make it tense', 'more suspense'):
        return play(call, path, cue in ('softer tone', 'make it gentler'))
    if cue in ('help', 'what are my options', 'what can i do'):
        return call.say(' or '.join(options) + '?' if options else 'That is a wrap. Say rewind to try another ending.')
    word = re.sub(r'\b(?:the|please|i|lets|choose|to|want)\b', '', cue)
    word = ' '.join(word.split())
    for index, label in enumerate(options):
        label = label.lower().replace(' the ', ' ')
        if word in (label, label.split()[0], label.split()[-1]):
            return play(call, path + (SCORE['routes'][key][index],), scene.soft)
    for i, ordinal in enumerate(('first', 'second')):
        if word in (ordinal, ordinal+' one', ('one','two')[i], ('left','right')[i]):
            if not options:
                return call.say('That was the last act. Say rewind to change the ending.')
            return play(call, path + (SCORE['routes'][key][i],), scene.soft)
    return None


def story_choices(call):
    """Allow no capture, deletion, or external actions in the restricted recognizer."""
    choices=['play the last broadcast','start the last broadcast','last broadcast',
             'resume bell','resume lamp','start the story']
    if isinstance(call.custom,Broadcast):
        choices += ['rewind','go back','story so far','why','tomorrow','what happens next']
        options = SCORE['acts'][call.custom.path[-1]][3]
        if options:
            choices += ['first one','second one'] + [line.lower() for line in options]
    return choices
