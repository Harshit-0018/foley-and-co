"""Per-rehearsal dialogue. A model response is speech, never an action."""
from collections import deque
import re

from local_ai import clean

RETRY = 'I lost the thread there. What should the audience hear next?'
SILENCE = 'I missed that. Try speaking again, or type a question.'


class Dialogue:
    def __init__(self):
        self.turns = deque(maxlen=5)

    def reply(self, writer, text, context):
        if not isinstance(text, str) or len(text) > 240:
            raise ValueError('Invalid dialogue')
        text = ' '.join(text.split())
        if not text:
            return SILENCE, False
        # The prompt gets only a short, local transcript. No audio or commands.
        prompt = re.sub(r'[<>|]', ' ', text)
        answer = None
        if writer:
            try:
                raw = writer.chat(context, tuple(self.turns), prompt)
                answer = clean(raw) if isinstance(raw, str) else None
            except (ValueError, RuntimeError, TypeError, KeyError, IndexError, OSError):
                pass
        if answer:
            self.turns.append((prompt,answer))
        return answer or RETRY, bool(answer)
