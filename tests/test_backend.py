import asyncio
import json
import os
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from aiohttp import ClientSession, WSServerHandshakeError
from aiohttp.test_utils import TestClient, TestServer

from app import ROOT, STATE_KEY, create_app, install_profiles
from cemu_profiles import activate_profiles, cemu_directory
from input_bridge import KEYS, WindowsInput


class FakeSink:
    def __init__(self):
        self.held = set()
        self.focused = True
        self.history = []
        self.emulator = 'cemu'

    def set_emulator(self, emulator):
        self.release()
        self.emulator = emulator

    def foreground(self):
        return self.focused, self.emulator + '.exe' if self.focused else "chrome.exe"

    def apply(self, actions):
        if self.held != actions:
            self.history.append(set(actions))
        self.held = set(actions)

    def release(self):
        self.apply(set())


class ServerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.sink = FakeSink()
        self.app = create_app(self.sink, "unit-test-key", port=0, addresses=["192.168.50.2"])
        self.server = TestServer(self.app, host="127.0.0.1")
        await self.server.start_server()
        self.app[STATE_KEY].port = self.server.port
        self.client = TestClient(self.server)
        await self.client.start_server()
        self.auth = {"Authorization": "Bearer unit-test-key"}

    async def asyncTearDown(self):
        await self.client.close()

    async def connect(self):
        socket = await self.client.ws_connect("/ws?key=unit-test-key")
        self.assertEqual((await socket.receive_json())["type"], "ready")
        return socket

    async def send(self, socket, buttons, seq=1):
        await socket.send_json({"type": "state", "buttons": buttons, "seq": seq})
        await socket.send_json({"type": "ping", "t": 1})
        return await socket.receive_json()

    async def test_static_and_bootstrap(self):
        response = await self.client.get("/")
        self.assertEqual(response.status, 200)
        self.assertIn("Smash Pad", await response.text())
        self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
        bootstrap = await (await self.client.get("/api/bootstrap")).json()
        self.assertIn("192.168.50.2", bootstrap["urls"][0])
        qr = await self.client.get("/api/qr?ip=192.168.50.2", headers=self.auth)
        self.assertEqual(qr.status, 200)
        self.assertIn("<svg", await qr.text())

    async def test_cemu_panel_survives_unknown_dolphin_portable_location(self):
        from unittest.mock import patch
        with patch('app.dolphin_directory', side_effect=RuntimeError('Define DOLPHIN_EXE')):
            response = await self.client.get('/api/bootstrap')
            self.assertEqual(response.status, 200)
            data = await response.json()
            self.assertTrue(data['emulators']['cemu']['profilesPath'])
            self.assertEqual(data['emulators']['dolphin']['profilesPath'], '')
            self.assertIn('DOLPHIN_EXE', data['emulators']['dolphin']['error'])

    async def test_auth_origin_and_host(self):
        self.assertEqual((await self.client.get("/api/status")).status, 401)
        self.assertEqual((await self.client.get("/api/status", headers={**self.auth, "Origin": "https://evil.example"})).status, 403)
        self.assertEqual((await self.client.get("/api/bootstrap", headers={"Host": f"evil.example:{self.server.port}"})).status, 403)
        with self.assertRaises(WSServerHandshakeError):
            await self.client.ws_connect("/ws?key=wrong")

    async def test_multi_button_and_release(self):
        socket = await self.connect()
        await self.send(socket, ["right", "a", "x", "c_up"])
        self.assertEqual(self.sink.held, {"right", "a", "x", "c_up"})
        await self.send(socket, ["a"], 2)
        self.assertEqual(self.sink.held, {"a"})
        await socket.close()
        await asyncio.sleep(.03)
        self.assertEqual(self.sink.held, set())

    async def test_focus_loss_releases_and_focus_restore_reapplies(self):
        socket = await self.connect()
        await self.send(socket, ["left", "z"])
        self.sink.focused = False
        await asyncio.sleep(.08)
        self.assertFalse(self.sink.held)
        self.sink.focused = True
        await self.send(socket, ["right"], 2)
        self.assertEqual(self.sink.held, {"right"})

    async def test_deadman_timeout_despite_ping(self):
        socket = await self.connect()
        await self.send(socket, ["a", "up"])
        await asyncio.sleep(1.05)
        await socket.send_json({"type": "ping", "t": 2})
        state = await socket.receive_json()
        self.assertFalse(self.sink.held)
        self.assertFalse(state["fresh"])
        await self.send(socket, ["b"], 2)
        self.assertEqual(self.sink.held, {"b"})

    async def test_test_mode_never_injects(self):
        await self.client.post("/api/mode", json={"mode": "test"}, headers=self.auth)
        socket = await self.connect()
        state = await self.send(socket, ["a", "b"])
        self.assertEqual(state["buttons"], ["a", "b"])
        self.assertFalse(self.sink.held)
        self.assertEqual((await self.client.post("/api/mode", json=[], headers=self.auth)).status, 400)

    async def test_switch_emulator_releases_and_updates_connected_phone(self):
        socket = await self.connect()
        await self.send(socket, ['a', 'right'])
        self.assertTrue(self.sink.held)
        response = await self.client.post('/api/emulator', json={'emulator': 'dolphin'}, headers=self.auth)
        self.assertEqual(response.status, 200)
        self.assertFalse(self.sink.held)
        self.assertFalse((await response.json())['buttons'])
        self.assertEqual(self.sink.emulator, 'dolphin')
        update = await self.send(socket, ['b'], 2)
        self.assertEqual(update['emulator'], 'dolphin')
        self.assertEqual(self.sink.held, {'b'})
        self.assertEqual((await self.client.post('/api/emulator', json={'emulator': 'other'}, headers=self.auth)).status, 400)
        self.assertEqual((await self.client.post('/api/emulator', json={'emulator': []}, headers=self.auth)).status, 400)
        self.assertEqual((await self.client.post('/api/emulator', json={'emulator': 'cemu'})).status, 401)
        self.assertEqual(self.sink.emulator, 'dolphin')

    async def test_installer_uses_selected_emulator(self):
        from unittest.mock import patch
        with patch('app.install_profiles', return_value=['cemu-profile']) as cemu, \
             patch('app.install_dolphin_profiles', return_value=['dolphin-profile']) as dolphin:
            first = await self.client.post('/api/profiles', json={}, headers=self.auth)
            self.assertEqual((await first.json())['files'], ['cemu-profile'])
            await self.client.post('/api/emulator', json={'emulator': 'dolphin'}, headers=self.auth)
            second = await self.client.post('/api/profiles', json={}, headers=self.auth)
            self.assertEqual((await second.json())['files'], ['dolphin-profile'])
            cemu.assert_called_once()
            dolphin.assert_called_once()

    async def test_second_phone_is_busy_without_releasing_first(self):
        first = await self.connect()
        await self.send(first, ["a"])
        second = await self.client.ws_connect("/ws?key=unit-test-key")
        self.assertEqual((await second.receive_json())["type"], "busy")
        self.assertEqual(self.sink.held, {"a"})
        await second.close()

    async def test_invalid_input_closes_and_releases(self):
        socket = await self.connect()
        await self.send(socket, ["a"])
        await socket.send_json({"type": "state", "seq": 2, "buttons": ["ALT+F4"]})
        await socket.receive()
        await asyncio.sleep(.03)
        self.assertFalse(self.sink.held)
        self.assertIsNone(self.app[STATE_KEY].socket)

    async def test_out_of_order_frames_are_ignored(self):
        socket = await self.connect()
        await self.send(socket, ["a"], 5)
        await self.send(socket, ["b"], 4)
        self.assertEqual(self.sink.held, {"a"})

    async def test_android_pairing_code_and_native_client(self):
        code = self.app[STATE_KEY].pair_code
        wrong = '000000' if code != '000000' else '111111'
        rejected = await self.client.post('/api/pair', json={"code": wrong})
        self.assertEqual(rejected.status, 401)
        response = await self.client.post('/api/pair', json={"code": code})
        self.assertEqual(response.status, 200)
        self.assertEqual((await response.json())["token"], 'unit-test-key')
        native = await self.client.ws_connect('/ws?key=unit-test-key', headers={"User-Agent": "SmashPad-Android/1.0 Flutter"})
        self.assertEqual((await native.receive_json())["client"], 'Android · Flutter')
        await native.close()

    async def test_android_pairing_rate_limit(self):
        for _ in range(10):
            response = await self.client.post('/api/pair', json={"code": "invalid"})
            self.assertEqual(response.status, 400)
        response = await self.client.post('/api/pair', json={"code": self.app[STATE_KEY].pair_code})
        self.assertEqual(response.status, 429)

    async def test_cleanup_releases_keys(self):
        socket = await self.connect()
        await self.send(socket, ["r"])
        await self.client.close()
        self.assertFalse(self.sink.held)


class ProfileTests(unittest.TestCase):
    def test_emulator_selection_survives_restart_and_invalid_settings_fall_back(self):
        import app
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder, patch('app.ROOT', Path(folder)):
            self.assertEqual(app.saved_emulator(), 'cemu')
            app.save_emulator('dolphin')
            self.assertEqual(app.saved_emulator(), 'dolphin')
            (Path(folder) / '.runtime/settings.json').write_text('{"emulator": []}', encoding='utf-8')
            self.assertEqual(app.saved_emulator(), 'cemu')

    @unittest.skipUnless(os.name == 'nt', 'Windows foreground process filter')
    def test_only_selected_emulator_accepts_keys(self):
        sink = WindowsInput()
        sink.set_emulator('cemu')
        self.assertTrue(sink.accepts_process('Cemu.exe'))
        self.assertFalse(sink.accepts_process('Dolphin.exe'))
        sink.set_emulator('dolphin')
        self.assertTrue(sink.accepts_process('Dolphin.exe'))
        self.assertFalse(sink.accepts_process('Cemu.exe'))
        self.assertFalse(sink.accepts_process('chrome.exe'))

    def test_install_is_isolated_and_preserves_modified_profile(self):
        with tempfile.TemporaryDirectory() as folder:
            files = install_profiles(Path(folder))
            self.assertEqual(len(files), 2)
            Path(files[0]).write_text("custom settings", encoding="utf-8")
            install_profiles(Path(folder))
            self.assertEqual(len(list(Path(files[0]).parent.glob("*.bak"))), 1)

    def test_players_use_disjoint_cemu_virtual_keys(self):
        keysets = []
        for filename in ["SmashPad-P1-Teclado.xml", "SmashPad-P2-Android.xml"]:
            tree = ET.parse(ROOT / "profiles/cemu" / filename)
            self.assertEqual(tree.findtext('./controller/api'), 'Keyboard')
            self.assertEqual(tree.findtext('./controller/uuid'), 'keyboard')
            keysets.append({int(entry.findtext('button')) for entry in tree.findall('./controller/mappings/entry')})
        self.assertFalse(keysets[0] & keysets[1], keysets[0] & keysets[1])

    def test_active_slots_preserve_previous_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'controllerProfiles'
            target.mkdir()
            original = target / 'controller0.xml'
            original.write_text('previous user configuration', encoding='utf-8')
            result = activate_profiles(Path(folder))
            self.assertEqual(len(result['active']), 2)
            self.assertEqual(Path(result['backups'][0]).read_text(), 'previous user configuration')
            self.assertEqual(ET.parse(target / 'controller0.xml').findtext('type'), 'Wii U GamePad')
            self.assertEqual(ET.parse(target / 'controller1.xml').findtext('type'), 'Wii U Pro Controller')

    def test_cemu_portable_and_legacy_path_rules(self):
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / 'Cemu.exe'
            exe.touch()
            (exe.parent / 'settings.xml').touch()
            self.assertEqual(cemu_directory(exe), exe.parent)
            (exe.parent / 'portable').mkdir()
            self.assertEqual(cemu_directory(exe), exe.parent / 'portable')

    @unittest.skipUnless(os.name == 'nt', 'Windows scan-code mapping')
    def test_android_scan_codes_match_cemu_profile_virtual_keys(self):
        entries = ET.parse(ROOT / 'profiles/cemu/SmashPad-P2-Android.xml').findall('./controller/mappings/entry')
        bindings = {int(node.findtext('mapping')): int(node.findtext('button')) for node in entries}
        expected = {'a': 1, 'b': 2, 'x': 3, 'y': 4, 'l': 5, 'r': 6, 'z': 7,
                    'start': 9, 'up': 18, 'down': 19, 'left': 20, 'right': 21,
                    'c_up': 22, 'c_down': 23, 'c_left': 24, 'c_right': 25}
        user32 = WindowsInput().user32
        for action, mapping in expected.items():
            scan, extended = KEYS[action]
            vk = user32.MapVirtualKeyW(scan | (0xE000 if extended else 0), 3)
            self.assertEqual(bindings[mapping], vk, action)


if __name__ == "__main__":
    unittest.main()
