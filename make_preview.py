"""Build a public demo from fixed studio knocks only, never from mic input."""
import subprocess
from pathlib import Path

from foley import decode, packets, knocks
from director import Director
from studio import compose, speak

if __name__ == '__main__':
    dest = Path('demo/midnight.mp3')
    dest.parent.mkdir(exist_ok=True)
    pcm, info = compose(Director(effect='echo'), knocks(), speak)
    encoded = decode(packets(pcm))
    subprocess.run(['ffmpeg','-y','-v','error','-f','s16le','-ar','8000','-ac','1',
                    '-i','pipe:0','-codec:a','libmp3lame','-b:a','32k',
                    '-metadata','title=Foley & Co. - The Midnight Piano',str(dest)],
                   input=encoded, check=True)
    print('Cue starts at', round(info['start'],2), 'seconds')
