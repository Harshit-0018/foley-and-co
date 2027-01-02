"""Inbound-only ASGI factory. Importing this module never activates a phone endpoint."""
import os
import re
from pathlib import Path
from dataclasses import dataclass, field
from fastapi import FastAPI
from phone_gateway import build_gateway
from inbound_slots import InboundLine
from rehearsal_stream import RehearsalStream
from studio import Call, LINE13
from seat_entry import SeatStream, FIXED, SCORE, REPAIR


@dataclass(frozen=True)
class Pilot:
    origin: str
    account: str = field(repr=False)
    caller: str = field(repr=False)
    destination: str = field(repr=False)
    marker: Path = field(repr=False)

    def __post_init__(self):
        if not re.fullmatch(r'https://[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+',self.origin):
            raise ValueError('Expected an HTTPS hostname without path or port')
        if not re.fullmatch(r'AC[0-9a-fA-F]{32}',self.account):
            raise ValueError('Invalid account SID')
        if self.caller == self.destination or not all(
                re.fullmatch(r'\+[1-9][0-9]{6,14}',n) for n in (self.caller,self.destination)):
            raise ValueError('Expected distinct caller and destination in international format')
        if not self.marker.is_absolute() or not self.marker.parent.is_dir():
            raise ValueError('A persistent absolute marker path is required')

    def reserve(self,fields):
        if (fields.get('AccountSid')!=self.account or fields.get('From')!=self.caller
                or fields.get('To')!=self.destination or fields.get('Direction')!='inbound'
                or not re.fullmatch(r'CA[0-9a-fA-F]{32}',fields.get('CallSid',''))):
            return False
        # Exclusive creation serializes admission across restarts on the same volume.
        # Spend the slot even if the media handshake subsequently fails.
        try:
            fd=os.open(self.marker,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            os.close(fd)
        except OSError:
            return False
        return True


def load_sessions(*, voice_first=False, seat=False):
    from rehearsal_stream import PROMPT, GUIDE, KEYS, INTRO
    from radio import BANK, consequence
    from local_ai import Writer
    from speech import Listener
    from neural_voice import Narrator
    writer,listener,voice=Writer(),Listener(seat=seat),Narrator()
    # Only precompute published dialogue. No transcript, generated ending or caller
    # recording ever enters this table. Startup finishes before the webhook opens.
    fixed=[PROMPT, GUIDE, KEYS, INTRO, *LINE13.values()]
    if seat:
        fixed = list(FIXED)
    for row in (() if seat else BANK):
        fixed.extend([row['opening'], row['steady'], consequence(row,'held','dry')])
    ready={line:voice(line) for line in fixed}
    def narrate(line):
        if line in ready:
            return ready[line]
        if seat:
            for ending in (SCORE['home'], SCORE['stay']):
                before, found, after = line.partition(ending)
                if found:
                    # Reuse only the public sentence. Neither side is cached here.
                    return bytes(1600).join(ready[ending] if i == 1 else voice(part.strip())
                                            for i,part in enumerate((before,found,after)) if part.strip())
        return voice(line)
    if seat:
        from seat_audio import prepare_answers
        prepare_answers(narrate)
    retry=voice(REPAIR if seat else 'I lost that line. Press three to replay or zero to erase.')
    def session():
        call = Call(voice=narrate, writer=writer)
        adapter = SeatStream(call, listener) if seat else RehearsalStream(call, listener, voice_first=voice_first)
        adapter.retry_audio=retry
        return adapter
    return session


def create_app():
    if os.environ.get('FOLEY_PHONE_MODE')!='one-inbound-test':
        return FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    env=os.environ
    pilot=Pilot(env['FOLEY_PUBLIC_ORIGIN'],env['TWILIO_ACCOUNT_SID'],
                env['FOLEY_ALLOWED_CALLER'],env['FOLEY_PHONE_NUMBER'],
                Path(env['FOLEY_SLOT_FILE']))
    token=env['TWILIO_AUTH_TOKEN']
    if not token.strip() or pilot.marker.exists():
        raise RuntimeError('Missing credential or test slot already consumed')
    return build_gateway(pilot.origin,token,load_sessions(),allowed_calls=1,
                         seconds=90,pilot=pilot)


def create_inbound_app():
    """Separate opt-in factory. Neither the pilot nor fixtures select this mode."""
    env = os.environ
    if env.get('FOLEY_PHONE_MODE') != 'repeat-inbound':
        return FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    origin = env['FOLEY_PUBLIC_ORIGIN']
    token = env['TWILIO_AUTH_TOKEN']
    line = InboundLine(env['TWILIO_ACCOUNT_SID'], env['FOLEY_PHONE_NUMBER'])
    if (not re.fullmatch(r'https://[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+', origin)
            or not token.strip() or token == 'invented-local-fixture'):
        raise ValueError('Expected HTTPS origin and private validation token')
    return build_gateway(origin, token, load_sessions(seat=True), line=line, seconds=180)


def rehearsal_app(sessions=None):
    """In-process multi-call fixture only. No live credentials, public listener or dialing."""
    factory = sessions or load_sessions(seat=True)
    return build_gateway('https://radio.invalid', 'invented-local-fixture',
                         factory, allowed_calls=4, seconds=90)
