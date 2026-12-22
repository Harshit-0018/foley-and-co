"""Original microplays and a bounded, offline director. Never speak raw input."""
from dataclasses import dataclass
import re
from language import infer


@dataclass(frozen=True)
class Script:
    title: str
    opening: str
    endings: tuple[str, str]
    # A single impact, several short impacts, or a longer sound.
    reactions: tuple[str, str, str]


PLAYS = {
    'mystery': Script(
        'The Midnight Piano',
        'Midnight. The piano was locked. Then something inside it made a sound.',
        ('I turned the key. On the strings lay a tiny invitation to my own funeral.',
         'I answered in the same rhythm. Upstairs, a second piano answered me.'),
        ('One signal. Just like the inspector promised.', 'A code. I wrote down the rhythm.',
         'A secret, scraping its way out.')),
    'comedy': Script(
        'The Great Egg Heist',
        'The mayor demanded to see the stolen eggs. From the chicken coop came a reply.',
        ('A hen handed him a receipt. He had eaten the evidence for breakfast.',
         'The eggs walked out in tiny hats. They were on strike.'),
        ('One objection from the back row.', 'The jury of hens voted unanimously.',
         'The whole coop erupted in protest.')),
    'fantasy': Script(
        'A Knight in a Teacup',
        'At dawn a dragon put the kettle on. Listen. Something stirred in the teacup.',
        ('Out climbed a knight, demanding a rematch. The dragon offered him a biscuit.',
         'The tea turned into an ocean. A tiny ship sailed straight for the sugar.'),
        ('A very small challenge.', 'A marching band, no bigger than a spoon.',
         'The sound of a spell coming loose.')),
    'western': Script(
        'High Noon Express',
        'The last train left town ten years ago. At noon, the empty tracks began to sing.',
        ('The conductor stepped out of the dust. He was ten years late, to the minute.',
         'The tracks curled into a lasso and caught the setting sun. We had another hour.'),
        ('One ticket punched.', 'Hooves, gaining on the train.',
         'The whole desert seemed to be moving.')),
    'space': Script(
        'The Moon Has Mail',
        'A parcel arrived from the far side of the moon. Before I could open it, I heard this.',
        ('Inside was the missing half of the moon. The postage was astronomical.',
         'The box unfolded into a staircase. At the top, Earth was waiting for delivery.'),
        ('One small sound for a parcel.', 'A countdown, in a language made of beats.',
         'The soft roar of a pocket sized galaxy.')),
}

GENRES = {'4': 'mystery', '5': 'comedy', '6': 'fantasy', '7': 'western', '8': 'space'}
EFFECTS = ('natural', 'echo', 'reverse', 'low')
WELCOME = 'Felix here. The sound crew missed the train. Give me a sound, or borrow my three knocks.'
RETRY = 'I missed that cue. Leave a little silence, then make a sound. Or borrow mine.'
HELP = 'Try comedy with an echo. Say undo to go back, or replay to hear it again.'
EMPTY = 'The tape is empty. Choose studio knocks or record a cue first.'
UNKNOWN = 'You lost me there, partner. Try comedy, mystery, or a new ending.'
INTRO = 'I am Felix, director of this little radio theatre. You make the noises. I make the trouble.'


def directions(text):
    """Resolve one turn. Only explicit instructions can clear a take."""
    if not isinstance(text, str) or len(text) > 160:
        raise ValueError('Invalid direction')
    phrase = ' '.join(re.findall('[a-z]+', text.lower()))
    words = set(phrase.split())
    if words & {'not', 'don', 'never', 'dont', 'cannot'}:
        return ['help']
    if '?' not in text and re.fullmatch(
        r'(?:felix )?(?:please )?(?:erase|clear|forget|delete|reset)'
        r'(?: (?:the |my |this )?(?:take|cue|recording|it|this|everything|session))?(?: please)?',
        phrase
    ):
        return ['erase']
    if words & {'stop', 'pause', 'cut', 'cancel'}:
        return ['stop']
    if words & {'remember', 'status', 'current'}:
        return ['memory']
    if words & {'help', 'instructions'}:
        return ['help']
    if words & {'undo', 'revert'}:
        return ['undo']
    if words & {'no', 'without', 'remove'} and not words & set(EFFECTS):
        return ['help']
    choices = []
    if words & {'borrow', 'stock', 'sample', 'demo'}:
        choices.append('stock')
    genres = {'comedy': {'comedy','funny','funnier','laugh'},
              'mystery': {'detective','mystery','spooky'},
              'fantasy': {'magic','fantasy','dragon'},
              'western': {'cowboy','western','train'},
              'space': {'sci','space','moon'}}
    genre = next((k for k,v in genres.items() if words & v), None) or infer(phrase)
    if genre:
        choices.append(genre)
    treatments = {'natural': {'dry','natural','original','clean','no','without','remove'},
                  'reverse': {'reverse','backwards','reversed'},
                  'low': {'low','deep','deeper','slow'},
                  'echo': {'echo','cave'}}
    effect = next((k for k,v in treatments.items() if words & v), None)
    if effect:
        choices.append(effect)
    if words & {'ending','twist','alternate'}:
        choices.append('ending')
    if choices:
        return choices
    if words & {'who','hello','hi'}:
        return ['intro']
    if words & {'again','repeat','play','replay'}:
        return ['replay']
    return ['unknown']


def intent(text):
    return directions(text)[0]


@dataclass
class Director:
    genre: str = 'mystery'
    effect: str = 'natural'
    ending: int = 0
    takes: int = 0
    misses: int = 0

    def direct(self, command):
        if command in PLAYS:
            self.genre = command
        elif command in EFFECTS:
            self.effect = command
        elif command == 'ending':
            self.ending ^= 1

    def lines(self, shape):
        play = PLAYS[self.genre]
        index = ('single', 'rhythm', 'sustained').index(shape)
        return play.opening, play.reactions[index], play.endings[self.ending]

    def reply(self, command, loaded):
        if command == 'memory':
            if not loaded:
                return EMPTY
            return f'We are staging {PLAYS[self.genre].title}. The effect is {self.effect}.'
        if command == 'retry':
            self.misses += 1
            return RETRY if self.misses == 1 else 'Still too quiet. Try a sharp clap near the microphone, or use my studio knocks.'
        return {'help': HELP, 'unknown': UNKNOWN, 'intro': INTRO}.get(command, EMPTY)
