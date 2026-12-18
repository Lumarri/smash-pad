"""Open the native panel; the web panel is an explicit optional fallback."""
from pathlib import Path
import sys
import traceback

from panel_client import LocalAPI, PanelWorker

ROOT = Path(__file__).resolve().parent

def main():
    if '--stop' in sys.argv:
        try:
            api = LocalAPI()
            api.bootstrap()
            api.request('api/stop', {})
            print('Smash Pad detenido. Todas las teclas liberadas.')
        except ConnectionError:
            print('Smash Pad ya está detenido.')
        return
    if '--web' in sys.argv:
        import webbrowser
        worker = PanelWorker()
        worker._connect()
        webbrowser.open('http://127.0.0.1:8765/')
        if worker.server_thread:
            worker.server_thread.join()
        return
    if '--console' in sys.argv or Path(sys.executable).stem.lower() == 'smashpad-consola':
        from console_panel import main as console_main
        try:
            console_main()
        except KeyboardInterrupt:
            pass
        return
    from desktop_panel import main as panel_main
    panel_main()


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        runtime = ROOT / '.runtime'
        runtime.mkdir(exist_ok=True)
        (runtime / 'panel.log').write_text(traceback.format_exc(), encoding='utf-8')
        if sys.stderr:
            traceback.print_exc()
        else:
            from tkinter import messagebox
            messagebox.showerror('Smash Pad', f'No se pudo abrir el panel: {exc}\nRevisa .runtime/panel.log.')
        raise SystemExit(1)
