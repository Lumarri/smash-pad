"""Build the complete portable ZIP after the Android APK has been compiled."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parent.parent
VERSION = '1.1.0'


def main():
    if sys.platform != 'win32':
        raise SystemExit('El paquete de Windows se compila en Windows.')
    apk = ROOT / 'releases/SmashPad-Android.apk'
    if not apk.is_file():
        raise SystemExit('Compila o descarga el APK y guárdalo en releases/SmashPad-Android.apk.')
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm',
                    '--distpath', str(ROOT / 'dist'), '--workpath', str(ROOT / 'build/windows'),
                    str(ROOT / 'packaging/windows.spec')], cwd=ROOT, check=True)
    bundle = ROOT / 'dist/SmashPad-Windows'
    source = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    info = {'version': VERSION, 'source_commit': source,
            'android_apk_sha256': hashlib.sha256(apk.read_bytes()).hexdigest()}
    (bundle / 'BUILD-INFO.json').write_text(json.dumps(info, indent=2) + '\n', encoding='utf-8')
    output = ROOT / f'releases/SmashPad-Windows-Portable-v{VERSION}.zip'
    files = sorted(path for path in bundle.rglob('*') if path.is_file()
                   and '.runtime' not in path.relative_to(bundle).parts)
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in files:
            archive.write(path, (Path('SmashPad-Windows') / path.relative_to(bundle)).as_posix())
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_name(output.name + '.sha256').write_text(digest + '  ' + output.name + '\n', encoding='ascii')
    print(json.dumps({'zip': str(output), 'bytes': output.stat().st_size, 'files': len(files), 'sha256': digest}), flush=True)


if __name__ == '__main__':
    main()
