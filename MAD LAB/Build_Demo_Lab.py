"""Build MAD LAB using the shared Windows builder."""
from pathlib import Path
import subprocess,sys
if __name__=='__main__':
    raise SystemExit(subprocess.call([sys.executable,str(Path(__file__).resolve().parent.parent/'Build_All.py'),'madlab']))
