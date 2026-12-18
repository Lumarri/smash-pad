"""Read-only reachability check from the authorized Android hotspot host."""
import json
import os
from pathlib import Path
import subprocess

session = json.loads(Path('.runtime/session.json').read_text())
from urllib.parse import urlsplit
target = urlsplit(session['urls'][0])
ip, port = target.hostname, target.port
request = f"GET /pad HTTP/1.1\\r\\nHost: {ip}:{port}\\r\\nConnection: close\\r\\n\\r\\n"
command = f"(printf '{request}'; sleep 2) | toybox nc -w 4 -W 4 -q 2 {ip} {port}"
serial = os.environ.get('ANDROID_SERIAL')
adb = ['adb', '-s', serial] if serial else ['adb']
result = subprocess.run([*adb, 'shell', command], capture_output=True, timeout=8)
head = result.stdout.splitlines()[0] if result.stdout else b''
print('Android hotspot -> PC:', head.decode(errors='replace'))
assert b'200 OK' in head, (result.returncode, result.stderr.decode(errors='replace'))
