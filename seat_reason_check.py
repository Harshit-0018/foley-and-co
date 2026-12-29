"""Reproducible local Qwen check with synthetic prompts. No microphone or carrier."""
from time import monotonic
from local_ai import Writer
from soundcast import SCORE, seat_turn
from studio import Call
from test_studio import start

# Expected semantic anchors are independent of the writer's grammar.
CASES = (
    ('she kept a plate warm for you', 'table supper'),
    ('the station can survive without you', 'covering without'),
    ('you owe your family a visit', 'family brother'),
    ('eleven years is far too long', 'patience waiting'),
    ('you need some sleep', 'rest sleep'),
    ('you promised to be there', 'word promise'),
    ('tomorrow may be too late', 'chance tomorrow waiting patience'),
    ('your sister is missing you', 'family brother'),
    ('she must be lonely by now', 'silence company'),
    ('dinner will get cold', 'table supper'),
    ('the whole town is tuned in', 'listeners people'),
    ('drivers depend on your voice', 'road drivers'),
    ('there is a storm approaching', 'warning storm'),
    ('those kids need a bedtime story', 'children child'),
    ('you still have a job to finish', 'shift station'),
    ('you promised us one more hour', 'word promise'),
    ('music gets us through the night', 'song music'),
    ('we need the weather report', 'warning storm'),
    ('your audience is counting on you', 'listeners people'),
    ('no one should feel alone tonight', 'silence company'),
)


def check():
    writer = Writer()
    call = Call(lambda _: bytes(320), writer=writer)
    start(call)
    seat_turn(call, 'cast bell')
    grounded = generated = 0
    lines = []
    for index, (reason, expected) in enumerate(CASES):
        choice = 'home' if index < 10 else 'stay'
        # Keep individual trials independent, even after a timed-out worker.
        if not writer.lock.acquire(timeout=15):
            raise TimeoutError('The previous generation worker is still busy')
        writer.lock.release()
        then = monotonic()
        seat_turn(call, choice+' because '+reason)
        state = call.seat
        assert state.turn == index+1 and call.custom[-1] == SCORE[choice]
        assert state.role == 'bell' and len(state.line.split()) < 16
        good = any(word in state.line.lower() for word in expected.split())
        grounded += good
        generated += good and state.source == 'generated'
        lines.append(state.line)
        print(index+1, state.source, round(monotonic()-then, 3), good, state.line, flush=True)
    assert lines[0] != lines[1]
    print('Grounded', grounded, 'grounded model completions', generated, 'fallback', state.fallback)
    assert generated >= 16 and state.generated+state.fallback == len(CASES)
    call.close()


if __name__ == '__main__':
    check()
