"""Copy pinned, provided Member 1 source into ignored audit scratch; never merge."""
import subprocess
from pathlib import Path

REF = 'b52ec95908073331b9faacccd0fc46c5aa7453fa'
ROOT = Path(__file__).resolve().parents[3]
BASE = (ROOT / 'data/audit/member1_snapshot').resolve()
EXTRA = {'data/sample_orders_1k.csv', 'artifacts/model_metadata.json', 'requirements.txt'}

if __name__ == '__main__':
    names = subprocess.check_output(['git','ls-tree','-r','--name-only',REF],cwd=ROOT).decode().splitlines()
    for name in names:
        if name.startswith(('module_1_ml/','contracts/')) or name in EXTRA:
            target = (BASE/name).resolve()
            if not target.is_relative_to(BASE):
                raise ValueError('snapshot path escapes audit directory')
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(subprocess.check_output(['git','show',REF+':'+name],cwd=ROOT))
    print('Pinned source copied to ignored audit scratch; Member 1 code not modified.')
