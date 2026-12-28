"""Local phone release checks. Uses fake secrets, local models and in-process ASGI."""
import argparse
import os
from pathlib import Path
import subprocess
import sys


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models',action='store_true',help='also exercise installed Vosk, Piper and Qwen')
    parser.add_argument('--tls',action='store_true',help='exercise HTTPS and WSS on loopback with a disposable test certificate')
    args=parser.parse_args()
    checks=[['-m','unittest','test_inbound_slots','test_seat_entry','test_phone_story','test_phone_play','test_phase9','test_rehearsal','test_phase7','test_stream_controls'],
            ['gateway_check.py'],['pilot_check.py'],['phone_socket_check.py'],['phone_check.py']]
    if args.tls:
        checks.append(['phone_socket_check.py','--models' if args.models else '--tls'])
        checks.append([*checks[-1], '--repeat'])
    if args.models:
        checks += [['pilot_check.py','--models'],['voice_stream_check.py'],['story_voice_check.py'],
                   ['seat_voice_check.py'],['phone_socket_check.py','--seat']]
    env={k:v for k,v in os.environ.items()
         if not k.startswith(('TWILIO_','AWS_','FOLEY_')) and k not in ('CAPTURE_DIR','PYTHONOPTIMIZE')}
    for k in ('FOLEY_MODEL','FOLEY_SPEECH_MODEL','FOLEY_VOICE'):
        if args.models and k in os.environ:
            env[k]=os.environ[k]
    for check in checks:
        print('Checking',' '.join(check),flush=True)
        subprocess.run([sys.executable,*check],cwd=Path(__file__).resolve().parent,
                       env=env,timeout=160,check=True)
    print('Local checks passed. No live carrier, billing, public TLS or proxy verification.')


if __name__=='__main__':
    main()
