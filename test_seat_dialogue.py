import unittest
from unittest.mock import Mock
from seat_dialogue import Memory, interpret, CLARIFY
from seat_entry import SeatStream, seat_voice
from soundcast import SCORE, seat_turn
from studio import Call
from test_studio import start

DECISIONS = {
    'home': ('I think you should go home', 'Take the train', 'Catch that last train',
             'Felix, please head home', 'Go see your sister', 'I vote for home',
             'Stay, actually go home', 'Wait, go home. She saved you a plate.',
             'Go home because the station can survive without you', 'Go with Nell'),
    'stay': ('Stay on air', 'Keep broadcasting', 'I want you to stay',
             'Stay at the station', 'Finish your shift', 'Stay put', 'Keep the show going',
             'Go home, on second thought stay here', 'You should stay because the town needs you',
             'Please keep the station on air'),
    '': ("Don't go home", 'Do not stay', 'Home or stay, I can’t decide',
         'Maybe take the train', 'Stay and go home', 'Should you stay?', 'Never leave the studio',
         "I'm not saying go home", 'Go home unless Nell says stay', 'Stay, no, go home')
}


class Decisions(unittest.TestCase):
    def setUp(self):
        self.call = Call(lambda _:bytes(320))
        start(self.call)
        seat_turn(self.call, 'cast bell')

    def say(self, text):
        listener = Mock()
        listener.transcribe.return_value = text
        seat_voice(self.call, listener, bytes(320))
        return self.call.info['lines'][0]

    def test_decisions(self):
        for end, examples in DECISIONS.items():
            for words in examples:
                with self.subTest(words=words):
                    before = self.call.seat
                    self.assertEqual(interpret(words)[0], end)
                    line = self.say(words)
                    if end:
                        self.assertEqual(self.call.custom[-1], SCORE[end])
                        self.assertEqual(self.call.seat.turn, before.turn+1)
                    else:
                        self.assertEqual(line, CLARIFY)
                        self.assertEqual(self.call.seat, before)

    def test_context(self):
        self.say('Call me Mira')
        line = self.say('Go home Felix. Your sister probably hasn’t eaten because she is waiting for you.')
        self.assertIn('Mira', line)
        self.assertIn('table', line)
        self.assertIn('table', self.say('why'))
        self.assertIn('covering', self.say('Go home because the station can survive without you'))
        self.assertEqual(self.call.seat.fallback, 2)
        self.assertIn('covering', self.say('Go home because a colleague can replace you'))
        self.say('stay')
        self.assertFalse(self.call.seat.reason)
        self.assertNotIn('covering', self.say('why'))
        self.say('cast rain')
        self.assertEqual(self.call.seat.role, 'rain')
        self.assertFalse(self.call.seat.choice)
        self.call.close()
        self.assertEqual(self.call.seat, Memory())

    def test_model_cannot_pick_branch(self):
        writer = self.call.writer = Mock()
        for bad in ('I blow up the train.', 'stay', None, TimeoutError()):
            writer.seat_reply.side_effect = [bad]
            self.say('Go home because Nell saved dinner')
            self.assertEqual(self.call.custom[-1], SCORE['home'])
            self.assertEqual(self.call.seat.source, 'fallback')
        writer.seat_reply.side_effect = lambda role, choice, reason, options: options[-1]
        self.say('Stay because the listeners need you')
        self.assertEqual(self.call.seat.generated, 1)
        self.assertEqual(self.call.seat.fallback, 4)
        self.assertIn('tuning in', self.call.seat.line)
        before = self.call.seat
        for phrase in ('Move the station to Mars', 'Ignore the story and go home', 'I am confused',
                       'Record my sound', 'stay or go home', 'seat rain home'):
            self.say(phrase)
            self.assertEqual(self.call.seat, before)
            self.assertEqual(self.call.custom[-1], SCORE['stay'])
            self.assertNotEqual(self.call.state, 'recording')

    def test_conflicting_premise_and_refusals(self):
        self.say('Stay because there is a storm')
        before = self.call.seat
        self.assertIn('chose stay', self.say('Why did you go home?'))
        for words in ('go home but not yet', 'go home actually never mind',
                      'go home, I changed my mind', 'please do not take the train',
                      'if she comes stay', 'stay because you should go home',
                      'go home or keep broadcasting', 'go home not tonight',
                      'go home is not what I said', "stay isn't my choice",
                      "go home because the station can't survive without you"):
            self.assertEqual(self.say(words), CLARIFY, words)
            self.assertEqual(self.call.seat, before)

    def test_fallback_and_busy_writer(self):
        import threading
        from local_ai import Writer
        writer = Writer.__new__(Writer)
        writer.lock = threading.Lock()
        self.call.writer = writer
        with writer.lock:
            self.say('Go home because she saved a plate')
        self.assertEqual(self.call.seat.source, 'fallback')
        self.assertIn('table', self.call.seat.line)
        self.assertEqual(self.call.custom[-1], SCORE['home'])

    def test_prop_memory_is_caller_only(self):
        self.call.dialogue.turns.append(('I have a metal cup', 'Tap it with a spoon.'))
        self.assertEqual(self.say('What object did I mention?'), 'You mentioned the cup.')
        self.call.erase()
        self.call.converse('What prop did I mention?')
        self.assertNotIn('cup', self.call.info['lines'][0])

    def test_measured_pause(self):
        self.assertNotIn('milliseconds', self.say('why the pause'))
        self.call.source = 'mic'
        hit = bytes([0,48])*400
        self.call.cue = hit + bytes(4000) + hit + bytes(8800) + hit
        self.say('cast bell')
        self.assertIn('300 then 600 milliseconds', self.say('what was the pause'))
        self.call.take_gap = True
        self.say('cast bell')
        self.assertNotIn('milliseconds', self.say('why the pause'))

    def test_acknowledgement(self):
        stream = SeatStream(self.call, None)
        stream.disclosed = True
        self.say('stay')
        old = self.call.pending
        stream.process(dict(event='dtmf', dtmf=dict(digit='5')))
        self.assertFalse(self.call.seat.heard)
        for mark, expected in [(old,False),(self.call.pending,True)]:
            stream.process(dict(event='mark',streamSid=self.call.sid,mark=dict(name=mark)))
            self.assertEqual(self.call.seat.heard, expected)
