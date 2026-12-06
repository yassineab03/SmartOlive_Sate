"""Offline checks on a clean clone without scientific data or training."""
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / 'ai/research'
for path in (RESEARCH / 'tools').glob('*.py'):
    compile(path.read_text(encoding='utf-8-sig'), str(path), 'exec')
notebooks = sorted(RESEARCH.glob('*.ipynb'))
assert [p.name for p in notebooks] == [
    '01_nettoyage_pretraitement.ipynb', '02_entrainement_resultats.ipynb']
for path in notebooks:
    book = json.loads(path.read_text(encoding='utf-8'))
    code = '\n'.join(c['source'] if isinstance(c['source'], str) else ''.join(c['source'])
                     for c in book['cells'] if c['cell_type'] == 'code')
    assert not re.search(r'^ROOT\s*=\s*Path\.cwd\(\)\s*$', code, re.MULTILINE), path
    for cell in book['cells']:
        if cell['cell_type'] == 'code':
            source = cell['source']
            compile(source if isinstance(source, str) else ''.join(source), str(path), 'exec')
    if path.name.startswith('02'):
        assert re.search(r'^RUN_TRAINING\s*=\s*False\b', code, re.MULTILINE)
print('OK : sources compilables, deux notebooks portables, entraînement désactivé par défaut.')
