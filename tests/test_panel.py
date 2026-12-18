import asyncio
from queue import Empty
import unittest

from aiohttp.test_utils import TestServer

from app import create_app, STATE_KEY
from panel_client import LocalAPI, PanelWorker, PanelError


class Sink:
    def __init__(self):
        self.held = set()
    def set_emulator(self, emulator):
        self.release()
    def foreground(self):
        return False, 'test.exe'
    def apply(self, actions):
        self.held = set(actions)
    def release(self):
        self.held.clear()


class PanelIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.app = create_app(Sink(), 'panel-test-token', port=0, addresses=['127.0.0.1'])
        self.server = TestServer(self.app, host='127.0.0.1')
        await self.server.start_server()
        self.app[STATE_KEY].port = self.server.port
        self.api = LocalAPI(str(self.server.make_url('/')))
        self.worker = None

    async def asyncTearDown(self):
        if self.worker and self.worker.thread.is_alive():
            self.worker.submit('stop')
            await asyncio.to_thread(self.worker.thread.join, 3)
        await self.server.close()

    async def event(self, expected):
        deadline = asyncio.get_running_loop().time() + 5
        while asyncio.get_running_loop().time() < deadline:
            try:
                kind, value = self.worker.events.get_nowait()
                if kind in {'fatal', 'error', 'offline'}:
                    self.fail(value)
                if kind == expected:
                    return value
            except Empty:
                pass
            await asyncio.sleep(.02)
        self.fail(f'No panel event: {expected}')

    async def test_native_worker_uses_existing_server_changes_emulator_and_stops(self):
        self.worker = PanelWorker(self.api, start_server=False)
        self.worker.start()
        data = await self.event('bootstrap')
        self.assertEqual(data['pairCode'], self.app[STATE_KEY].pair_code)
        self.assertIsNone(self.worker.server_thread)
        self.worker.submit('emulator', {'emulator': 'dolphin'})
        self.assertEqual((await self.event('emulator'))['emulator'], 'dolphin')
        self.worker.submit('mode', {'mode': 'test'})
        self.assertEqual((await self.event('mode'))['mode'], 'test')
        self.assertEqual((await self.event('status'))['mode'], 'test')
        self.worker.submit('stop')
        await self.event('stopped')
        await asyncio.to_thread(self.worker.thread.join, 2)
        self.assertFalse(self.worker.thread.is_alive())
        await asyncio.wait_for(self.app[STATE_KEY].stop.wait(), 2)
        self.assertTrue(self.app[STATE_KEY].stop.is_set())

    async def test_control_requests_require_bootstrap_token_and_show_server_errors(self):
        with self.assertRaises(PanelError):
            await asyncio.to_thread(self.api.request, 'api/emulator', {'emulator': 'dolphin'})
        await asyncio.to_thread(self.api.bootstrap)
        with self.assertRaises(PanelError):
            await asyncio.to_thread(self.api.request, 'api/emulator', {'emulator': 'invalid'})
        self.assertEqual(self.app[STATE_KEY].emulator, 'cemu')


class WidgetTests(unittest.TestCase):
    def test_native_controls_state_commands_and_shutdown(self):
        import tkinter as tk
        from desktop_panel import DesktopPanel
        root = tk.Tk()
        root.withdraw()
        worker = PanelWorker(start_server=False)
        panel = DesktopPanel(root, worker, start=False)
        try:
            panel.show_bootstrap({'pairCode': '123456', 'emulator': 'cemu',
                'urls': ['http://10.30.31.61:8765/pad#token'],
                'emulators': {'cemu': {'profilesPath': 'C:/Cemu/controllerProfiles'},
                              'dolphin': {'profilesPath': 'C:/Dolphin/Config/Profiles/GCPad'}}})
            self.assertEqual(panel.ip.get(), '10.30.31.61')
            self.assertEqual(panel.code.get(), '123 456')
            panel.emulator.set('Dolphin')
            panel.change_emulator()
            self.assertEqual(worker.commands.get_nowait(), ('emulator', {'emulator': 'dolphin'}))
            panel.handle('emulator', {'connected': True, 'fresh': True, 'emulator': 'dolphin',
                'mode': 'game', 'active': False, 'error': '', 'buttons': ['a', 'c_up']})
            self.assertIn('Dolphin', panel.detail.get())
            self.assertIn('C ↑', panel.buttons.get())
            self.assertIn('Dolphin', panel.path.get())
            self.assertEqual(str(panel.selector['state']), 'readonly')
            panel.test.invoke()
            self.assertEqual(worker.commands.get_nowait(), ('mode', {'mode': 'test'}))
            panel.handle('mode', {'connected': True, 'fresh': True, 'emulator': 'dolphin',
                'mode': 'test', 'active': False, 'error': '', 'buttons': []})
            self.assertIn('modo prueba', panel.connection.get())
            panel.handle('profiles', {'files': ['one', 'two']})
            self.assertIn('puertos GameCube 1 y 2', panel.notice.get())
            root.deiconify()
            root.update()
            for widget in (panel.selector, panel.network, panel.stop, panel.install):
                self.assertGreater(widget.winfo_height(), 1, str(widget))
                self.assertLessEqual(widget.winfo_rooty() - root.winfo_rooty() + widget.winfo_height(), root.winfo_height())
        finally:
            root.destroy()


if __name__ == '__main__':
    unittest.main()
