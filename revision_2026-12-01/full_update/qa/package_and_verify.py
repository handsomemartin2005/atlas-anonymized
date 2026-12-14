from pathlib import Path
import zipfile,shutil,tempfile,subprocess,json,hashlib,csv,re
import pymupdf
from PIL import Image
from collections import Counter
f=Path(__file__).resolve().parent.parent
q=f/'qa'; src=f/'source'
paper=f/'ATLAS_December_2026_all_RQs.pdf'
zip_path=f/'ATLAS_December_2026_all_RQs_source.zip'
reference=Path(r'C:/Users/A/Downloads/ESEM_26_Atlas (1).zip')
active=[p for p in (src/'Figures').glob('RQ*.pdf')]
assert len(active)==7
with zipfile.ZipFile(reference) as ref:
 for p in active:
  with ref.open('Figures/'+p.with_suffix('.png').name) as fh:
   assert Image.open(fh).size==Image.open(p.with_suffix('.png')).size,(p,Image.open(fh).size,Image.open(p.with_suffix('.png')).size)
stage=q/'ATLAS-style-verified.zip'
with zipfile.ZipFile(zip_path) as old, zipfile.ZipFile(stage,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as out:
 for n in old.namelist():
  if n.startswith('github_refresh_2026-12-01/'):out.writestr(n,old.read(n))
 for p in sorted(src.rglob('*')):
  if not p.is_file() or '__pycache__' in p.parts:continue
  if p.parent==src/'Figures' and p.name not in ('overview.svg','overview.pdf') and not p.name.startswith('RQ'): continue
  out.write(p,'full_update/source/'+p.relative_to(src).as_posix())
 for p in sorted((f/'collection').glob('*.py')):out.write(p,'full_update/collection/'+p.name)
 out.write(f/'README.md','full_update/README.md')
 out.write(q/'main.pdf','full_update/'+paper.name)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory(prefix='atlas-verify-') as tmp:
 root=Path(tmp)
 with zipfile.ZipFile(stage) as z:
  assert z.testzip() is None
  z.extractall(root)
 s=root/'full_update/source'; b=root/'build';b.mkdir()
 compare_paths=[*s.glob('Figures/RQ*'),*s.glob('Tables/*.tex'),*s.glob('Tex/*numbers.tex'),*s.glob('Data/rq*.csv')]
 expected={path:sha(path) for path in compare_paths}
 log=q/'archive-verification.log'
 with log.open('w',encoding='utf-8') as lf:
  for x in ['update_screening','update_implementation','refresh_results','plot_results']:
   subprocess.run(['python',str(s/'scripts'/f'{x}.py')],cwd=s,stdout=lf,stderr=lf,check=True)
  subprocess.run(['latexmk','-pdf','-interaction=nonstopmode','-halt-on-error',f'-outdir={b.as_posix()}','main.tex'],cwd=s,stdout=lf,stderr=lf,check=True)
 differences=[p.relative_to(s).as_posix() for p,v in expected.items() if v!=sha(p)]
 assert not differences,differences
 with pymupdf.open(b/'main.pdf') as new,pymupdf.open(q/'main.pdf') as built:
  assert len(new)==len(built)==17
  for i in range(len(new)):
   assert new[i].get_pixmap().samples==built[i].get_pixmap().samples, i
  pages='\n'.join(page.get_text(sort=True) for page in new)
  texts=['Overall workflow','GitHub search language among','Distinct repositories with each functional','Distinct repositories matching each supplier','First observations of repository','Supplier concentration in tracked']
  for i,t in enumerate(texts,1):assert re.search(f'Figure {i}\\s+{t}',pages),(i,t)
  assert ('??' not in pages)
 shutil.copyfile(q/'main.pdf',paper)
 stage.replace(zip_path)
 print('Verified reproducible outputs:',len(expected),'pages:',len(new) if not new.is_closed else 17)
print('PDF',paper.stat().st_size,'ZIP',zip_path.stat().st_size)
