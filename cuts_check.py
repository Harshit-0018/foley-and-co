"""Verify that the ten published edits have replaceable, synchronized cues."""
from pathlib import Path
import array, json, subprocess

root = Path(__file__).parent / 'demo'
scenes = json.loads((root / 'scenes.js').read_text().split('=',1)[1].strip().rstrip(';'))
assert len(scenes)==5
for scene in scenes:
    tracks=[]
    for suffix in ('','-dark'):
        path=root/(scene['genre']+suffix+'.mp3')
        audio=array.array('h',subprocess.check_output(['ffmpeg','-v','error','-i',str(path),
            '-ar','24000','-ac','1','-f','s16le','-']))
        first, knock, reaction, reveal=[round(t*24000) for t in scene['times']]
        assert first==0 and reaction>knock+24000 and reveal<len(audio)-48000
        cue=audio[knock:knock+24000]
        hits=[max(map(abs,cue[n:n+2400]))>5500 for n in range(0,len(cue),2400)]
        assert sum(hit and (i==0 or not hits[i-1]) for i,hit in enumerate(hits))==3, (path,hits)
        assert max(map(abs,audio))<32767,path
        tracks.append(audio)
    a,b=tracks
    assert a[:reaction]==b[:reaction]
    assert a[reveal:reveal+48000]!=b[reveal:reveal+48000]
    print(scene['genre'],'shared cue and distinct endings passed')
