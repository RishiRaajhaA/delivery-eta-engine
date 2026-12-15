"""Isolated Docker-only resolution/test gate; never changes the host environment."""
import ast
import json
import os
from pathlib import Path
import subprocess
import sys


if __name__ == '__main__':
    if not Path('/.dockerenv').exists():
        raise SystemExit('Run inside the documented isolated Python 3.11 container')
    evidence = Path('/evidence')
    if not Path('/opt/runtime/bin/python').exists():
        subprocess.run([sys.executable, '-m', 'venv', '/opt/runtime'], check=True)
    python = '/opt/runtime/bin/python'
    subprocess.run([python, '-m', 'pip', 'install', '--disable-pip-version-check',
                    '-r', 'module_2_backend/requirements-integration-py311.in'], check=True)
    subprocess.run([python, '-m', 'pip', 'check'], check=True)
    lock = subprocess.check_output([python, '-m', 'pip', 'freeze'], text=True)
    (evidence/'requirements-integration-py311.lock').write_text(
        '# PROPOSED combined Python 3.11 lock; not proof of trained artifact compatibility.\n'+lock)
    for path in Path('module_2_backend').rglob('*.py'):
        ast.parse(path.read_text(encoding='utf-8'), feature_version=(3, 10))
    subprocess.run([python, '-c', 'import module_1_ml.inference.predict; import module_2_backend.api.main; print("Both inference and backend imports passed")'], check=True)
    subprocess.run([python, '-m', 'pytest', 'module_2_backend/tests', '-q', '-p', 'no:cacheprovider',
                    '--junitxml=/evidence/backend311.xml'], check=True)
    (evidence/'runtime.json').write_text(json.dumps({
        'python': sys.version.split()[0], 'backend_tests': 'passed; see backend311.xml',
        'pip_check': 'passed', 'member1_inference_import': 'passed',
        'real_artifact_loading': 'BLOCKED: no learned binaries',
        'training_environment_identity': 'published requirements only; final artifact provenance pending'
    }, indent=2))
