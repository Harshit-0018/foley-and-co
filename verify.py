"""Run offline checks from the repository root. Requires a free loopback port 8765."""
import subprocess
import sys
import time
import urllib.request

if __name__ == '__main__':
    python = sys.executable
    subprocess.run([python, '-m', 'unittest', '-v'], check=True)
    server = subprocess.Popen([python,'-m','uvicorn','server:app','--host','127.0.0.1',
                               '--port','8765','--log-level','warning'])
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        # Local model validation and warmup happen before the socket opens.
        # Bound cold startup separately from the actual streaming assertions.
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            time.sleep(.1)
            if server.poll() is not None:
                raise RuntimeError('Could not start rehearsal server. Check port 8765.')
            try:
                with opener.open('http://127.0.0.1:8765/',timeout=1) as handle:
                    if b'Foley &amp; Co.' in handle.read():
                        break
            except OSError:
                continue
        else:
            raise RuntimeError('Local rehearsal server unavailable after 90 seconds')
        subprocess.run([python, 'socket_check.py'],check=True,timeout=40)
        subprocess.run(['node', 'client_check.mjs'],check=True,timeout=60)
    finally:
        server.terminate()
        server.wait(timeout=10)
