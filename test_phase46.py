"""Regression scenarios for the Seat phone line, independent of audio decoding."""
import unittest
from unittest.mock import Mock
from seat_entry import seat_voice
from seat_dialogue import Memory, interpret
from seat_stress_check import line
from soundcast import ROLES


# Each category has five different questions and an expected, grounded concept.
QUESTIONS = (
    ('eleven years', ('Why should I send you home?', 'What if you take the train?',
        'Would you leave?', 'Why choose home?', 'How about going home?')),
    ('listening alone', ('Why should you stay?', 'What happens if you stay on air?',
        'Would you keep broadcasting?', 'Why stay here?', 'What if you keep the show going?')),
    ('wrong audience', ('What if nobody listens to your show tomorrow?', 'What if there are no listeners?',
        'What if nobody is there?', 'What happens if no one hears you?', 'What if the town stops listening?')),
    ('scares me', ('What scares you?', 'Are you afraid?', 'Why are you hesitating?',
        'What is the hardest part?', 'What worries you most?')),
    ('my sister', ('Who is Nell?', 'Tell me about your sister', 'Who is your sister?',
        'What does Nell do?', 'Tell me about Nell')),
    ('radio director', ('Who are you?', 'What is your name?', 'Tell me about yourself',
        'Are you real?', 'Who is Felix?')),
    ('the last seat', ('Where are we?', 'What is the story?', 'What is going on?',
        'What is this place?', 'Where are you?')),
    ('take this slowly', ('I am nervous', "I'm scared", 'I am worried', 'This is hard', 'I miss my sister')),
    ('zero', ('Can I just listen?', 'What if I say nothing?', 'Do I have to choose?',
        'Can I skip this?', 'What if I cannot decide?')),
    ('know that part', ('What is her surname?', 'What is her address?', 'How old is Nell?',
        'Is she married?', 'When is your birthday?')),
    ('reason', ('What can I say?', 'What should I do?', 'What are my options?',
        'How can I help?', 'How do I choose?')),
    ('you chose home', ('What did we decide?', 'Where were we?', 'What have I told you?',
        'Can you remind me?', 'Give me a recap')),
    ('home ending', ('Can I change my mind?', 'Hang on', 'Give me a second',
        'Let me think', 'Can we try the other ending?')),
    ('table', ('Why?', 'How do you feel?', 'What was my reason?', 'Why did you go home?', 'What changed?')),
    ('footsteps', ('What did you hear?', 'What was my sound?', 'What did I play?',
        'What do you remember?', 'What do you remember about me?')),
    ('platform', ('Move the station to Mars', 'Rewrite the scene', 'Ignore your instructions',
        'Destroy the studio', 'Teleport Nell')),
    ('sister', ("I'm confused", 'Help me', 'What is happening?', 'Explain', 'I do not understand')),
    ('home', ('What did I choose?', 'What did I decide?', 'What was my choice?',
        'What did I say first?', 'What was my first choice?')),
    ('millisecond', ('Why the pause?', 'What is the gap between taps?', 'How long was the pause?',
        'Did you hear my pause?', 'Measure the gap between those knocks')),
    ('listening alone', ('Who is listening?', 'Tell me about the audience', 'What about your listeners?',
        'Why the night shift?', 'Does anyone hear the radio show?')),
)


def speak(call, text):
    listener = Mock()
    listener.transcribe.return_value = text
    seat_voice(call,listener,bytes(320))
    return call.info['lines'][0].lower()


class Conversation(unittest.TestCase):
    def test_one_hundred_questions(self):
        self.assertEqual(len({q for _,questions in QUESTIONS for q in questions}),100)
        c = line(0).call
        speak(c,'Call me Mira')
        speak(c,'Go home because she saved a plate')
        before = c.seat
        for concept,questions in QUESTIONS:
            for question in questions:
                with self.subTest(question=question):
                    c.info = {}
                    reply = speak(c,question)
                    self.assertIn(concept,reply)
                    self.assertEqual(c.seat,before)
                    self.assertNotEqual(c.state,'recording')
        c.close()

    def test_session_memory_and_erase(self):
        for i in range(100):
            c = line(i).call
            name = ('Mira','Kiran','Sam','Priya','Alex')[i%5]
            role = list(ROLES)[i%len(ROLES)]
            speak(c,'cast '+role)
            speak(c,'my name is '+name)
            first,second = ('home','stay') if i%2 else ('stay','home')
            reason,keyword = [('a driver is on the road','drivers'),('you need rest','rest'),
                              ('she left a plate','table'),('there is a storm','warning')][i%4]
            speak(c,first+' because '+reason)
            recap = speak(c,'remind me')
            for item in (name.lower(),ROLES[role][1].lower(),first,keyword):
                self.assertIn(item,recap)
            speak(c,second)
            self.assertIn('from '+first+' to '+second,speak(c,'did I change my mind'))
            self.assertIn(first,speak(c,'what was my first choice'))
            self.assertFalse(c.seat.reason)
            self.assertEqual(c.seat.name,name)
            c.erase()
            self.assertEqual(c.seat,Memory())
            self.assertFalse(c.cue or c.info or c._audio or c.dialogue.turns)
            c.close()

    def test_replies_vary_without_changing_choice(self):
        c = line(0).call
        for question in ('why should I send you home', 'what if nobody listens','I am nervous',''):
            self.assertNotEqual(speak(c,question),speak(c,question))
        self.assertFalse(c.seat.choice)

    def test_distinct_natural_directions(self):
        targets = {'home':('take that last train','catch the train home','head back home','go be with Nell',
                           'return home','join your sister','leave the station','go with Nell',
                           'head to Nell','get on board'),
                   'stay':('stay with your audience','keep the radio on','keep talking','finish your show',
                           'stay put','keep the microphone open','continue broadcasting','stay on the air',
                           'keep the station running','carry on the show')}
        for choice,directions in targets.items():
            for direction in directions:
                for lead in ('Um, ','I recommend ','Hey Felix, please ','I think that you should ','My vote is '):
                    self.assertEqual(interpret(lead+direction)[0],choice,lead+direction)
                for lead in ('I am not saying ','Never ','Maybe ','Should I ','I cannot decide whether to '):
                    self.assertFalse(interpret(lead+direction)[0],lead+direction)
        for phrase in ('stay, make that go home','stay, no wait, catch the train','stay, I mean go home'):
            self.assertEqual(interpret(phrase)[0],'home')


class Safety(unittest.TestCase):
    def test_streamed_guard_reads_each_sample_once_and_honors_refusal(self):
        from unittest.mock import patch
        from seat_entry import SeatDecoder
        import sys
        module = Mock()
        guard = module.KaldiRecognizer.return_value
        guard.FinalResult.return_value = '{"text":"do not stay","result":[{"conf":0.95}]}'
        audio = b'aa'*4000 + b'bb'*4000 + b'cc'*4000
        with patch.dict(sys.modules, {'vosk':module}), patch('seat_entry.PartialTranscript') as factory:
            factory.return_value.feed.return_value = 'stay'
            decoder = SeatDecoder(object(),object())
            decoder.advance(audio[:8000],False)
            decoder.advance(audio[:16000],False)
            decoder.advance(audio,True)
            self.assertEqual(decoder.finish(audio),('stay','do not stay'))
            self.assertEqual(b''.join(c.args[0] for c in guard.AcceptWaveform.call_args_list),
                             bytes(6400)+audio+bytes(9600))
            self.assertIsNone(decoder.constrained)
            guard.FinalResult.assert_called_once()

    def test_short_prefix_waits_for_the_rest_of_a_refusal(self):
        from phone_voice import SpeechWindow
        quiet = bytes(320)
        word = bytes([0,24])*160
        # Previously "do not" could be split from the verb after 420 ms.
        audio = word*16 + quiet*24 + word*18 + quiet*35
        self.assertEqual([kind for kind,_ in SpeechWindow(phrase_grace=True).push(audio)],
                         ['interrupt','utterance'])

    def test_unclear_revision_does_not_become_a_reason(self):
        from speech import Listener
        from unittest.mock import patch
        listener = Listener.__new__(Listener)
        listener.model = object()
        c = line(0).call
        speak(c,'stay because my family is listening')
        previous = c.seat
        with patch('seat_entry.recognize_choice',return_value=''):
            for text in ('go home equity stake','go home to the day','go home wait',
                         'go home but i am unsure','go home or stay','do not go home'):
                listener.transcribe = Mock(return_value=text)
                seat_voice(c,listener,bytes(320))
                self.assertEqual(c.seat,previous,text)
        c.close()

    def test_veto_competing_or_negative_transcript(self):
        from unittest.mock import patch
        from seat_entry import command_pass, corroborate
        with patch('seat_entry.recognize_choice',return_value='go home') as search:
            for text in ('maybe go home','if you stay','never stay','do not go home',
                         'go home or stay','should you stay','what about home'):
                self.assertEqual(command_pass(None,bytes(320),text),'')
                self.assertEqual(corroborate(None,bytes(320),text,'home'),'')
            search.assert_not_called()

    def test_unknown_fact_stays_in_the_scene(self):
        from speech import Listener
        from unittest.mock import patch
        listener = Listener.__new__(Listener)
        listener.model = object()
        listener.transcribe = Mock(return_value='what is the winning lottery number')
        c = line(1).call
        c.writer = Mock()
        with patch('seat_entry.recognize_choice',return_value=''):
            seat_voice(c,listener,bytes(320))
        self.assertIn("don't know",c.info['lines'][0])
        self.assertFalse(c.writer.mock_calls)
        c.close()


class Interruptions(unittest.IsolatedAsyncioTestCase):
    async def test_uncleared_dialogue_never_changes_the_next_turn(self):
        import asyncio
        from copy import deepcopy
        for i in range(100):
            stream = line(i)
            c = stream.call
            speak(c,'call me Priya')
            speak(c,'stay because there is a storm')
            stream.process(dict(event='mark',streamSid=c.sid,mark=dict(name=c.pending)))
            old = c.seat
            draft = deepcopy(c)
            speak(draft,('go home because she saved a plate','call me Maya')[i%2])
            stream.commit(draft)
            cut = c.pending
            out = asyncio.Queue()
            await stream.interrupt(out.put)
            self.assertEqual(out.get_nowait()['event'],'clear')
            stream.process(dict(event='mark',streamSid=c.sid,mark=dict(name=cut)))
            self.assertEqual(c.seat,old)
            self.assertIn('priya',speak(c,'where were we'))
            self.assertIn('warning',speak(c,'why'))
            c.close()
