"""Interpret suggestions without giving a text generator control of the cut."""
from dataclasses import dataclass, replace
import re


@dataclass(frozen=True)
class Memory:
    role: str = ''
    beats: tuple = ()
    name: str = ''
    turn: int = 0
    choice: str = ''
    first: str = ''
    previous: str = ''
    first_image: str = ''
    previous_image: str = ''
    reason: str = ''
    pending_topic: str = ''
    line: str = ''
    source: str = ''
    mark: str = ''
    heard: bool = False
    generated: int = 0
    fallback: int = 0


HOME = (r"(?:go|head) home to (?:nell|your sister)|go (?:back )?home|head (?:back )?home|come home|return home|"
        r"(?:head|go|come) (?:back )?to nell|"
        r"get (?:back )?on board|make (?:it |your way )?home|go be with (?:nell|your sister)|"
        r"(?:take|catch) (?:the |your )?(?:last )?(?:ride|train) home|"
        r"(?:take|catch|board|get on|ride) (?:that |the |your |this )?(?:last )?train|"
        r"(?:go (?:and )?see|join|go to|go with|choose|go back to) (?:nell|your sister)|"
        r"leave (?:the )?(?:studio|station)|home")
STAY = (r"go on (?:the )?air|stay (?:on (?:the )?air|(?:at|in) the (?:studio|station)|here|put|behind)|"
        r"keep (?:the )?(?:station |show |broadcast )?(?:on (?:the )?air|going|running|alive)|"
        r"keep (?:broadcasting|talking)|finish (?:the |your )?(?:show|shift)|"
        r"remain on air|choose (?:the )?station|stay with (?:the |your )?(?:listeners|audience|show)|"
        r"(?:keep|leave) (?:the |your )?(?:radio|mic|microphone|transmitter) (?:on|open|running)|"
        r"(?:continue|carry on) (?:broadcasting|the show)|stay")
INTENT = re.compile(r'\b(?:(?P<home>'+HOME+r')|(?P<stay>'+STAY+r'))\b')
NEGATIVE = re.compile(r"\b(?:not|never|no|cannot|dont|cant|wont|shouldnt|\w+n't|avoid|stop|neither|without)\b")
UNCERTAIN = re.compile(r"\b(?:maybe|perhaps|unsure|not sure|might|either|probably|undecided|"
                       r"i guess|i wonder|if|or|whether|what|why|would|could|should i|should you|can you)\b")
LEAD = re.compile(r"(?:(?:please|felix|well|just|now|wait|actually|instead|i think|think|then|i say|"
                  r"my gut says|i reckon|i really want you to|go ahead and|my vote is|my choice is|i recommend|i say you should|i really think|i think that|i suggest|i vote for|i choose|i want you to|i'd|you should|you must|"
                  r"you need to|you ought to|you have to|you better|let's|it's time to) )*")
CLARIFY = 'I want to get this right. Say please go home or stay on air.'
EXPLAIN = 'My sister saved me a seat for eleven years. Do I take it or keep broadcasting?'


def normalize(text):
    return ' '.join(re.findall("[a-z']+", text.lower().replace('’', "'")))


FILLERS = re.compile(
    r"^(?:(?:uh+|um+|erm|hmm+|okay|ok|hey felix|you know what|you know|well|"
    r"honestly|to be honest|look|listen|all right|alright|felix|right|so) )+")
REVISION = re.compile(
    r"\b(?:actually|on second thoughts?|i changed my mind|scratch that|wait|make that|"
    r"hold on|no hang on|let me start over|sorry make that|i mean|no wait|hang on|let me rephrase|i take that back|no sorry|sorry i meant)\b")


def interpret(text):
    """Return None for conversation, an empty choice for ambiguity, else a decision."""
    words = normalize(text)
    words = FILLERS.sub("", words)
    # Only a complete replacement instruction can supersede an earlier direction.
    parts = REVISION.split(words)
    if len(parts) > 1 and INTENT.search(' '.join(parts[:-1])):
        words = FILLERS.sub("", parts[-1].strip())
        if not INTENT.search(words):
            return '', ''
    elif len(parts) == 2 and not parts[0].strip() and words.startswith(("hold on ", "hang on ", "no wait ", "sorry i meant ", "let me start over ", "let me rephrase ")):
        words = FILLERS.sub("", parts[-1].strip())
    if re.search(r"\b(?:not sure|don't know|changed my mind|just kidding|only joking|i reconsider|not convinced|cancel that|never mind|nevermind|or maybe|i guess|i suppose|i wonder|possibly|probably not|not ready|haven't decided)\b",words) and INTENT.search(words):
        return '', ''
    matches = list(INTENT.finditer(words))
    if not matches:
        return None
    if len(matches) != 1 or '?' in text or len(text) > 220:
        return '', ''
    match = matches[0]
    prefix, tail = words[:match.start()], words[match.end():].strip()
    if not LEAD.fullmatch(prefix) or UNCERTAIN.search(prefix) or NEGATIVE.search(prefix):
        return '', ''
    if match.group() == 'stay' and tail == 'on there':
        tail = ''
    tail = re.sub(r'^(?:(?:felix|please|instead|now|tonight|for me)\b *)+', '', tail)
    if re.search(r"\b(?:or|but|unless|maybe|perhaps|instead|actually|wait|if|unsure|undecided|rather|kidding|joking)\b", tail):
        return '', ''
    reason = re.sub(r'^(?:because|since|for|so that|as)\b *', '', tail)
    # At telephone bandwidth "can" and "can't" are easy to confuse.
    # A contradictory reason needs confirmation before changing the cut.
    if match.lastgroup == 'home' and re.search(
            r"\b(?:can't|cannot|cant|can not|won't|will not) (?:survive|manage|run|cope|continue) without you\b", reason):
        return '', ''
    if re.search(r"\b(?:is not|isn't|wasn't|was not|not what|not my|not the|not a|no thanks|bad idea|wrong choice|i refuse)\b", reason):
        return '', ''
    if reason and ((NEGATIVE.match(reason) and tail == reason) or re.search(
            r"\b(?:changed my mind|i didn't mean|not sure|not now|not today|not tonight|forget that|can't decide|cannot decide|not really|don't know|i mean|take that back)\b", reason)):
        return '', ''
    if reason and re.search(r"\b(?:go|leave|stay|choose|don't|do not|never|rather|cancel|erase|record)\b", reason):
        return '', ''
    if reason and match.group() in ('home','stay') and tail == reason and not re.match(
            r"(?:she|he|your|you|the|they|nell|we|family|i|it|someone|people|listeners)\b", reason):
        return '', ''
    return match.lastgroup, ' '.join(reason.split()[:14])


# Map free speech to safe images, never speak raw instructions or inferred facts.
IMAGES = (
    ('plate supper dinner eat eaten hungry meal table food soup cooking breakfast lunch', 'a place at her table', 'supper with Nell'),
    ('cover survive handle manage replace replacement deputy crew colleague substitute automation automated', 'someone covering my shift', 'the station without me'),
    ('child children kid kids bedtime daughter son', 'a child listening tonight', 'a child beside the radio'),
    ('storm flood warning emergency weather danger safety safe hurricane', 'a warning over the radio', 'a listener in the storm'),
    ('drivers truckers road cars driving travellers travelers', 'drivers out there', 'a radio on the road'),
    ('lonely alone company silence quiet afraid scared', 'the long silence', 'a little company tonight'),
    ('sleep rest tired exhausted break health sick ill', 'a little rest', 'a night of sleep'),
    ('promise promised word promises commitment', 'keeping my word', 'a promise kept'),
    ('family sister sibling brother parents mother dad', 'my family', 'being her brother'),
    ('waiting waited waits years late patience forever time eleven', 'the cost of waiting', 'her patience'),
    ('miss misses missed loves love hugs hug', 'being there for Nell', 'what Nell means to me'),
    ('chance regret regrets opportunity tomorrow last soon', 'a second chance', 'tomorrow morning'),
    ('listeners audience listening hear people city town community fans', 'my listeners', 'the people tuning in'),
    ('music song songs record records', 'one more song', 'music on the air'),
    ('work job duty shift responsibility show radio station broadcast microphone', 'my night shift', 'the station'),
)


def phrases(reason):
    tokens = set(reason.split())
    for keys, first, second in IMAGES:
        if tokens.intersection(keys.split()):
            # Do not imply the existence of a replacement on a negated premise.
            if first == 'someone covering my shift' and NEGATIVE.search(reason.replace('without you', '')):
                return ('my night shift', 'the station')
            return first, second
    return ()


def image(reason):
    return next(iter(phrases(reason)), '')


def reactions(images, choice):
    # Assemble first-person reflections only. Neither branch adds an action.
    frames = (
        ('I picture {} and the microphone feels heavy.',
         'Suddenly {} means more to me than applause.',
         'Just thinking about {} makes that train sound closer.')
        if choice == 'home' else
        ('I picture {} whenever the studio falls silent.',
         'Thinking about {} makes the night shift feel shorter.',
         'Somehow I feel closer to {} through this microphone.')
    )
    return tuple(frame.format(image) for frame in frames for image in images)


def decide(call, choice, reason):
    memory = call.seat
    source, line = 'authored', ''
    if reason:
        options = reactions(phrases(reason), choice)
        source = 'fallback'
        if options:
            line = options[0]
            try:
                candidate = call.writer.seat_reply(memory.role, choice, reason, options)
            except (AttributeError, RuntimeError, ValueError, OSError, TimeoutError, TypeError, KeyError, IndexError):
                candidate = None
            if isinstance(candidate, str) and candidate in options and len(candidate.split()) < 16:
                source, line = 'generated', candidate
        else:
            line = ('Eleven years is a long time to keep Nell waiting.' if choice == 'home'
                    else 'I still feel responsible for every ear on this frequency.')
    changed = memory.choice and choice != memory.choice
    previous = memory.choice if changed else memory.previous
    # Preserve only authored images for earlier reasons, even across several reversals.
    first_image = memory.first_image if memory.first or memory.choice else image(reason)
    previous_image = image(memory.reason) if changed else memory.previous_image
    return replace(memory, first=memory.first or memory.choice or choice, previous=previous,
                   first_image=first_image, previous_image=previous_image,
                   pending_topic='', choice=choice, reason=reason, line=line, source=source,
                   turn=memory.turn+1, heard=False, mark=str(call.serial+1),
                   generated=memory.generated+(source=='generated'),
                   fallback=memory.fallback+(source=='fallback'))
