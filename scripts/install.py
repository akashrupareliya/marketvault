"""Idempotent local installer; no activation/admin or automatic data download."""
import sys,subprocess,venv,struct
from pathlib import Path
root=Path(__file__).resolve().parents[1]
if not (3,11)<=sys.version_info[:2]<=(3,13) or struct.calcsize('P')!=8:
    raise SystemExit('Install 64-bit Python 3.11-3.13 first.')
python=root/'.venv'/('Scripts/python.exe' if sys.platform=='win32' else 'bin/python')
if not python.exists():venv.EnvBuilder(with_pip=True).create(root/'.venv')
subprocess.run([str(python),'-m','pip','install','-c',str(root/'requirements-tested.txt'),'-e',str(root)+'[test]'],check=True)
subprocess.run([str(python),'-m','pip','check'],check=True)
subprocess.run([str(python),'-c','from marketvault.service import MarketVault; from rangeforge.planner import range_plan; from marketvault.mcp_server import build_server; print("MarketVault imports verified; no data downloaded.")'],check=True)
print('Install complete. Run Launch-MarketVault.bat.')
