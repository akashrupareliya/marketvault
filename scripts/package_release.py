import hashlib,zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
destination=root.parent/'MarketVault-0.1.0-Windows.zip'
excluded={'.git','.venv','.vercel','__pycache__','.pytest_cache','data','work','build','dist'}
with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED) as archive:
 for p in sorted(root.rglob('*')):
  if not p.is_file() or any(x in excluded or x.endswith('.egg-info') for x in p.relative_to(root).parts):continue
  if p.suffix in {'.parquet','.sqlite','.duckdb','.log','.pyc'} or (p.name.startswith('.env') and p.name!='.env.example'):continue
  archive.write(p,'marketvault/'+p.relative_to(root).as_posix())
digest=hashlib.sha256(destination.read_bytes()).hexdigest()
destination.with_suffix('.zip.sha256').write_text(digest+'  '+destination.name+'\n')
print(destination.name,digest)
