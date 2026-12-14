"""Run the backend suite on isolated Python 3.11 without changing host Python."""
import os
import subprocess
import sys
from pathlib import Path

if __name__ == '__main__':
    if not Path('/.dockerenv').exists():
        raise SystemExit('Use docker compose --profile compatibility run --rm compatibility')
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--disable-pip-version-check',
                    '-r', 'module_2_backend/requirements-lock.txt'], check=True)
    subprocess.run([sys.executable, 'module_2_backend/scripts/verify_python.py'], check=True)
    subprocess.run([sys.executable, '-m', 'pip', 'check'], check=True)
    subprocess.run([sys.executable, '-m', 'pytest', 'module_2_backend/tests', '-q',
                    '-p', 'no:cacheprovider'], check=True)
