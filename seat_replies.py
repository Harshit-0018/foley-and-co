"""Grounded replies for The Last Seat. Questions never choose a branch."""
import re


HOME_CASE = (
    "Nell saved me a seat for eleven years. I think she deserves an answer in person.",
    "I've said goodnight to Nell through a microphone for eleven years. I'd like to say it beside her.",
)
AIR_CASE = (
    "Someone out there might be listening alone. I know what that silence feels like.",
    "I keep thinking about the listener who needs another voice tonight.",
)
EMPTY_AIR = (
    "Then maybe I've spent eleven years worrying about the wrong audience.",
    "If the radio goes quiet, I still owe Nell an answer.",
)
DOUBT = (
    "I can fill dead air for hours. Saying goodbye to Nell is the part that scares me.",
    "What scares me is hearing the train leave while I'm still deciding.",
)
REPAIR = (
    "I lost a few words. Say please go home or stay on air.",
    "Five takes me home. Six keeps me on air. You can also say please go home or stay on air.",
)
BOUNDARY = (
    "I don't know that part of the story. I can tell you why Nell saved the seat.",
    "I only know this platform and the radio booth. Ask me about the train.",
)
# Only public lines can be shared across sessions.
PUBLIC = (HOME_CASE[0], AIR_CASE[0], EMPTY_AIR[0], *REPAIR, *BOUNDARY)


def vary(call, options):
    """Use only the last response on this call. No new transcript history."""
    return options[1] if call.info.get('lines') == [options[0]] else options[0]


def answer(call, words, role):
    state = call.seat
    if words in ('do you remember why', 'why did i pick that', 'what was my reasoning'):
        return state.line if state.reason and state.line else 'I have no reason from you yet.'
    if words in ('what if i pick the other one', 'what about the other ending',
                 'what would happen instead', 'what about the other choice'):
        if not state.choice:
            return 'Home puts me beside Nell. Staying keeps my voice on the radio.'
        return vary(call, AIR_CASE if state.choice == 'home' else HOME_CASE)
    if words in ('what happened before', 'what did i choose before', 'what was my first choice',
                 'what did i say first', 'did i change my mind', 'what was my previous choice'):
        if not state.choice:
            return 'You have not chosen an ending yet.'
        if words in ('what was my first choice','what did i say first'):
            return 'Your first choice was '+(state.first or state.choice)+'.'
        if state.previous:
            return f'You changed from {state.previous} to {state.choice}.'
        return 'So far you chose '+state.choice+'.'
    if words in ('remind me','where were we','what did we decide','what do you remember about me',
                 'what have i told you','recap','give me a recap','can you remind me'):
        name = state.name+', ' if state.name else ''
        owner = 'your sound' if call.source == 'mic' else 'my studio knocks'
        decision = 'You chose '+state.choice+'.' if state.choice else 'Home or stay?'
        return (name+owner+' became '+role+'. '+decision+' '+state.line).strip()
    if words in ('what happens if i change my mind', 'let me rephrase', 'i take that back', 'change my mind','i changed my mind','wait','hold on','hang on','one second',
                 'scratch that','let me think','give me a second','can i change my mind',
                 'can i try again','can we change the ending','can we try the other ending'):
        return ('I still have your '+state.choice+' ending. Say home or stay to change it.'
                if state.choice else 'Take your time. The microphone is still warm.')
    if words in ('what if i do nothing','what if i say nothing','do i have to choose',
                 'can i skip this','can i just listen','what if i cannot decide'):
        return 'I can wait. Press three to hear this take again, or zero to erase it.'
    if words in ("i'm torn", 'i am torn', 'i need a minute', 'i am nervous','i am scared','i am worried','i feel nervous',"i'm nervous",
                 "i'm scared",'i feel lost','this is hard','i miss my sister','i feel lonely'):
        return vary(call, ("I'm here. We can take this slowly. Tell me when you're ready.",
                           "We have time. I'll keep you company while you think."))
    if not re.match(r"^(?:why|what|how|where|who|when|is|are|can|could|would|do|does|did|will|should|tell me|explain)\b", words):
        return None
    if re.search(r"\b(nobody|no one|no listeners|empty air|stops listening|nobody's)\b", words):
        return vary(call, EMPTY_AIR)
    if re.search(r"\b(scared|scares|fear|frightened|afraid|worries|worried|hardest|hesitating)\b", words):
        return vary(call, DOUBT)
    if re.search(r"\b(die|died|dead|death|age|old is|married|birthday|surname|address|password|secret key|phone number)\b",words):
        return vary(call, BOUNDARY)
    if re.match(r'^(?:why (?:should|would|go|stay|take|keep|choose|send)|what if|what happens|would |could |how about|can you explain|tell me why)',words):
        home = re.search(r'\b(home|train|leave|join nell|go with nell)\b', words)
        stay = re.search(r'\b(stay|air|broadcasting|keep the station|keep the show)\b', words)
        if home and stay:
            return 'Home puts me beside Nell. Staying keeps my voice on the radio. Which do you want?'
        if home or stay:
            return vary(call, HOME_CASE if home else AIR_CASE)
    if re.search(r'\b(listeners|audience|listening|radio show|night shift|broadcast)\b', words):
        return vary(call, AIR_CASE)
    if re.search(r'\b(why.*(?:seat|nell|sister|train)|what.*(?:seat mean|nell want)|where.*train)\b', words):
        return vary(call, HOME_CASE)
    if words in ('who are you','who is felix','what is your name','tell me about yourself','are you real','are you human','are you an ai'):
        return "I'm Felix, your AI radio director. Nell is my sister."
    if re.search(r'\b(?:who|what|tell me about)\b.*\b(nell|your sister)\b', words):
        return 'Nell is my sister. She saved me a seat every night for eleven years.'
    if re.search(r"\b(what should i do|how can i help|what are my options|how do i choose|how do i play|what can i say)\b",words):
        return 'Say home for the train or stay for the radio. You can give me a reason too.'
    if re.search(r'\b(?:where are we|where are you|what is this place|what is the story|what is going on)\b',words):
        return 'The Last Seat. I am at the station with a train to catch and a radio show to finish.'
    return None
