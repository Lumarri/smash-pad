import configparser
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import dolphin_profiles as dolphin
from input_bridge import KEYS


def read_ini(path):
    result = configparser.ConfigParser(interpolation=None)
    result.optionxform = str
    result.read(path, encoding='utf-8-sig')
    return result


class DolphinProfileTests(unittest.TestCase):
    def test_installed_profiles_do_not_modify_active_settings_and_keep_custom_copies(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = root / 'Config'
            config.mkdir()
            active = config / 'GCPadNew.ini'
            active.write_bytes(b'[GCPad1]\nButtons/A = Z\n')
            files = dolphin.install_profiles(root)
            self.assertEqual(len(files), 2)
            self.assertEqual(active.read_bytes(), b'[GCPad1]\nButtons/A = Z\n')
            self.assertTrue(all(Path(p).parent == config / 'Profiles/GCPad' for p in files))
            customized = Path(files[1])
            customized.write_bytes(b'[Profile]\nButtons/A = custom\n')
            dolphin.install_profiles(root)
            backup = list(customized.parent.glob(customized.name + '.*.bak'))
            self.assertEqual(len(backup), 1)
            self.assertEqual(backup[0].read_bytes(), b'[Profile]\nButtons/A = custom\n')

    def test_activation_preserves_other_players_options_and_exact_original_backups(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(dolphin, '_ensure_dolphin_closed'):
            root = Path(folder)
            config = root / 'Config'
            config.mkdir()
            old_pad = b'# custom pad file\r\n[GCPad1]\r\nButtons/A = Z\r\n[GCPad3]\r\nDevice = real pad\r\nButtons/A = `Button 1`\r\n'
            old_main = b'[Core]\r\nCPUThread = True\r\nSIDevice1 = 0\r\nSIDevice2 = 12\r\n[General]\r\nISOPath0 = D:/Games\r\n'
            (config / 'GCPadNew.ini').write_bytes(old_pad)
            (config / 'Dolphin.ini').write_bytes(old_main)
            result = dolphin.activate_profiles(root)
            backups = {Path(p).name.split('.ini.')[0]: Path(p).read_bytes() for p in result['backups']}
            self.assertEqual(backups, {'GCPadNew': old_pad, 'Dolphin': old_main})
            pads = read_ini(config / 'GCPadNew.ini')
            self.assertEqual(pads['GCPad1']['Buttons/A'], '`J`')
            self.assertEqual(pads['GCPad2']['Buttons/A'], '`T`')
            self.assertEqual(pads['GCPad3']['Device'], 'real pad')
            self.assertEqual(pads['GCPad3']['Buttons/A'], '`Button 1`')
            main = read_ini(config / 'Dolphin.ini')
            self.assertEqual(main['Core']['SIDevice0'], '6')
            self.assertEqual(main['Core']['SIDevice1'], '6')
            self.assertEqual(main['Core']['SIDevice2'], '12')
            self.assertEqual(main['Core']['CPUThread'], 'True')
            self.assertEqual(main['General']['ISOPath0'], 'D:/Games')
            self.assertEqual(dolphin.activate_profiles(root)['backups'], [])

    def test_activation_refuses_an_open_emulator_before_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch.object(dolphin, '_ensure_dolphin_closed', side_effect=RuntimeError('Cierra Dolphin')):
                with self.assertRaises(RuntimeError):
                    dolphin.activate_profiles(root)
            self.assertEqual(list(root.iterdir()), [])

    def test_windows_user_directory_precedence(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            exe = root / 'Dolphin.exe'
            exe.touch()
            documents = root / 'Documents'
            documents.mkdir()
            legacy = documents / 'Dolphin Emulator'
            roaming = root / 'Roaming'
            custom = root / 'Custom'
            with patch.dict(os.environ, {'APPDATA': str(roaming), 'DOLPHIN_USER_DIR': ''}), \
                 patch.object(dolphin, '_documents_directory', return_value=documents), \
                 patch.object(dolphin, '_windows_registry', return_value=(False, '')):
                self.assertEqual(dolphin.dolphin_directory(exe), roaming / 'Dolphin Emulator')
                legacy.mkdir()
                self.assertEqual(dolphin.dolphin_directory(exe), legacy)
                with patch.object(dolphin, '_windows_registry', return_value=(False, str(custom))):
                    self.assertEqual(dolphin.dolphin_directory(exe), custom)
                    (root / 'portable.txt').touch()
                    self.assertEqual(dolphin.dolphin_directory(exe), root / 'User')
                (root / 'portable.txt').unlink()
                with patch.object(dolphin, '_windows_registry', return_value=(True, str(custom))):
                    self.assertEqual(dolphin.dolphin_directory(exe), root / 'User')
                with patch.dict(os.environ, {'DOLPHIN_USER_DIR': str(custom)}):
                    self.assertEqual(dolphin.dolphin_directory(exe), custom)

    def test_player_bindings_are_disjoint_and_align_with_cemu(self):
        player_keys = []
        for index, filename in enumerate(dolphin.PROFILE_NAMES, start=1):
            profile = read_ini(dolphin.ROOT / 'profiles/dolphin' / filename)['Profile']
            self.assertEqual(profile['Device'], 'DInput/0/Keyboard Mouse')
            bindings = {value.strip('`') for key, value in profile.items()
                        if key != 'Device' and not key.endswith('/Range')}
            player_keys.append(bindings)
            cemu = ET.parse(dolphin.ROOT / 'profiles/cemu' / filename.replace('.ini', '.xml'))
            cemu_keys = {int(node.findtext('button')) for node in cemu.findall('./controller/mappings/entry')}
            aliases = {'SPACE': 32, 'RETURN': 13, 'UP': 38, 'DOWN': 40, 'LEFT': 37, 'RIGHT': 39}
            dolphin_keys = {aliases[key] if key in aliases else ord(key)
                            for key in bindings - {'LSHIFT', 'C'}}
            self.assertEqual(dolphin_keys, cemu_keys)
        self.assertFalse(player_keys[0] & player_keys[1])

    def test_android_dinput_names_match_injected_scan_codes(self):
        profile = read_ini(dolphin.ROOT / 'profiles/dolphin/SmashPad-P2-Android.ini')['Profile']
        controls = {'a': ('Buttons/A', 'T', 0x14), 'b': ('Buttons/B', 'Y', 0x15),
                    'x': ('Buttons/X', 'G', 0x22), 'y': ('Buttons/Y', 'B', 0x30),
                    'l': ('Triggers/L', 'H', 0x23), 'r': ('Triggers/R', 'N', 0x31),
                    'z': ('Buttons/Z', 'R', 0x13), 'start': ('Buttons/Start', 'V', 0x2F),
                    'walk': ('Main Stick/Modifier', 'C', 0x2E),
                    'c_up': ('C-Stick/Up', 'E', 0x12), 'c_down': ('C-Stick/Down', 'F', 0x21),
                    'c_left': ('C-Stick/Left', 'Q', 0x10), 'c_right': ('C-Stick/Right', 'X', 0x2D)}
        for action, (control, name, scan) in controls.items():
            self.assertEqual(profile[control], f'`{name}`', action)
            self.assertEqual(KEYS[action], (scan, False), action)
        for action, scan in [('up', 0x48), ('down', 0x50), ('left', 0x4B), ('right', 0x4D)]:
            self.assertEqual(profile[f'Main Stick/{action.title()}'], f'`{action.upper()}`')
            self.assertEqual(KEYS[action], (scan, True))


if __name__ == '__main__':
    unittest.main()
