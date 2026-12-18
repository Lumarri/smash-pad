"""Local control API and a background worker for the lightweight PC panel."""
from __future__ import annotations

import asyncio
import json
from queue import Empty, Queue
import threading
import time
from types import SimpleNamespace
import urllib.error
import urllib.request


class PanelError(Exception):
    pass


class LocalAPI:
    def __init__(self, url='http://127.0.0.1:8765/'):
        self.url = url
        self.token = ''
        self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def request(self, path, body=None):
        headers = {'Content-Type': 'application/json'}
        if self.token:
            headers['Authorization'] = 'Bearer ' + self.token
        request = urllib.request.Request(self.url + path,
            data=json.dumps(body).encode() if body is not None else None, headers=headers)
        try:
            with self.http.open(request, timeout=2) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode('utf-8', errors='replace').strip()
            raise PanelError(detail or f'Error del servidor: {exc.code}') from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ConnectionError('El servidor de Smash Pad no responde.') from exc
        except (ValueError, UnicodeError) as exc:
            raise PanelError('El puerto 8765 pertenece a otro servicio.') from exc

    def bootstrap(self):
        data = self.request('api/bootstrap')
        if (not isinstance(data, dict) or not isinstance(data.get('token'), str)
                or not isinstance(data.get('pairCode'), str) or not isinstance(data.get('urls'), list)
                or not isinstance(data.get('emulators'), dict)):
            raise PanelError('El servicio del puerto 8765 no es una versión compatible de Smash Pad.')
        self.token = data['token']
        return data


class PanelWorker:
    """Network I/O stays off the Tk thread. A new server shares this process."""
    def __init__(self, api=None, start_server=True):
        self.api = api or LocalAPI()
        self.start_server = start_server
        self.commands = Queue()
        self.events = Queue()
        self.thread = None
        self.server_thread = None
        self.server_error = ''

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True, name='SmashPad-panel')
        self.thread.start()

    def submit(self, command, body=None):
        self.commands.put((command, body))

    def _serve(self):
        try:
            from app import serve
            asyncio.run(serve(SimpleNamespace(port=8765, no_browser=True)))
        except Exception as exc:
            self.server_error = str(exc)

    def _connect(self):
        try:
            return self.api.bootstrap()
        except ConnectionError:
            if not self.start_server:
                raise
        self.server_thread = threading.Thread(target=self._serve, daemon=True, name='SmashPad-server')
        self.server_thread.start()
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if self.server_error:
                raise PanelError(self.server_error)
            try:
                return self.api.bootstrap()
            except ConnectionError:
                time.sleep(.15)
        raise PanelError('No se pudo iniciar el servidor. Vuelve a abrir INICIAR.cmd.')

    def _run(self):
        try:
            self.events.put(('bootstrap', self._connect()))
        except (PanelError, ConnectionError) as exc:
            self.events.put(('fatal', str(exc)))
            return
        while True:
            try:
                command, body = self.commands.get(timeout=.4)
            except Empty:
                command, body = 'status', None
            try:
                if command == 'stop':
                    try:
                        self.api.request('api/stop', {})
                        if self.server_thread:
                            self.server_thread.join(timeout=3)
                    finally:
                        self.events.put(('stopped', None))
                    return
                path = {'status': 'api/status', 'emulator': 'api/emulator',
                        'mode': 'api/mode', 'profiles': 'api/profiles'}[command]
                self.events.put((command, self.api.request(path, body)))
            except ConnectionError as exc:
                self.events.put(('offline', str(exc)))
                if command == 'stop':
                    return
            except PanelError as exc:
                self.events.put(('error', str(exc)))
                if command == 'stop':
                    return


def status_text(state):
    if not state['connected']:
        return 'Esperando al jugador 2', 'Abre Smash Pad en tu Android y escribe la IP y el código.'
    if not state['fresh']:
        return 'Celular sin señal', 'Mantén activa la zona Wi-Fi y la app visible.'
    if state['error']:
        return 'Conectado · revisa el emulador', state['error']
    if state['mode'] == 'test':
        return 'Android conectado · modo prueba', 'Pulsa botones en el celular para verlos aquí.'
    emulator = 'Dolphin' if state['emulator'] == 'dolphin' else 'Cemu'
    if state['active']:
        return 'Jugador 2 listo', f'El celular controla {emulator}.'
    return 'Android conectado', f'Selecciona la ventana de {emulator} para activar el mando.'
