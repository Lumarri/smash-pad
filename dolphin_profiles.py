"""Windows Dolphin GameCube profiles for a keyboard and the Android input bridge.

Named profiles can be installed while Dolphin is open. Activate profiles only
while Dolphin is closed so it cannot overwrite the changed configuration.
"""
from __future__ import annotations

import csv
import ctypes
from datetime import datetime
import os
from pathlib import Path
import re
import shutil
import subprocess

from cemu_profiles import preserved_copy

ROOT = Path(__file__).resolve().parent
PROFILE_NAMES = ('SmashPad-P1-Teclado.ini', 'SmashPad-P2-Android.ini')
EXECUTABLE_NAMES = {'dolphin.exe', 'dolphin-emu.exe', 'slippi dolphin.exe', 'ishiiruka.exe'}


def dolphin_executable() -> Path | None:
    """Find an explicitly supplied executable or one available on PATH."""
    candidates = [os.environ.get('DOLPHIN_EXE', '')]
    candidates.extend(shutil.which(name) or '' for name in EXECUTABLE_NAMES)
    for value in candidates:
        if value:
            path = Path(value)
            if path.is_file() and path.name.lower() in EXECUTABLE_NAMES:
                return path
    return None


def _windows_registry() -> tuple[bool, str]:
    if os.name != 'nt':
        return False, ''
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Dolphin Emulator') as key:
            try:
                local = bool(winreg.QueryValueEx(key, 'LocalUserConfig')[0])
            except OSError:
                local = False
            try:
                custom = str(winreg.QueryValueEx(key, 'UserConfigPath')[0])
            except OSError:
                custom = ''
            return local, custom
    except OSError:
        return False, ''


def _documents_directory() -> Path:
    if os.name == 'nt':
        buffer = ctypes.create_unicode_buffer(32768)
        # CSIDL_PERSONAL resolves redirected / OneDrive Documents as Dolphin does.
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buffer) == 0:
            return Path(buffer.value)
    return Path.home() / 'Documents'


def dolphin_directory(executable: Path | None = None) -> Path:
    """Return the Dolphin user-data root, matching Windows SetUserDirectory.

    DOLPHIN_USER_DIR is an explicit override for a Dolphin launched with --user.
    """
    override = os.environ.get('DOLPHIN_USER_DIR', '')
    if override:
        return Path(override).expanduser()
    executable = executable or dolphin_executable()
    directory = executable.parent if executable is not None else None
    local, custom = _windows_registry()
    if directory is not None and ((directory / 'portable.txt').exists() or local):
        return directory / 'User'
    if local and directory is None:
        raise RuntimeError('Dolphin usa una carpeta local. Define DOLPHIN_EXE con su ejecutable.')
    if custom:
        return Path(custom)
    legacy = _documents_directory() / 'Dolphin Emulator'
    if legacy.is_dir():
        return legacy
    roaming = os.environ.get('APPDATA', '')
    if roaming:
        return Path(roaming) / 'Dolphin Emulator'
    if directory is not None:
        return directory / 'User'
    return Path.home() / 'AppData/Roaming/Dolphin Emulator'


def install_profiles(destination: Path | None = None) -> list[str]:
    """Install named profiles, preserving differing existing copies as .bak."""
    target = (destination or dolphin_directory()) / 'Config/Profiles/GCPad'
    target.mkdir(parents=True, exist_ok=True)
    installed = []
    for name in PROFILE_NAMES:
        source = ROOT / 'profiles/dolphin' / name
        output = target / name
        preserved_copy(source, output)
        installed.append(str(output))
    return installed


def _ensure_dolphin_closed() -> None:
    if os.name != 'nt':
        return
    result = subprocess.run(['tasklist.exe', '/FO', 'CSV', '/NH'],
                            capture_output=True, text=True, timeout=6,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError('No se pudo comprobar si Dolphin esta cerrado.')
    if any(row and row[0].lower() in EXECUTABLE_NAMES for row in csv.reader(result.stdout.splitlines())):
        raise RuntimeError('Cierra Dolphin antes de activar los perfiles.')


def _replace_sections(text: str, replacements: dict[str, str]) -> str:
    """Replace only managed sections, retaining all unrelated content."""
    newline = '\r\n' if '\r\n' in text else '\n'
    lines = text.splitlines(keepends=True)
    result = []
    seen = set()
    skipping = False
    for line in lines:
        match = re.match(r'^\[([^\]\r\n]+)\]\s*$', line.rstrip('\r\n'))
        if match:
            section = match.group(1)
            skipping = section in replacements
            if skipping:
                if section not in seen:
                    result.append(replacements[section].replace('\n', newline))
                    seen.add(section)
                continue
        if not skipping:
            result.append(line)
    for section, replacement in replacements.items():
        if section not in seen:
            if result and not result[-1].endswith(('\r', '\n')):
                result.append(newline)
            result.append(replacement.replace('\n', newline))
    return ''.join(result)


def _enable_ports(text: str) -> str:
    newline = '\r\n' if '\r\n' in text else '\n'
    core_match = re.search(r'(?m)^\[Core\][ \t]*\r?$', text)
    values = {'SIDevice0': '6', 'SIDevice1': '6'}
    if core_match:
        next_section = re.search(r'(?m)^\[', text[core_match.end():])
        end = core_match.end() + next_section.start() if next_section else len(text)
        core = text[core_match.start():end]
        for key, value in values.items():
            pattern = rf'(?m)^[ \t]*{key}[ \t]*=.*?(?=\r?$)'
            if re.search(pattern, core):
                core = re.sub(pattern, f'{key} = {value}', core)
            else:
                if not core.endswith(('\r', '\n')):
                    core += newline
                core += f'{key} = {value}{newline}'
        return text[:core_match.start()] + core + text[end:]
    if text and not text.endswith(('\r', '\n')):
        text += newline
    return text + '[Core]' + newline + ''.join(f'{key} = {value}{newline}' for key, value in values.items())


def _write_preserving(output: Path, content: bytes) -> Path | None:
    backup = None
    if output.exists():
        if output.read_bytes() == content:
            return None
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        backup = output.with_name(f'{output.name}.{stamp}.bak')
        shutil.copy2(output, backup)
    output.write_bytes(content)
    return backup


def activate_profiles(destination: Path | None = None) -> dict:
    """Set GameCube ports 1/2 while Dolphin is closed, backing up changed INIs."""
    _ensure_dolphin_closed()
    root = destination or dolphin_directory()
    installed = install_profiles(root)
    config = root / 'Config'
    pad_path = config / 'GCPadNew.ini'
    main_path = config / 'Dolphin.ini'
    # Read both before changing either, so undecodable user configuration is safe.
    pad_text = pad_path.read_bytes().decode('utf-8-sig') if pad_path.exists() else ''
    main_text = main_path.read_bytes().decode('utf-8-sig') if main_path.exists() else ''
    sections = {}
    for index, filename in enumerate(installed, start=1):
        profile = Path(filename).read_text(encoding='utf-8-sig')
        sections[f'GCPad{index}'] = profile.replace('[Profile]', f'[GCPad{index}]', 1)
    backups = []
    for path, content in [(pad_path, _replace_sections(pad_text, sections)),
                          (main_path, _enable_ports(main_text))]:
        backup = _write_preserving(path, content.encode('utf-8'))
        if backup:
            backups.append(str(backup))
    return {'profiles': installed, 'active': [str(pad_path), str(main_path)], 'backups': backups}
