"""Small Windows console alternative to the native desktop panel."""
from queue import Empty
import msvcrt
import time
from urllib.parse import urlsplit

from panel_client import PanelWorker, status_text


def main():
    worker = PanelWorker()
    worker.start()
    print('SMASH PAD - Panel CMD\nIniciando...')
    print('1 Cemu | 2 Dolphin | 3 Jugar | 4 Probar mando | 5 Instalar perfiles | Q Salir')
    ready = closing = False
    previous = None
    try:
        while True:
            try:
                while True:
                    kind, data = worker.events.get_nowait()
                    if kind == 'bootstrap':
                        print('\nIP PC:', ', '.join(urlsplit(url).netloc for url in data['urls']) or 'Sin red local')
                        print('Codigo Android:', data['pairCode'])
                        print('Minimiza esta consola para seguir jugando. Q detiene el mando.\n')
                        ready = True
                    elif kind in {'status', 'emulator', 'mode'}:
                        title, detail = status_text(data)
                        current = (title, detail, data['emulator'], data['mode'], tuple(data['buttons']))
                        if current != previous:
                            mode = 'PRUEBA' if data['mode'] == 'test' else 'JUGAR'
                            print(f"[{data['emulator'].upper()} | {mode}] {title}. {detail}")
                            if data['buttons']:
                                print('Botones:', ' + '.join(data['buttons']))
                            previous = current
                    elif kind == 'profiles':
                        print('Perfiles instalados:', '\n'.join(data['files']))
                    elif kind in {'error', 'offline', 'fatal'}:
                        print(data)
                        if kind == 'fatal':
                            return
                    elif kind == 'stopped':
                        print('Smash Pad detenido. Teclas liberadas.')
                        return
            except Empty:
                pass
            if not closing and msvcrt.kbhit():
                key = msvcrt.getwch().lower()
                if key == 'q':
                    closing = True
                    worker.submit('stop')
                    print('Deteniendo...')
                elif ready:
                    if key in {'1', '2'}:
                        worker.submit('emulator', {'emulator': 'cemu' if key == '1' else 'dolphin'})
                    elif key in {'3', '4'}:
                        worker.submit('mode', {'mode': 'game' if key == '3' else 'test'})
                    elif key == '5':
                        worker.submit('profiles', {})
            time.sleep(.05)
    finally:
        if worker.thread and worker.thread.is_alive():
            worker.submit('stop')
            worker.thread.join(timeout=25)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
