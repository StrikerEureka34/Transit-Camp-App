"""
Builds the ZIP to hand over: a ready-made Windows program.
The other laptop needs no Python, no internet and no setup.

    venv\\Scripts\\python -m pip install pyinstaller        (once, needs internet)
    venv\\Scripts\\python build_zip.py

The finished program is run once before it is zipped. If anything is missing, no ZIP is made.
The ZIP never contains records: the app makes its own empty data folder on first start.
"""
import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(ROOT, 'build')
NAME = 'Transit Camp'
FOLDER = os.path.join(BUILD, 'dist', NAME)


def make_icon(path):
    from PIL import Image, ImageDraw, ImageFont
    icon = Image.new('RGB', (256, 256), '#437353')
    ImageDraw.Draw(icon).text((128, 128), 'TC', 'white', ImageFont.truetype('arialbd.ttf', 140), anchor='mm')
    icon.save(path, sizes=[(n, n) for n in (16, 32, 48, 256)])


def build():
    shutil.rmtree(BUILD, ignore_errors=True)
    os.makedirs(BUILD)
    icon = os.path.join(BUILD, 'icon.ico')
    make_icon(icon)
    subprocess.run([
        sys.executable, '-m', 'PyInstaller', os.path.join(ROOT, 'app', 'main.py'),
        '--name', NAME, '--onedir', '--windowed', '--noconfirm', '--log-level', 'WARN', '--icon', icon,
        '--paths', ROOT, '--collect-data', 'customtkinter', '--collect-data', 'barcode',
        '--exclude-module', 'numpy', '--exclude-module', 'cv2',
        '--distpath', os.path.join(BUILD, 'dist'), '--workpath', os.path.join(BUILD, 'work'), '--specpath', BUILD,
    ], check=True, cwd=ROOT)


def check():
    """Try the program the way the other laptop will: with no Python to be found."""
    windows = os.environ['SystemRoot']
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('PYTHON', 'VIRTUAL_ENV', 'TCL', 'TK'))}
    env['PATH'] = f'{windows}\\System32;{windows}'
    result = subprocess.run([os.path.join(FOLDER, f'{NAME}.exe'), '--check'], env=env, cwd=windows, timeout=180)
    data = os.path.join(FOLDER, 'data')
    if result.returncode:
        log = os.path.join(data, 'error_log.txt')
        sys.exit("The finished program does not work. No ZIP was made.\n"
                 + (open(log, encoding='utf-8').read() if os.path.exists(log) else ''))
    shutil.rmtree(data)         # what the check made


def make_zip() -> str:
    sys.path.insert(0, ROOT)
    version = next(line.split('"')[1] for line in open(os.path.join(ROOT, 'app', 'config.py'), encoding='utf-8')
                   if line.startswith('APP_VERSION'))
    for source, name in (('INSTALL.txt', 'READ ME FIRST.txt'), ('TROUBLESHOOTING.md', 'Troubleshooting.txt')):
        shutil.copy(os.path.join(ROOT, source), os.path.join(FOLDER, name))
    path = os.path.join(ROOT, f'TransitCamp_v{version}.zip')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for folder, _, files in os.walk(FOLDER):
            for name in files:
                full = os.path.join(folder, name)
                z.write(full, os.path.relpath(full, os.path.dirname(FOLDER)))
        private = [n for n in z.namelist() if '/data/' in n and '_internal' not in n or n.endswith(('.db', '.keyfile'))]
    if private:
        os.remove(path)
        sys.exit(f"Stopped: private files would have been included: {private}")
    return path


if __name__ == '__main__':
    print("1 of 3  Building the program")
    build()
    print("2 of 3  Trying it out")
    check()
    print("3 of 3  Making the ZIP")
    done = make_zip()
    print(f"\nReady: {done}  ({os.path.getsize(done) / 1024 / 1024:.0f} MB)")
