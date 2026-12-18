"""Smoke test of the installed Flutter APK on the user's authorized Android."""
import json
import os
from pathlib import Path
import re
import subprocess
import time
import urllib.request
import xml.etree.ElementTree as ET

SERIAL = os.environ.get('ANDROID_SERIAL')
ADB = ['adb', '-s', SERIAL] if SERIAL else ['adb']
session = json.loads(Path('.runtime/session.json').read_text())
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
headers = {'Authorization': 'Bearer ' + session['token']}


def api(path, body=None):
    request = urllib.request.Request(session['dashboard'] + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={**headers, 'Content-Type': 'application/json'})
    return json.load(opener.open(request, timeout=3))


def adb(*args):
    return subprocess.check_output([*ADB, *args], timeout=12)


def ui():
    raw = adb('exec-out', 'uiautomator', 'dump', '/dev/tty').decode(errors='replace')
    xml = raw[raw.index('<?xml'):raw.index('</hierarchy>') + len('</hierarchy>')]
    tree = ET.fromstring(xml)
    assert any(node.get('package') == 'com.audiowav.smash_pad' for node in tree.iter('node'))
    return tree


def center(node):
    x1, y1, x2, y2 = map(int, re.findall(r'\d+', node.get('bounds')))
    return (x1 + x2) // 2, (y1 + y2) // 2


def tap(node):
    x, y = center(node)
    adb('shell', 'input', 'tap', str(x), str(y))


def replace_text(node, value):
    tap(node)
    adb('shell', 'input', 'keyevent', 'KEYCODE_MOVE_END')
    adb('shell', 'input', 'keyevent', *(['KEYCODE_DEL'] * 64))
    adb('shell', 'input', 'text', value)
    adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')


api('api/mode', {'mode': 'test'})
tree = ui()
fields = [node for node in tree.iter('node') if node.get('class') == 'android.widget.EditText']
for _ in range(3):
    if len(fields) == 2 or api('api/status')['connected']:
        break
    scroll = next(node for node in tree.iter('node') if node.get('class') == 'android.widget.ScrollView')
    x1, y1, x2, y2 = map(int, re.findall(r'\d+', scroll.get('bounds')))
    x = (x1 + x2) // 2
    adb('shell', 'input', 'swipe', str(x), str(y2 - 35), str(x), str(y1 + 35), '350')
    tree = ui()
    fields = [node for node in tree.iter('node') if node.get('class') == 'android.widget.EditText']
if len(fields) == 2:
    host = urllib.parse.urlsplit(session['urls'][0]).hostname
    replace_text(fields[0], host)
    tree = ui()
    fields = [node for node in tree.iter('node') if node.get('class') == 'android.widget.EditText']
    replace_text(fields[1], session['pairCode'])
    tree = ui()
    tap(next(node for node in tree.iter('node') if node.get('content-desc') == 'Conectar como jugador 2'))
else:
    assert api('api/status')['client'] == 'Android · Flutter', 'Expected the pairing screen or the connected Flutter controller'
deadline = time.monotonic() + 10
while time.monotonic() < deadline:
    state = api('api/status')
    if state['connected'] and state['client'] == 'Android · Flutter':
        break
    time.sleep(.15)
else:
    raise AssertionError('Flutter APK did not connect to the PC: ' + str(state))

time.sleep(1)
tree = ui()
action = next(node for node in tree.iter('node') if node.get('content-desc', '').startswith('A ATACAR'))
x, y = center(action)
hold = subprocess.Popen([*ADB, 'shell', 'input', 'swipe', str(x), str(y), str(x), str(y), '900'])
observed = set()
while hold.poll() is None:
    observed.update(api('api/status')['buttons'])
    time.sleep(.04)
assert 'a' in observed, observed
time.sleep(.15)
assert not api('api/status')['buttons'], 'Button A was not released'

stick = next(node for node in tree.iter('node') if node.get('content-desc') == 'Palanca de movimiento')
x1, y1, x2, y2 = map(int, re.findall(r'\d+', stick.get('bounds')))
x, y = int(x1 + (x2 - x1) * .9), (y1 + y2) // 2
hold = subprocess.Popen([*ADB, 'shell', 'input', 'swipe', str(x), str(y), str(x), str(y), '900'])
observed = set()
while hold.poll() is None:
    observed.update(api('api/status')['buttons'])
    time.sleep(.04)
assert 'right' in observed, observed
time.sleep(.15)
assert not api('api/status')['buttons'], 'Stick was not released'

right_stick = next(node for node in tree.iter('node') if node.get('content-desc') == 'Palanca derecha (C)')
x1, y1, x2, y2 = map(int, re.findall(r'\d+', right_stick.get('bounds')))
x, y = (x1 + x2) // 2, int(y1 + (y2 - y1) * .1)
hold = subprocess.Popen([*ADB, 'shell', 'input', 'swipe', str(x), str(y), str(x), str(y), '900'])
observed = set()
while hold.poll() is None:
    observed.update(api('api/status')['buttons'])
    time.sleep(.04)
assert 'c_up' in observed and 'up' not in observed, observed
time.sleep(.15)
assert not api('api/status')['buttons'], 'Right stick was not released'

api('api/mode', {'mode': 'game'})
# The same installed app follows the emulator selected on the PC.
for emulator, label in [('dolphin', 'Dolphin'), ('cemu', 'Cemu')]:
    api('api/emulator', {'emulator': emulator})
    time.sleep(1.1)
    current = api('api/status')
    assert current['emulator'] == emulator and not current['injected'], current
    if not current['emulatorFocused']:
        tree = ui()
        assert any(f'Selecciona la ventana de {label}' in node.get('content-desc', '')
                   for node in tree.iter('node')), f'Android did not show the {label} hint'
Path('artifacts/flutter-controller-android.png').write_bytes(adb('exec-out', 'screencap', '-p'))
print('PASS: Flutter APK paired over Android hotspot; A, movement and right stick reached the PC and released; Dolphin/Cemu selection reached the app; game mode restored.')
