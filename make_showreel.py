"""Combine fixed demo_check and synthetic conversation_check outputs, never live mic data."""
from pathlib import Path
import subprocess
import sys

if __name__ == '__main__':
    folder = Path(sys.argv[1])
    audio=bytearray()
    for filename in ('mystery.wav','comedy.wav','felix.mp3'):
        clip=subprocess.check_output(['ffmpeg','-v','error','-i',str(folder/filename),
                                      '-ac','1','-ar','8000','-f','s16le','-'])
        if not 3*16000 < len(clip) < 30*16000:
            raise ValueError('Unexpected clip length')
        if audio:
            audio.extend(bytes(16000))
        print(filename, round(len(audio)/16000,2))
        audio.extend(clip)
    subprocess.run(['ffmpeg','-v','error','-y','-f','s16le','-ar','8000','-ac','1',
                    '-i','pipe:0','-b:a','24k','-metadata','title=Foley and Co. - Three knocks',
                    'demo/three-knocks.mp3'],input=audio,check=True)
