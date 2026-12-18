# PyInstaller onedir: desktop and console share the same bundled runtime.
from pathlib import Path
import sys
from PyInstaller.utils.hooks import copy_metadata

root = Path(SPECPATH).parent
data = [(str(root / folder), folder) for folder in ('web', 'profiles')]
for filename in ('INICIAR.cmd', 'CONSOLA.cmd', 'DETENER.cmd', 'PERMITIR-RED.cmd', 'permitir-red.ps1'):
    data.append((str(root / filename), '.'))
data.append((str(root / 'packaging/README-WINDOWS.txt'), '.'))
data.append((str(root / 'releases/SmashPad-Android.apk'), 'releases'))
data.append((str(root / 'releases/SmashPad-Android.apk.sha256'), 'releases'))
data.append((str(Path(sys.base_prefix) / 'LICENSE.txt'), 'licenses/python'))
data += copy_metadata('aiohttp', recursive=True)
data += copy_metadata('qrcode', recursive=True)

analysis = Analysis([str(root / 'launcher.py')], pathex=[str(root)],
    binaries=[], datas=data, hiddenimports=[], hookspath=[],
    runtime_hooks=[], excludes=[], noarchive=False)
archive = PYZ(analysis.pure)
desktop = EXE(archive, analysis.scripts, [], exclude_binaries=True,
    name='SmashPad', console=False, debug=False, strip=False, upx=False,
    contents_directory='.')
console = EXE(archive, analysis.scripts, [], exclude_binaries=True,
    name='SmashPad-Consola', console=True, debug=False, strip=False, upx=False,
    contents_directory='.')
bundle = COLLECT(desktop, console, analysis.binaries, analysis.datas,
    strip=False, upx=False, name='SmashPad-Windows')
