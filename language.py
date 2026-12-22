"""Small offline nearest-neighbor classifier for creative choices only."""
import math
import re
from collections import Counter
from functools import lru_cache

EXAMPLES = {
    'mystery': ('ghost story', 'haunted house', 'solving a crime', 'suspense thriller',
                'a scary tale', 'creepy', 'chilling secrets', 'frightening'),
    'comedy': ('tell a joke', 'hilarious', 'silly', 'ridiculous', 'make me chuckle',
               'something amusing', 'lighthearted', 'slapstick'),
    'western': ('wild west', 'desert railway', 'high noon', 'a dusty saloon',
                'outlaw', 'a sheriff', 'a gunslinger', 'frontier town'),
    'fantasy': ('enchanted castle', 'fairy tale', 'wizards', 'sorcery', 'magical kingdom',
                'a spell', 'medieval knights', 'a mythical creature'),
    'space': ('another planet', 'the stars', 'astronaut', 'alien', 'galaxy',
              'outer orbit', 'interstellar', 'a spaceship', 'mars'),
}


def features(text):
    # Character trigrams capture inflections and minor transcription differences.
    return Counter(word[i:i+3] for token in re.findall('[a-z]+', text.lower())
                   if len(token) >= 4 and token not in ('make','tell','something','another')
                   for word in ['^'+token+'$'] for i in range(len(token)))


def norm(v):
    return math.sqrt(sum(n*n for n in v.values())) or 1


@lru_cache(maxsize=1)
def fit():
    docs = [(label,features(phrase)) for label,phrases in EXAMPLES.items() for phrase in phrases]
    df = Counter(k for _,v in docs for k in v)
    weights = {k:1+math.log((len(docs)+1)/(n+1)) for k,n in df.items()}
    return weights, [(label,unit(v,weights)) for label,v in docs]


def unit(v, weights):
    weighted = {k:n*weights.get(k,3) for k,n in v.items()}
    scale = norm(weighted)
    return {k:n/scale for k,n in weighted.items()}


def infer(text):
    weights, docs = fit()
    scores = {}
    # Compare short windows so conversational filler doesn't dominate similarity.
    tokens = re.findall('[a-z]+',text.lower())
    for i in range(len(tokens)):
        for width in (1,2,3):
            query = unit(features(' '.join(tokens[i:i+width])), weights)
            if not query:
                continue
            for label, vector in docs:
                score = sum(v*query.get(k,0) for k,v in vector.items())
                scores[label] = max(scores.get(label,0),score)
    ranked = sorted(scores, key=scores.get, reverse=True)
    if ranked and scores[ranked[0]] >= .68 and scores[ranked[0]]-scores[ranked[1]] >= .12:
        return ranked[0]
    return None
