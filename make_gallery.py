"""Generate separate legacy Flite samples from fixed studio knocks. No microphone or network."""
import json
import subprocess
from pathlib import Path
from director import Director, PLAYS
from foley import knocks, packets, decode
from studio import compose, speak


def build():
    folder = Path(__file__).resolve().parent / 'demo' / 'legacy-flite'
    folder.mkdir(exist_ok=True,parents=True)
    scenes = []
    for genre, play in PLAYS.items():
        pcm, info = compose(Director(genre), knocks(), speak)
        assert info['count'] == 3
        path = folder / (genre + '.mp3')
        subprocess.run(['ffmpeg','-v','error','-y','-f','s16le','-ar','8000',
                        '-ac','1','-i','pipe:0','-b:a','24k','-metadata',
                        'title='+play.title,str(path)],input=decode(packets(pcm)),check=True)
        scenes.append(dict(genre=genre,title=play.title,lines=info['lines'],
                           times=[0,info['start'],info['response'],info['reveal']]))
        print(play.title, round(len(pcm)/16000,1))
    data = json.dumps(scenes,indent=2)
    (folder / 'scenes.js').write_text('const scenes = '+data+';\n',encoding='utf-8')


if __name__=='__main__':
    build()
