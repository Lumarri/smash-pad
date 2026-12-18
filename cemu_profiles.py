"""Cemu 2.x controller profiles with Windows virtual-key bindings."""
from __future__ import annotations

from datetime import datetime
from functools import lru_cache
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent


@lru_cache(maxsize=1)
def cemu_executable() -> Path | None:
    candidates = [os.environ.get('CEMU_EXE', '')]
    known = ROOT / '.runtime/cemu-path.json'
    try:
        candidates.append(json.loads(known.read_text(encoding='utf-8'))['executable'])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    for path in candidates:
        if path and Path(path).is_file() and Path(path).name.lower() == 'cemu.exe':
            return Path(path)
    if os.name == 'nt':
        script = """
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
$taskShell = New-Object -ComObject WScript.Shell
$taskDesktop = [Environment]::GetFolderPath('Desktop')
@(Get-ChildItem -LiteralPath $taskDesktop -Filter '*Cemu*.lnk' -ErrorAction SilentlyContinue |
  ForEach-Object { $taskShell.CreateShortcut($_.FullName).TargetPath }) | ConvertTo-Json -Compress
"""
        try:
            result = subprocess.run(['powershell.exe', '-NoProfile', '-Command', script],
                                    capture_output=True, encoding='utf-8', timeout=6,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
            targets = json.loads(result.stdout)
            if isinstance(targets, str):
                targets = [targets]
            for value in targets or []:
                path = Path(value)
                if path.is_file() and path.name.lower() == 'cemu.exe':
                    known.parent.mkdir(exist_ok=True)
                    known.write_text(json.dumps({'executable': str(path)}), encoding='utf-8')
                    return path
        except (OSError, ValueError, TypeError, subprocess.TimeoutExpired):
            pass
    return None


def cemu_directory(executable: Path | None = None) -> Path:
    executable = executable or cemu_executable()
    if executable is not None:
        directory = executable.parent
        if (directory / 'portable').is_dir():
            return directory / 'portable'
        if (directory / 'settings.xml').is_file():
            return directory
    return Path(os.environ.get('APPDATA', str(Path.home() / 'AppData/Roaming'))) / 'Cemu'


def preserved_copy(source: Path, output: Path) -> Path | None:
    backup = None
    if output.exists() and output.read_bytes() != source.read_bytes():
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        backup = output.with_name(f'{output.name}.{stamp}.bak')
        shutil.copy2(output, backup)
    shutil.copy2(source, output)
    return backup


def install_profiles(destination: Path | None = None) -> list[str]:
    target = (destination or cemu_directory()) / 'controllerProfiles'
    target.mkdir(parents=True, exist_ok=True)
    files = []
    for source in sorted((ROOT / 'profiles/cemu').glob('*.xml')):
        output = target / source.name
        preserved_copy(source, output)
        files.append(str(output))
    return files


def activate_profiles(destination: Path | None = None) -> dict:
    """Activate both slots while Cemu is closed; preserve the previous active XML."""
    files = install_profiles(destination)
    backups = []
    active = []
    for index, filename in enumerate(files):
        source = Path(filename)
        output = source.with_name(f'controller{index}.xml')
        backup = preserved_copy(source, output)
        if backup:
            backups.append(str(backup))
        active.append(str(output))
    return {'profiles': files, 'active': active, 'backups': backups}
