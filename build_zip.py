"""
Builds the ZIP to hand over: a ready-made Windows program.
The other laptop needs no Python, no internet and no setup.

    venv\\Scripts\\python -m pip install pyinstaller        (once, needs internet)
    venv\\Scripts\\python build_zip.py

The finished program is run once before it is zipped. If anything is missing, no ZIP is made.
The ZIP never contains records: the app makes its own data folder, and key, on first start.
It does bring start.json: the beds set here in Admin > Beds, and four example people.
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import zipfile
from contextlib import closing
from pathlib import Path

ROOT = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(ROOT, 'build')
NAME = 'Transit Camp'
# two in camp and two gone, so a scan shows both the person's page and Register filled in
START_PEOPLE = ['Demo Arjun Rathore', 'Demo Suresh Patil', 'Demo Imran Khan', 'Demo Dinesh Yadav']
FOLDER = os.path.join(BUILD, 'dist', NAME)


def build():
    shutil.rmtree(BUILD, ignore_errors=True)
    os.makedirs(BUILD)
    subprocess.run([
        sys.executable, '-m', 'PyInstaller', os.path.join(ROOT, 'app', 'main.py'),
        '--name', NAME, '--onedir', '--windowed', '--noconfirm', '--log-level', 'WARN',
        '--icon', os.path.join(ROOT, 'app', 'icon.ico'), '--add-data', os.path.join(ROOT, 'app', 'icon.ico') + ';app',
        '--paths', ROOT, '--collect-data', 'customtkinter', '--collect-data', 'barcode',
        '--exclude-module', 'numpy', '--exclude-module', 'cv2',
        '--distpath', os.path.join(BUILD, 'dist'), '--workpath', os.path.join(BUILD, 'work'), '--specpath', BUILD,
    ], check=True, cwd=ROOT)


def write_start():
    """What a new laptop starts with (see app/demo.py first_start). Bed names and numbers only."""
    start = {'people': START_PEOPLE}
    db = os.path.join(ROOT, 'data', 'transit_camp.db')
    if os.path.exists(db):
        with closing(sqlite3.connect(Path(db).as_uri() + '?mode=ro', uri=True)) as conn:
            saved = conn.execute("SELECT value FROM settings WHERE key = 'buildings'").fetchone()
        if saved:
            start['buildings'] = json.loads(saved[0])
    with open(os.path.join(FOLDER, 'start.json'), 'w', encoding='utf-8') as f:
        json.dump(start, f, indent=1)
    return start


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
    for source, name in (('INSTALL.txt', 'READ ME FIRST.txt'), ('docs/User guide.pdf', 'User guide.pdf')):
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
    beds = write_start().get('buildings')
    print(f"        Beds: {', '.join(f"{b['name']} {b['beds']}" for b in beds) if beds else 'the example camp'}")
    print("2 of 3  Trying it out")
    check()
    print("3 of 3  Making the ZIP")
    done = make_zip()
    print(f"\nReady: {done}  ({os.path.getsize(done) / 1024 / 1024:.0f} MB)")
