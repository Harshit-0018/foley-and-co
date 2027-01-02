"""Synthetic 8 kHz accent and distortion checks. Local test voices only."""
import argparse
import audioop
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import random
from struct import pack
import subprocess

from foley import packets, decode
from phone_voice import SpeechWindow
from seat_entry import SeatDecoder, seat_voice
from seat_fixtures import ROOT, prepare
from seat_stress_check import template
from speech import Listener


SAMPLES = {
    'home': ('go home', 'take the train', 'please go home', 'catch the train',
             'head home', 'stay actually go home'),
    'stay': ('stay on air', 'keep broadcasting', 'please stay', 'finish the show',
             'stay here', 'go home actually stay'),
    '': ('do not go home', 'do not stay', 'home or stay', 'maybe go home'),
}
VOICES = ('en_US-slt','en_US-rms','en_GB','en_IN')
CONDITIONS = ('clean','noise','fast','dropout','pause')


def synthesize(voice):
    if voice.startswith('en_US'):
        def render(text):
            return subprocess.check_output(['ffmpeg','-v','error','-f','lavfi','-i',
                'flite=text='+text+':voice='+voice[-3:],'-ar','8000','-f','s16le','-'])
        return render
    prepare(voice)
    from piper import PiperVoice, PiperConfig, SynthesisConfig
    import onnxruntime as ort
    ort.disable_telemetry_events()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    config = PiperConfig.from_dict(json.loads((ROOT/(voice+'.onnx.json')).read_text()))
    model = PiperVoice(ort.InferenceSession(str(ROOT/(voice+'.onnx')), options,
                                             providers=['CPUExecutionProvider']),config)
    def render(text):
        cfg = SynthesisConfig(noise_scale=0,noise_w_scale=0)
        parts = list(model.synthesize(text, syn_config=cfg))
        return audioop.ratecv(b''.join(c.audio_int16_bytes for c in parts),2,1,
                              parts[0].sample_rate,8000,None)[0]
    return render


def variants(pcm):
    peak = audioop.max(pcm,2)
    assert peak > 0
    pcm = audioop.mul(pcm,2,22000/peak)
    rng = random.Random(46)
    noise = pack('<%dh'%(len(pcm)//2),*(rng.randint(-380,380) for _ in range(len(pcm)//2)))
    # Put a 220 ms hesitation at a low-energy point near the middle.
    cut = min(range(len(pcm)//960*320,len(pcm)*2//3,320),
              key=lambda i:audioop.rms(pcm[i:i+320],2))
    drop = len(pcm)//4*2
    return (pcm,audioop.add(pcm,noise,2),audioop.ratecv(pcm,2,1,8000,7000,None)[0],
            pcm[:drop]+bytes(320)+pcm[drop+320:],pcm[:cut]+bytes(3520)+pcm[cut:])


def deliver(listener,call,pcm):
    audio = decode(packets(pcm+bytes(14400)))
    turns = [a for k,a in SpeechWindow(phrase_grace=True).push(audio) if k=='utterance']
    choices = []
    for turn in turns:
        decoder = SeatDecoder(listener.model,listener.short_model)
        speech = audioop.ratecv(turn,2,1,8000,16000,None)[0]
        decoder.advance(speech[:8000],False)
        decoder.advance(speech,True)
        call.partial_transcript = decoder
        seat_voice(call,listener,turn)
        assert call.state != 'recording'
        if call.seat.choice:
            choices.append(call.seat.choice)
    return len(turns), choices


def evaluate(listener,sample):
    voice,words,expected,condition,pcm,retry = sample
    call = deepcopy(template(0))
    turns,choices = deliver(listener,call,pcm)
    actual = call.seat.choice
    if any(value!=expected for value in choices):
        status = 'wrong'
    elif not expected:
        status = 'held' if turns and not actual else 'miss'
    elif turns==1 and actual==expected:
        status = 'correct'
    else:
        status = 'miss'
        # A second utterance only follows an audible invitation to clarify.
        # Never retry a wrong choice, refusal or question to improve the score.
        if not actual and 'please go home or stay on air' in call.info['lines'][0].lower():
            count,again = deliver(listener,call,retry)
            actual = call.seat.choice
            if any(value!=expected for value in again):
                status = 'wrong'
            elif count==1 and actual==expected:
                status = 'recovered'
    call.close()
    return voice,words,condition,status,actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--perfect',action='store_true',help='require every first attempt and correction')
    parser.add_argument('--strict',action='store_true',help='require over 99%% first attempts and all corrections')
    parser.add_argument('--voices',nargs='+',choices=VOICES,default=VOICES)
    parser.add_argument('--workers',type=int,choices=range(1,5),default=2)
    args = parser.parse_args()
    listener = Listener(seat=True)
    template(0)
    counts = Counter()
    corrections = Counter()
    with ThreadPoolExecutor(args.workers) as pool:
        for voice in args.voices:
            render = synthesize(voice)
            group = Counter()
            retry = {key:variants(render(phrase)) for key,phrase in
                     [('home','please go home'), ('stay','stay on air')]}
            for expected,phrases in SAMPLES.items():
                for words in phrases:
                    samples = [(voice,words,expected,k,x,retry[expected][i] if expected else None)
                               for i,(k,x) in enumerate(zip(CONDITIONS,variants(render(words))))]
                    for result in pool.map(lambda x:evaluate(listener,x),samples):
                        print(json.dumps(result),flush=True)
                        group[result[3]] += 1
                        if " actually " in words:
                            corrections[result[3]] += 1
            counts.update(group)
            print(voice,dict(group),flush=True)
    print('Corrections',dict(corrections),flush=True)
    print('Totals',dict(counts),flush=True)
    n = len(args.voices)*len(CONDITIONS)
    print('First attempt', counts['correct'], 'with one clarification', counts['correct']+counts['recovered'],
          'of', 12*n, 'held', counts['held'], 'of', 4*n)
    check_scores(counts,corrections,n,strict=args.strict,perfect=args.perfect)


def check_scores(counts, corrections, n, *, strict=False, perfect=False):
    if counts['held'] != 4*n:
        raise SystemExit('Every control must leave the choice open')
    if counts['wrong']:
        raise SystemExit('A spoken choice was inverted or made without a clear direction')
    if perfect and (counts['correct'] != 12*n or corrections['correct'] != 2*n):
        raise SystemExit('Require every direction and correction on the first attempt')
    threshold = 99 if strict else 95
    if 100*counts['correct'] <= threshold*12*n or strict and corrections['correct'] != 2*n:
        raise SystemExit(f'Require more than {threshold}% first attempts' +
                         (' and all corrections' if strict else ''))


if __name__=='__main__':
    main()
