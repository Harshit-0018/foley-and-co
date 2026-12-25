"""Editing rules for radio dialogue and a small, explicitly authored understudy."""
import re


class StudioScene(tuple):
    """Distinguish an authored adaptation from free model prose across replay and undo."""


# Only approved noun phrases are voiced in a scripted adaptation.
PROPS = {
    'penguin':'a confused penguin', 'umbrella':'a red umbrella',
    'violin':'a missing violin', 'key':'a singing key', 'clock':'a stolen clock',
    'bell':'a silver bell', 'owl':'a sleepy owl', 'cat':'a black cat',
    'dragon':'a tiny dragon', 'cup':'a metal cup', 'letter':'a sealed letter',
    'robot':'a rusty robot', 'hat':'a top hat', 'train':'a toy train',
}


def subject(note):
    text=re.sub(r'^(?:felix )?(?:make it about|rewrite|change the story|instead|wait)\s+', '', note.lower().strip(' .?!'))
    return text or 'a stolen clock'


def studio_scene(genre,signal,note):
    phrase=subject(note)
    # A failed or unavailable model can only select vetted radio lines.
    locations = [
        (r'\b(submarine|sonar|seabed|ocean)\b', 'Our submarine settles on the seabed. We switch on sonar.',
         'A whale answers with the voice of our captain.'),
        (r'\b(train|railway|station)\b', 'The midnight train stops at an invisible station.',
         'A ticket slides under the door. It is stamped tomorrow.'),
        (r'\b(forest|woods|jungle)\b', 'A tiny door opens in the oldest tree.',
         'A sleepy fox asks if we brought the morning paper.'),
    ]
    for pattern, opening, reveal in locations:
        if re.search(pattern, phrase):
            reaction = 'That last beat was the password.' if 'pause' in signal.lower() else 'That was the signal.'
            return StudioScene((opening, reaction, reveal))
    prop=next((value for noun,value in PROPS.items()
               if phrase in (noun,'a '+noun,'an '+noun,value)),None)
    if not prop:
        return None
    beat=signal.split('.')[0]
    # All sound descriptions originate in the director, never the transcript.
    if not re.fullmatch(r'[A-Za-z ,!]+',beat):
        return None
    beat=beat.rstrip('!')+'. '
    plans={
        'mystery': (f'Midnight. The only clue was a photograph of {prop}.',
                    'The sound came from the photograph.',
                    'I turned it over. On the back, I was knocking to get out.'),
        'comedy': (f'The mayor offered a reward for the missing eggs. First prize was {prop}.',
                   'A hen stepped up to the microphone.',
                   'She handed back the eggs. She wanted second prize.'),
        'fantasy': (f'The dragon wished for {prop}. His teacup began to shake.',
                    'A tiny knight lifted the lid.',
                    'He handed the dragon a receipt. Delivery would take a hundred years.'),
        'western': (f'High noon. The last passenger on the train was {prop}.',
                    'The empty ticket booth sprang open.',
                    'A ghost punched my ticket. I had a seat on the train I missed as a boy.'),
        'space': (f'The parcel from the moon held {prop} and a small blue button.',
                  'I pressed the button. Earth went dark.',
                  'I pressed it again. Every light came back except the one in my kitchen.'),
    }
    setup,response,reveal=plans[genre]
    return StudioScene((setup,beat+response,reveal))


def fits(lines,note,signal=''):
    """Reject copied instructions, unrelated subjects, repeated filler and broken beats."""
    text=' '.join(lines).lower()
    if re.search(r'\b(?:dark light|beats away|full of secrets|secret lock|in the final sentence|specific problem|someone hears|what made the noise|'
                 r'the subject|simple verbs|main character|the source of the sound was the sound|'
                 r'write a|stage direction|three sentence|the story|the reader|in conclusion)\b',text):
        return False
    if any(len(line.split())>18 or '...' in line or re.search(r'\b([a-z]+)\s+\1\b',line.lower())
           for line in lines):
        return False
    words=set(re.findall('[a-z]+',text))
    request=subject(note)
    terms=re.findall('[a-z]+',request)
    if note.strip() and terms and len(terms)<=4 and terms[-1] not in words:
        return False
    if signal and 'beats' in signal.lower():
        count=signal.split()[0].lower()
        if count!='so' and count not in words:
            return False
        if any(number!=count for number in re.findall(
                r'\b(two|three|four|five|six|seven|eight|nine|ten) (?:quick |slow )?beats?\b',text)):
            return False
        if not words.intersection({'knock','knocks','knocked','beat','beats','noise','sound',
                                   'heard','tapped','tap','taps','rang','ring','echo','echoed'}):
            return False
    return True

