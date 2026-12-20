"""Run with Build.cmd on 64-bit Windows."""
from pathlib import Path
import os,sys,subprocess
if sys.platform!='win32' or sys.maxsize<2**32:raise SystemExit('Use 64-bit Python on Windows.')
os.chdir(Path(__file__).resolve().parent)
args=[sys.executable,'-m','PyInstaller','--onefile','--noconfirm','--clean','--windowed',
      '--add-data','art;art','--add-data','locales;locales','--name','Arbiter','--version-file','version25.txt','--icon','App.ico','--add-data','App.ico;.','--add-data','brand.png;.',
      '--hidden-import','pystray._win32','--hidden-import','PIL.IcoImagePlugin','--paths','ArbiterRuntime','--paths','MaxObserver','--collect-all','frida','--hidden-import','hid',
      '--hidden-import','sdl_route','--hidden-import','MaxObserver.blast_cues']
for f in Path('MaxObserver').iterdir():
    if f.suffix.lower() in ('.csv','.json','.js','.c'):
        args+=['--add-data',str(f)+';MaxObserver']
subprocess.run(args+['Arbiter.py'],check=True)

# Run with no source tree or sidecar resources in the working directory.
import tempfile,shutil
with tempfile.TemporaryDirectory() as folder:
    exe=Path(folder)/'Arbiter.exe'
    shutil.copy2('dist/Arbiter.exe',exe)
    subprocess.run([str(exe),'--bundle-check'],cwd=folder,check=True,timeout=120)
    if not (exe.parent/'bundle.ok').is_file():raise RuntimeError('Startup check failed')
print('Standalone startup check passed.')

from package_release import package
package(Path.cwd())
