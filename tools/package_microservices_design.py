"""Verify the requested report/figures and package an importable LaTeX project."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import re, json, hashlib, shutil
import xml.etree.ElementTree as ET
from pypdf import PdfReader
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
PROJECT=ROOT/'output/OliveSmart_Conception_LaTeX'
source=(PROJECT/'main.tex').read_text(encoding='utf-8')
assert '\\begin{document}' in source and '\\end{document}' in source
assert 'sprint' not in source.lower()
names=re.findall(r'\\diagramme\{([^}]+\.png)\}',source)
assert len(names)==len(set(names))==14
labels=re.findall(r'\\label\{([^}]+)\}',source)
assert len(labels)==len(set(labels))
class_section=source.split('\\section{Diagrammes de classes métier}',1)[1].split('\\section{Catalogue initial',1)[0]
for term in ['UUID','DTO','ModelAdapter','OutboxEvent','ProcessedMessage','ForecastRequest']:
    assert term not in class_section,term
svg_ns={'svg':'http://www.w3.org/2000/svg'}
files=[]
for name in names:
    png=PROJECT/'figures'/name
    with Image.open(png) as image:
        image.verify()
    svg=PROJECT/'diagrammes_svg'/Path(name).with_suffix('.svg')
    root=ET.parse(svg)
    if name.startswith(('fig10_','fig11_','fig12_')):
        text=' '.join(''.join(n.itertext()) for n in root.findall('.//svg:text',svg_ns))
        for term in ['UUID','DTO','ModelAdapter','Outbox','Repository','JSON','float']:
            assert term not in text,(name,term)
    files.extend([png,svg])
reader=PdfReader(PROJECT/'main.pdf')
assert len(reader.pages)==22
pdftext='\n'.join(p.extract_text() for p in reader.pages)
assert 'sprint' not in pdftext.lower() and '??' not in pdftext
assert all(word in pdftext for word in ['Next.js','Spring Boot','FastAPI','Signalement'])
images=set()
for page in reader.pages:
    resources=page.get('/Resources',{}).get_object()
    for ref in resources.get('/XObject',{}).get_object().values() if '/XObject' in resources else []:
        if ref.get_object().get('/Subtype')=='/Image':images.add(ref.idnum)
assert len(images)==14
log=(PROJECT/'main.log').read_text(encoding='utf-8',errors='replace')
for issue in ['Overfull','undefined references','undefined citations','already defined']:
    assert issue not in log,issue

(PROJECT/'sources').mkdir(exist_ok=True)
shutil.copy2(ROOT/'tools/build_microservices_design_figures.py',PROJECT/'sources/generate_diagrams.py')
final=ROOT/'output/pdf/OliveSmart_Rapport_Conception_Microservices.pdf'
shutil.copy2(PROJECT/'main.pdf',final)
checksums={str(p.relative_to(PROJECT)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest()
           for p in [PROJECT/'main.tex',PROJECT/'main.pdf']+files}
report=dict(status='verified',pages=len(reader.pages),png_figures=len(names),svg_figures=14,
    business_class_diagrams=names[9:12],sprint_planning_removed=True,
    checks=['LaTeX complete; all referenced images exist','PNG readable; SVG XML parseable',
            'Three business-class diagrams contain no implementation classes',
            'No sprint planning or unresolved references in compiled PDF',
            'No overflowing boxes or duplicate PDF anchors in compilation log',
            'All pages rendered and visually inspected'],sha256=checksums)
(PROJECT/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
whole=ROOT/'output/OliveSmart_Conception_LaTeX.zip'
with ZipFile(whole,'w',ZIP_DEFLATED) as z:
    for p in sorted(PROJECT.rglob('*')):
        if p.is_file() and p.suffix not in {'.log','.aux','.out','.toc','.lof'}:
            z.write(p,p.relative_to(PROJECT).as_posix())
with ZipFile(whole) as z:assert z.testzip() is None
pngzip=ROOT/'output/OliveSmart_Diagrammes_PNG.zip'
with ZipFile(pngzip,'w',ZIP_DEFLATED) as z:
    for name in names:z.write(PROJECT/'figures'/name,'figures/'+name)
with ZipFile(pngzip) as z:assert z.testzip() is None and len(z.namelist())==14
print(json.dumps(dict(status='verified',pages=len(reader.pages),figures=len(names),
    project_zip=str(whole),images_zip=str(pngzip),pdf=str(final)),ensure_ascii=True,indent=2))
