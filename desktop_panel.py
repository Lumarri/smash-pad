"""Native Tk panel: no browser, WebView or additional runtime packages."""
from __future__ import annotations

from queue import Empty
import tkinter as tk
from tkinter import ttk
from urllib.parse import urlsplit

from panel_client import PanelWorker, status_text

NAMES = {'up': '↑', 'down': '↓', 'left': '←', 'right': '→', 'a': 'A', 'b': 'B',
         'x': 'X', 'y': 'Y', 'l': 'L', 'r': 'R', 'z': 'Z', 'start': 'START',
         'c_up': 'C ↑', 'c_down': 'C ↓', 'c_left': 'C ←', 'c_right': 'C →', 'walk': 'SUAVE'}


class DesktopPanel:
    def __init__(self, root, worker=None, start=True):
        self.root, self.worker = root, worker or PanelWorker()
        self.closing = self.busy = False
        self.emulators, self.addresses, self.selected = {}, [], 'cemu'
        self.ip = tk.StringVar(value='Iniciando…')
        self.code = tk.StringVar(value='— — — — — —')
        self.emulator = tk.StringVar(value='Cemu')
        self.mode = tk.StringVar(value='game')
        self.connection = tk.StringVar(value='Iniciando el servidor local…')
        self.detail = tk.StringVar(value='Puedes minimizar el panel mientras juegas.')
        self.buttons = tk.StringVar(value='Sin pulsaciones')
        self.notice, self.path = tk.StringVar(), tk.StringVar()
        self.game = tk.StringVar(value='Smash de Wii U')
        root.title('Smash Pad · Panel ligero')
        root.geometry('650x760')
        root.minsize(530, 610)
        root.configure(bg='#111318')
        root.protocol('WM_DELETE_WINDOW', self.close)
        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('.', font=('Segoe UI', 10), background='#111318', foreground='#f4f5f7')
        style.configure('TButton', padding=(12, 8), background='#303644')
        style.map('TButton', background=[('active', '#404a5b')])
        style.configure('TCombobox', fieldbackground='#252b35', background='#303644', foreground='#f4f5f7', padding=5)
        style.map('TCombobox', fieldbackground=[('readonly', '#252b35')], foreground=[('readonly', '#f4f5f7')])
        style.configure('TRadiobutton', padding=(6, 7))
        frame = ttk.Frame(root, padding=22)
        frame.pack(fill='both', expand=True)
        ttk.Label(frame, text='SMASH PAD', font=('Segoe UI', 20, 'bold'), foreground='#c7f464').pack(anchor='w')
        ttk.Label(frame, text='Teclado P1 + Android P2 · Zona Wi-Fi local', foreground='#aab5c7').pack(anchor='w', pady=(2, 18))
        pairing = ttk.Frame(frame)
        pairing.pack(fill='x')
        pairing.columnconfigure(0, weight=1)
        ttk.Label(pairing, text='IP DE LA PC', foreground='#aab5c7').grid(row=0, column=0, sticky='w')
        self.network = ttk.Combobox(pairing, textvariable=self.ip, state='disabled', font=('Consolas', 14))
        self.network.grid(row=1, column=0, sticky='ew', pady=(5, 12))
        self.copy_ip = ttk.Button(pairing, text='Copiar IP', command=lambda: self.copy(self.ip.get()))
        self.copy_ip.grid(row=1, column=1, padx=(10, 0), pady=(5, 12))
        ttk.Label(pairing, text='CÓDIGO DEL CELULAR', foreground='#aab5c7').grid(row=2, column=0, sticky='w')
        ttk.Label(pairing, textvariable=self.code, font=('Consolas', 25, 'bold'), foreground='#c7f464').grid(row=3, column=0, sticky='w', pady=(3, 16))
        self.copy_code = ttk.Button(pairing, text='Copiar código', command=lambda: self.copy(self.code.get().replace(' ', '')))
        self.copy_code.grid(row=3, column=1, padx=(10, 0), pady=(3, 16))
        select = ttk.Frame(frame)
        select.pack(fill='x')
        ttk.Label(select, text='Emulador').pack(side='left', padx=(0, 15))
        self.selector = ttk.Combobox(select, textvariable=self.emulator, values=['Cemu', 'Dolphin'], state='disabled', width=16)
        self.selector.pack(side='left')
        self.selector.bind('<<ComboboxSelected>>', self.change_emulator)
        ttk.Label(select, textvariable=self.game, foreground='#aab5c7').pack(side='left', padx=14)
        modes = ttk.Frame(frame)
        modes.pack(fill='x', pady=(12, 12))
        self.play = ttk.Radiobutton(modes, text='Jugar', variable=self.mode, value='game', command=self.change_mode)
        self.play.pack(side='left')
        self.test = ttk.Radiobutton(modes, text='Probar mando', variable=self.mode, value='test', command=self.change_mode)
        self.test.pack(side='left', padx=(12, 0))
        ttk.Label(frame, textvariable=self.connection, font=('Segoe UI', 13, 'bold'), foreground='#c7f464').pack(anchor='w', pady=(4, 5))
        ttk.Label(frame, textvariable=self.detail, wraplength=490).pack(anchor='w')
        ttk.Label(frame, textvariable=self.buttons, font=('Consolas', 12), foreground='#8eb6ff', wraplength=490).pack(anchor='w', pady=(12, 12))
        self.install = ttk.Button(frame, text='Instalar perfiles del emulador', command=lambda: self.command('profiles', {}))
        self.install.pack(anchor='w')
        ttk.Label(frame, textvariable=self.path, foreground='#aab5c7', wraplength=490, font=('Segoe UI', 9)).pack(anchor='w', pady=(8, 0))
        ttk.Label(frame, textvariable=self.notice, wraplength=490, foreground='#f2ce71').pack(anchor='w', pady=(8, 0))
        footer = ttk.Frame(frame)
        footer.pack(side='bottom', fill='x', pady=(14, 0))
        ttk.Button(footer, text='Minimizar', command=root.iconify).pack(side='left')
        self.stop = ttk.Button(footer, text='Detener y salir', command=self.close)
        self.stop.pack(side='right')
        ttk.Label(frame, text='Minimiza para seguir jugando. Cerrar el panel detiene el mando.',
                  foreground='#aab5c7', font=('Segoe UI', 9), wraplength=490).pack(side='bottom', anchor='w', pady=(12, 0))
        self.enable(False)
        if start:
            self.worker.start()
            root.after(80, self.poll)

    def enable(self, enabled):
        state = 'normal' if enabled else 'disabled'
        for widget in (self.play, self.test, self.install, self.copy_ip, self.copy_code):
            widget.configure(state=state)
        self.selector.configure(state='readonly' if enabled else 'disabled')

    def copy(self, value):
        self.root.clipboard_clear()
        self.root.clipboard_append(value)
        self.notice.set('Copiado.')

    def show_bootstrap(self, data):
        self.emulators = data['emulators']
        self.addresses = [urlsplit(url).netloc.removesuffix(':8765') for url in data['urls']]
        self.network.configure(values=self.addresses, state='readonly' if self.addresses else 'disabled')
        self.ip.set(self.addresses[0] if self.addresses else 'Sin red local')
        code = data['pairCode']
        self.code.set(code[:3] + ' ' + code[3:])
        self.show_emulator(data['emulator'])
        self.enable(True)

    def show_emulator(self, selected):
        self.selected = selected
        self.emulator.set('Dolphin' if selected == 'dolphin' else 'Cemu')
        self.game.set('Melee / Brawl' if selected == 'dolphin' else 'Smash de Wii U')
        info = self.emulators.get(selected, {})
        self.path.set('Perfiles: ' + info['profilesPath'] if info.get('profilesPath') else info.get('error', ''))

    def show_status(self, data):
        if not self.busy:
            self.show_emulator(data['emulator'])
            self.mode.set(data['mode'])
        title, detail = status_text(data)
        self.connection.set(title)
        self.detail.set(detail)
        self.buttons.set('  '.join(NAMES.get(key, key) for key in data['buttons']) or 'Sin pulsaciones')

    def command(self, name, body):
        self.busy = True
        self.enable(False)
        self.notice.set('Instalando perfiles…' if name == 'profiles' else 'Aplicando cambio…')
        self.worker.submit(name, body)

    def change_emulator(self, _event=None):
        self.command('emulator', {'emulator': self.emulator.get().lower()})

    def change_mode(self):
        self.command('mode', {'mode': self.mode.get()})

    def handle(self, kind, data):
        if kind == 'stopped':
            self.root.destroy()
            return
        if self.closing:
            return
        if kind == 'bootstrap':
            self.show_bootstrap(data)
        elif kind in {'status', 'emulator', 'mode'}:
            if kind != 'status':
                self.busy = False
                self.notice.set('Listo.')
                self.enable(True)
            self.show_status(data)
        elif kind == 'profiles':
            self.busy = False
            self.enable(True)
            slots = 'los puertos GameCube 1 y 2' if self.selected == 'dolphin' else 'Controller 1 y Controller 2'
            self.notice.set(f'Perfiles instalados. Carga SmashPad-P1-Teclado y SmashPad-P2-Android en {slots}.')
        elif kind in {'error', 'fatal', 'offline'}:
            self.busy = False
            self.notice.set(data)
            if kind in {'fatal', 'offline'}:
                self.connection.set('Servidor desconectado' if kind == 'offline' else 'No se pudo iniciar')
                self.detail.set('Cierra el panel y vuelve a abrir INICIAR.cmd.')
                self.enable(False)
            else:
                self.enable(True)

    def poll(self):
        try:
            while True:
                kind, data = self.worker.events.get_nowait()
                self.handle(kind, data)
                if kind == 'stopped':
                    return
        except Empty:
            pass
        if self.root.winfo_exists():
            self.root.after(80, self.poll)

    def close(self):
        if self.closing:
            return
        self.closing = True
        self.enable(False)
        self.stop.configure(state='disabled')
        self.connection.set('Deteniendo y liberando las teclas…')
        if not self.worker.thread or not self.worker.thread.is_alive():
            self.root.destroy()
            return
        self.worker.submit('stop')


def main():
    root = tk.Tk()
    DesktopPanel(root)
    root.mainloop()


if __name__ == '__main__':
    main()
