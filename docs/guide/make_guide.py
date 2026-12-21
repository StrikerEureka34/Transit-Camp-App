"""
Makes docs/User guide.pdf from guide.html, using Microsoft Edge (part of Windows).

    venv\\Scripts\\python docs/guide/make_guide.py
"""
import os
import pathlib
import subprocess
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
PDF = HERE.parent / 'User guide.pdf'

edge = next(p for root in ('ProgramFiles(x86)', 'ProgramFiles')
            if (p := pathlib.Path(os.environ[root], 'Microsoft/Edge/Application/msedge.exe')).exists())
PDF.unlink(missing_ok=True)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
    subprocess.run([edge, '--headless', '--disable-gpu', f'--user-data-dir={profile}', '--no-pdf-header-footer',
                    f'--print-to-pdf={PDF}', (HERE / 'guide.html').as_uri()], check=True, timeout=90, capture_output=True)
print(PDF, PDF.stat().st_size // 1024, 'KB')
