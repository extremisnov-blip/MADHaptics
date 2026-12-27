"""Build a standalone Windows distribution with PyInstaller."""
import os,sys,subprocess,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def main():
    if os.name!='nt':
        print('Build this distribution on Windows.');return 1
    subprocess.check_call([sys.executable,'-m','pip','install','PySide6','hidapi','pyinstaller'])
    n=1
    while (ROOT/f'Desktop_Build_{n:02}').exists():n+=1
    out=ROOT/f'Desktop_Build_{n:02}'
    args=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onedir','--windowed','--copy-metadata','PySide6','--copy-metadata','hidapi',
          '--name','MAD LAB','--distpath',str(out),'--workpath',str(ROOT/'build'/'pyinstaller'),
          '--specpath',str(ROOT/'build'),'--icon',str(ROOT/'App.ico')]
    for name in ('art','App.ico','locales','replay_core','Splash_MadMax.jpg','Mad_Lab_Logo.png'):
        args+=['--add-data',str(ROOT/name)+os.pathsep+(name if (ROOT/name).is_dir() else '.')]
    for mod in ('statistics','csv','gzip','queue','argparse','datetime','winreg','hid','winrt.windows.gaming.input','winrt.runtime'):
        args+=['--hidden-import',mod]
    args += [str(ROOT/'demo_lab.py')]
    subprocess.check_call(args,cwd=ROOT)
    target=out/'MAD LAB'
    shutil.copytree(ROOT/'Captures',target/'Captures',ignore=shutil.ignore_patterns('*.partial'))
    for name in ('README.md','LICENSE','THIRD_PARTY_NOTICES.md'):
        shutil.copy2(ROOT/name,target/name)
    print('Built:',out/'MAD LAB')
    return 0
if __name__=='__main__':raise SystemExit(main())
