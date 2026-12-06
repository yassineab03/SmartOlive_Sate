"""Keep notebooks usable from the monorepo root and from ai/research."""
import re

ROOT_CODE = """ROOT = next((p for base in (Path.cwd(), *Path.cwd().parents)
             for p in (base, base / 'ai' / 'research')
             if (p / 'tools' / 'run_multidataset_benchmark.py').is_file()), None)
assert ROOT is not None, 'Ouvrir ce notebook dans le dépôt OliveSmart.'"""

def make_portable(book):
    for cell in book.cells:
        if cell.cell_type == 'code':
            cell.source = re.sub(r'^ROOT\s*=\s*Path\.cwd\(\)\s*$', ROOT_CODE,
                                 cell.source, flags=re.MULTILINE)
            cell.source = cell.source.replace(
                'Ouvrir le notebook depuis la racine SmartOlive_Sate.',
                'Les données doivent être présentes dans ai/research/data.')
    return book

if __name__ == '__main__':
    from pathlib import Path
    import nbformat
    root = Path(__file__).resolve().parents[1]
    for name in ['01_nettoyage_pretraitement.ipynb', '02_entrainement_resultats.ipynb']:
        path = root / name
        nbformat.write(make_portable(nbformat.read(path, as_version=4)), path)
        print('Chemins portables :', name)
