"""Run from frontend after make_gallery.py. Requires ffmpeg."""
import array, json, subprocess
from pathlib import Path
peaks={}
for file in Path('../demo').glob('*.mp3'):
    data=array.array('h',subprocess.check_output(['ffmpeg','-v','error','-i',str(file),'-ac','1','-ar','8000','-f','s16le','-']))
    peaks[file.stem]=[len(data)/8000,[max(map(abs,data[i*len(data)//110:(i+1)*len(data)//110])) for i in range(110)]]
Path('peaks.json').write_text(json.dumps(peaks))
