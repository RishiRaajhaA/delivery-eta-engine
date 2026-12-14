"""Check syntax against 3.10 and declared pins against both supported versions.

This does not replace actually running the suite on each interpreter.
"""
import ast
import importlib.metadata
import json
import platform
from pathlib import Path

from packaging.specifiers import SpecifierSet

ROOT = Path(__file__).resolve().parents[2]


def verify():
    sources = sorted((ROOT / 'module_2_backend').rglob('*.py'))
    for path in sources:
        ast.parse(path.read_text(encoding='utf-8'), filename=str(path), feature_version=(3, 10))
    packages = {}
    for line in (ROOT / 'module_2_backend/requirements-lock.txt').read_text().splitlines():
        name, version = line.split('==')
        installed = importlib.metadata.distribution(name)
        if installed.version != version:
            raise RuntimeError(f'{name}: expected {version}, installed {installed.version}')
        python_requirement = installed.metadata.get('Requires-Python', '')
        for python in ('3.10.11', '3.11.11'):
            if python not in SpecifierSet(python_requirement):
                raise RuntimeError(f'{name}=={version} does not declare support for {python}')
        packages[name] = {'version': version, 'requires_python': python_requirement}
    return {'tested_interpreter': platform.python_version(),
            'syntax_target': '3.10', 'final_integration_target': '3.11',
            'source_files_checked': len(sources), 'packages': packages,
            'scope': 'syntax and installed package metadata; not model artifact verification'}


if __name__ == '__main__':
    print(json.dumps(verify(), indent=2))
