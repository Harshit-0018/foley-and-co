"""Render only the public script. Requires FFmpeg with Flite and libmp3lame."""
import base64
import json
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent
if __name__ == '__main__':
    voices = {}
    for key, line in json.loads((root / 'line13.json').read_text()).items():
        data = subprocess.check_output([
            'ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
            f"flite=text='{line}':voice=rms", '-af', 'highpass=f=110,lowpass=f=3500',
            '-ar', '8000', '-b:a', '24k', '-f', 'mp3', '-'])
        voices[key] = base64.b64encode(data).decode('ascii')
    (root / 'demo/line13.json').write_text(json.dumps(voices)+'\n')
