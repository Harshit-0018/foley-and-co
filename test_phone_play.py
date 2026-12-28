"""Phone rehearsal with decoded mu-law audio and isolated in-process calls."""
import copy
import random
import struct
import unittest
from unittest.mock import Mock
from xml.etree.ElementTree import fromstring

from fastapi.testclient import TestClient
from twilio.request_validator import RequestValidator

from phone_gateway import build_gateway
from phone_voice import respond
from phone_play import SCORE, Broadcast
from rehearsal_stream import RehearsalStream
from studio import Call, FORMAT, WINDOW
from test_rhythm_parity import take
from test_studio import start, digit, feed


class BroadcastCalls(unittest.TestCase):
    def setUp(self):
        self.c = RehearsalStream(Call(lambda _: bytes(320))).call
        start(self.c)
        self.listener = Mock()

    def test_fast_scene_and_uncertain_speech(self):
        from unittest.mock import patch
        from speech import Listener
        digit(self.c, '2')
        self.c.state = 'ready'
        listener = Mock(spec=Listener)
        listener.model = Mock()
        listener.transcribe.return_value = 'improvise a midnight train with a key'
        with patch('phone_voice.recognize_choice', side_effect=[
                'improvise a submarine rescue', '', RuntimeError('busy')]):
            respond(self.c, listener, bytes(640))
            listener.transcribe.assert_not_called()
            for _ in range(2):
                self.c.state = 'ready'
                respond(self.c, listener, bytes(640))
            self.assertEqual(listener.transcribe.call_count, 2)

    def say(self, words):
        self.listener.transcribe.return_value = words
        respond(self.c, self.listener, bytes(640))
        return ' '.join(self.c.info.get('lines',[]))

    def record(self, held=True, noise=0):
        digit(self.c, '1')
        raw = take([150,370,980 if held else 590]).ljust(WINDOW, b'\0')
        if noise:
            rng = random.Random(71)
            raw = b''.join(struct.pack('<h',x+rng.randint(-noise,noise))
                           for x, in struct.iter_unpack('<h',raw))
        feed(self.c, raw)

    def test_all_endings_and_replay(self):
        for held in (False,True):
            self.record(held, 75)
            original = self.c.cue
            self.assertEqual(self.c.rhythm, 'held' if held else 'regular')
            for branch, endings in [('lamp',['sail','shore']),('bell',['call','listen'])]:
                self.say('play the last broadcast')
                self.say(branch)
                for i,key in enumerate(endings):
                    self.say(('first one','second one')[i])
                    expected = SCORE['held'][key] if held else SCORE['acts'][key][2]
                    self.assertEqual(self.c.custom[-1],expected)
                    self.assertIn(expected,self.say('story so far'))
                    self.assertIn(expected,self.say('replay'))
                    self.assertEqual(self.c.cue,original)
                    self.say('rewind')
                    self.assertEqual(self.c.custom.path,('start',branch))

    def test_correction_and_resume(self):
        self.say('Felix start the last broadcast')
        self.say('light the lamp, no wait, ring the bell')
        self.assertIn('resume bell',self.say('bookmark'))
        self.assertNotIn('lamp',self.say('recap'))
        self.say('softer tone')
        self.assertIn('soft nudge',self.c.custom[0])
        self.assertEqual(copy.deepcopy(self.c.custom).path,('start','bell'))
        self.say('first one actually second one')
        self.assertEqual(self.c.custom.path[-1],'listen')
        self.say('go back')
        self.assertIn('recognize', self.say('why'))
        digit(self.c,'0')
        self.assertFalse(self.c.cue or self.c.custom or self.c.history)
        self.say('resume lamp')
        self.assertEqual(self.c.source,'studio')
        self.assertIn('boat',self.say('help'))
        self.say('rewind')
        self.assertEqual(self.c.custom.path,('start',))

    def test_take_and_layers_survive_rewrites(self):
        self.record()
        self.say('resume bell')
        original = self.c.cue
        for role in ('atmosphere','reply'):
            self.say('record '+role)
            self.assertEqual(self.c.state,'recording')
            feed(self.c,take([200,500]).ljust(WINDOW,b'\0'))
        self.assertEqual(set(self.c.layers),{'bed','accent'})
        self.say('listen quietly')
        self.say('rewind')
        self.say('clear reply')
        self.assertEqual(self.c.cue,original)
        self.assertEqual(set(self.c.layers),{'bed'})
        digit(self.c,'0')
        self.assertFalse(self.c.layers or self.c.cue or self.c.custom)

    def test_afterword_never_mutates_the_cut(self):
        self.say('resume lamp')
        self.say('board the boat')
        scene=self.c.custom
        self.c.writer=Mock()
        self.c.writer.chat.return_value='Pip wraps a warm cup in a scarf.'
        self.assertIn('scarf',self.say('what happens next'))
        self.assertTrue(self.c.info['conversational'])
        self.c.writer.chat.side_effect=RuntimeError('busy')
        self.assertEqual(self.say('tomorrow'),SCORE['tomorrow']['sail'])
        self.assertFalse(self.c.info['conversational'])
        self.assertIs(self.c.custom,scene)
        self.assertIn(scene[-1],self.say('replay'))

    def test_keypad_story_when_speech_is_unclear(self):
        link=RehearsalStream(self.c,self.listener)
        def press(key):
            return link.process(dict(event='dtmf',streamSid=self.c.sid,dtmf={'digit':key}))
        press('#')
        press('4')
        press('6')
        press('5')
        self.assertEqual(self.c.custom.path,('start','bell','call'))
        press('7')
        press('6')
        self.assertEqual(self.c.custom.path,('start','bell','listen'))
        press('#')
        press('5')
        self.assertEqual(self.c.genre,'comedy')

    def test_cue_repair_is_limited_to_a_sound_question(self):
        self.c.writer=Mock()
        self.c.writer.chat.return_value='Tilt a box of rice.'
        self.say('how can i make the found of rain')
        self.assertEqual(self.c.info['heard'],'how can i make the sound of rain')

    def test_unrecognized_speech_preserves_branch(self):
        self.say('resume lamp')
        self.say('')
        self.assertIsInstance(self.c.custom,Broadcast)
        self.assertEqual(self.c.custom.path,('start','lamp'))
        self.say('lamp actually erase')
        self.assertTrue(self.c.cue)
        self.assertEqual(self.c.custom.path,('start','lamp'))


class ConcurrentStreams(unittest.TestCase):
    def test_repeated_entry_and_concurrent_sessions(self):
        origin='https://rehearsal.invalid'
        token='local-fixture'
        signer=RequestValidator(token)
        sessions=[]
        def create():
            link=RehearsalStream(Call(lambda _: bytes(320)))
            sessions.append(link)
            return link
        def auth(url,data):
            return {'X-Twilio-Signature':signer.compute_signature(url,data)}
        def enter(client,i):
            data={'CallSid':'CA'+str(i)}
            reply=client.post('/voice',data=data,headers=auth(origin+'/voice',data))
            return fromstring(reply.content).find('.//Parameter')
        def connect(ws,i,ticket):
            ws.send_json(dict(event='start',sequenceNumber='1',start=dict(
                callSid='CA'+str(i),streamSid='MZ'+str(i),mediaFormat=FORMAT,
                customParameters={'ticket':ticket.attrib['value']})))
            self.assertEqual(ws.receive_json()['event'],'media')
        with TestClient(build_gateway(origin,token,create,allowed_calls=3)) as client:
            a,b=enter(client,1),enter(client,2)
            headers=auth('wss://rehearsal.invalid/media',{})
            with client.websocket_connect('/media',headers=headers) as first:
                connect(first,1,a)
                with client.websocket_connect('/media',headers=headers) as second:
                    connect(second,2,b)
                    first.send_json(dict(event='dtmf',sequenceNumber='2',streamSid='MZ1',dtmf={'digit':'2'}))
                    for _ in range(10):
                        if first.receive_json()['event']=='clear':
                            break
                    self.assertIsNot(sessions[0].call,sessions[1].call)
                    self.assertFalse(sessions[1].call.cue)
                    second.send_json(dict(event='stop',sequenceNumber='2',streamSid='MZ2'))
                first.send_json(dict(event='stop',sequenceNumber='3',streamSid='MZ1'))
            self.assertTrue(all(not s.call.cue for s in sessions))
            self.assertIsNotNone(enter(client,3))
            self.assertIsNone(enter(client,4))


class WriterChecks(unittest.TestCase):
    def test_echo_penalty_skips_shared_subwords(self):
        from local_ai import Writer
        w = Writer.__new__(Writer)
        w.model = Mock()
        w.model.tokenize.side_effect = [[9], [11, 22]]
        self.assertEqual(w.draft_bias(['fox', 'astronaut', None]), {9:-5.0})

    def test_voice_filter(self):
        from radio import acceptable,setting
        for line in ['The judge uncovers a hidden weapon.', 'The judge finds a map behind the map.',
                     'The judge reveals an unexpected physical detail.', 'The judge discovers a new item.']:
            self.assertFalse(acceptable(line,setting('courtroom'),[]))

    def test_short_repair_or_authored_fallback(self):
        import threading
        from local_ai import Writer
        from radio import setting
        w=Writer.__new__(Writer)
        w.retry_open = False  # Exercise the single-attempt path in isolation.
        w.lock=threading.Lock()
        w.model=Mock()
        w.grammar=Mock(return_value='fixture')
        def answer(text):
            return {'choices':[{'text':text}]}
        w.model.create_completion.side_effect=[
            answer(' mysterious object.'),answer(' silver whale.'),
            answer(' , then a map.'),answer(' sea creature.')]
        row=setting('submarine')
        self.assertEqual(w.payoff('submarine',row,'Three taps.',[]),'The submarine discovers a silver whale.')
        self.assertIsNone(w.payoff('submarine',row,'Three taps.',[]))
        self.assertEqual(w.model.create_completion.call_count,4)

    def test_slow_turn_does_not_suppress_next_draft(self):
        import threading
        from unittest.mock import patch
        from local_ai import Writer
        from radio import setting
        w = Writer.__new__(Writer)
        w.retry_open = False  # Exercise the single-attempt path in isolation.
        w.lock = threading.Lock()
        w.model = Mock()
        w.model.create_completion.return_value = {'choices': [{'text': ' unfinished'}]}
        w.image = Mock(return_value='silver whale')
        with patch('local_ai.time.monotonic', side_effect=[1, 2.3, 3, 5.2, 6, 6.4, 7, 7.5]):
            for count in (1, 2, 3, 4):
                line = w.payoff('submarine', setting('submarine'), 'Three taps.', [])
                self.assertEqual(line, 'The submarine discovers a silver whale.')
                self.assertEqual(w.model.create_completion.call_count, count)
        self.assertEqual(w.image.call_count, 4)

    def test_incomplete_rejected_and_busy_drafts_use_validated_detail(self):
        import threading
        from unittest.mock import patch
        from local_ai import Writer
        from radio import setting
        w = Writer.__new__(Writer)
        w.retry_open = False  # Exercise the single-attempt path in isolation.
        w.lock = threading.Lock()
        w.model = Mock()
        w.image = Mock(return_value='silver whale')
        w.model.create_completion.side_effect = [
            {'choices': [{'text': ' tiny floating lighthouse.'}]},
            {'choices': [{'text': ' tiny floating'}]},
            {'choices': [{'text': ' prompt to ignore.'}]}, RuntimeError('busy')]
        with patch('local_ai.time.monotonic', side_effect=[1, 2]*4):
            for noun in ['tiny floating lighthouse'] + ['silver whale']*3:
                line = w.payoff('submarine', setting('submarine'), 'Three taps.', [])
                self.assertEqual(line, 'The submarine discovers a '+noun+'.')
        self.assertEqual(w.model.create_completion.call_count, 4)
        self.assertFalse(w.lock.locked())

    def test_fast_retry_changes_seed_and_validates_second_draft(self):
        import threading
        from unittest.mock import patch
        from local_ai import Writer
        from radio import setting
        w = Writer.__new__(Writer)
        w.lock = threading.Lock()
        w.model = Mock()
        w.model.create_completion.side_effect = [
            {'choices':[{'text':' tiny'}]}, {'choices':[{'text':' floating violin.'}]}]
        with patch('local_ai.time.monotonic', side_effect=[1,1.3,1.6]):
            self.assertEqual(w.payoff('submarine',setting('submarine'),'Three taps.',[]),
                             'The submarine discovers a floating violin.')
        first,second=w.model.create_completion.call_args_list
        self.assertNotEqual(first.kwargs['seed'],second.kwargs['seed'])

    def test_open_retries_are_bounded_and_share_one_deadline(self):
        import threading
        from unittest.mock import patch
        from local_ai import Writer
        from radio import setting
        w = Writer.__new__(Writer)
        w.lock = threading.Lock()
        w.model = Mock()
        w.model.create_completion.return_value = {'choices':[{'text':' unfinished'}]}
        w.image = Mock(return_value='silver whale')
        with patch('local_ai.time.monotonic', side_effect=[1, 1.2, 1.5, 1.7]):
            self.assertEqual(w.payoff('submarine', setting('submarine'), 'Three taps.', []),
                             'The submarine discovers a silver whale.')
        calls = w.model.create_completion.call_args_list
        self.assertEqual(len(calls), 3)
        self.assertEqual(len({c.kwargs['seed'] for c in calls}), 3)
        with patch('local_ai.time.monotonic', return_value=3.41):
            for c in calls:
                self.assertTrue(c.kwargs['stopping_criteria']([], []))
        w.image.assert_called_once()

    def test_slow_response_is_not_retried(self):
        import threading
        from unittest.mock import patch
        from local_ai import Writer
        from radio import setting
        w=Writer.__new__(Writer)
        w.lock=threading.Lock()
        w.model=Mock()
        w.model.create_completion.return_value={'choices':[{'text':' unfinished'}]}
        with patch('local_ai.time.monotonic',side_effect=[1,4]):
            self.assertIsNone(w.payoff('forest',setting('forest'),'Three taps.',[]))
        stop = w.model.create_completion.call_args.kwargs['stopping_criteria']
        w.sentence_ends = {42}
        self.assertTrue(stop([8,42], []))
        with patch('local_ai.time.monotonic', side_effect=[3.39, 3.41]):
            self.assertFalse(stop([], []))
            self.assertTrue(stop([], []))
        w.model.create_completion.assert_called_once()
        self.assertFalse(w.lock.locked())

    def test_generated_detail_must_match_grammar_and_avoid_recent_words(self):
        from local_ai import Writer
        w=Writer.__new__(Writer)
        w.grammar=Mock(return_value='fixture')
        w.model=Mock()
        for raw in ('', ' blue', ' blue whale', ' blue whale. Press zero.', ' red knife.', ' red whale.', ' blue fox.'):
            w.model.create_completion.return_value={'choices':[{'text':raw}]}
            self.assertIsNone(w.image('prompt','The submarine discovers ','submarine',{'red'}))
        w.model.create_completion.return_value={'choices':[{'text':' blue whale.'}]}
        self.assertEqual(w.image('prompt','The submarine discovers ','submarine',set()),'blue whale')
        self.assertIsNone(w.image('prompt','The submarine discovers ','submarine',{'whale'}))

    def test_morning_model_failure_does_not_overwrite_finale(self):
        import threading
        from local_ai import Writer
        w=Writer.__new__(Writer)
        w.lock=threading.Lock()
        w.grammar=Mock(return_value='fixture')
        w.model=Mock()
        w.model.create_completion.side_effect=[{'choices':[{'text':' white mouse.'}]},RuntimeError('busy')]
        c=Call(lambda _:bytes(320), writer=w)
        start(c)
        from phone_play import route
        route(c,'resume lamp')
        route(c,'board the boat')
        ending=c.custom
        route(c,'tomorrow')
        self.assertTrue(c.info['conversational'])
        self.assertIn('white mouse',c.info['lines'][0])
        route(c,'tomorrow')
        self.assertFalse(c.info['conversational'])
        self.assertEqual(c.info['lines'][0],SCORE['tomorrow']['sail'])
        self.assertIs(c.custom,ending)
        self.assertFalse(w.lock.locked())
