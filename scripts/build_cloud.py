"""Build a minimal hosted range desk from the tested shared source."""
from pathlib import Path
import shutil
root=Path(__file__).resolve().parents[1]
dest=root/'cloud'/'runtime'/'marketvault';dest.mkdir(parents=True,exist_ok=True)
for name in ['__init__.py','api.py','service.py','providers.py','store.py']:
    shutil.copy2(root/'src'/'marketvault'/name,dest/name)
shutil.copytree(root/'src'/'marketvault'/'web',dest/'web',dirs_exist_ok=True)
print('Shared runtime copied; no market data or credentials included.')
