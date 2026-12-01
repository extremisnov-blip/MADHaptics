"""Build one or all HF-MDK tools on Windows. No source files overwritten."""
import argparse, datetime, os, shutil, subprocess, sys, traceback, hashlib, importlib.metadata
from pathlib import Path
ROOT=Path(__file__).resolve().parent
REPLAY_REQUIRED=('intensity_settings.py','replay.py','MadMax_HapticArbiter_Capture.py','native_origin.py','fifth_gear.py')
SHARED_CORE=ROOT/'Arbiter'
REPLAY_CORE=SHARED_CORE if all((SHARED_CORE/name).is_file() for name in REPLAY_REQUIRED) else ROOT/'MAD LAB'/'replay_core' 
TOOLS={
 'arbiter':('Arbiter','Arbiter.py','Arbiter',True,['frida','hidapi'],['--collect-all','frida','--hidden-import','hid'],['App.ico']),
 'madlab':('MAD LAB','demo_lab.py','MAD LAB',True,['PySide6','hidapi'],['--paths',str(REPLAY_CORE),'--exclude-module','frida','--hidden-import','hid','--hidden-import','PySide6.QtMultimedia','--hidden-import','PySide6.QtMultimediaWidgets','--hidden-import','PySide6.QtSvg'],['Splash_MadMax.jpg','Mad_Lab_Logo.png','App.ico']),
 'capture':('Arbiter Capture','capture_tool.py','Arbiter Capture',False,['websocket-client'],['--hidden-import','websocket'],[]),
 'discovery':('Discovery Tool','RunDiscovery.py','Discovery Tool',False,['frida'],['--collect-all','frida'],['catalogue.csv','static_xrefs.csv','discovery.js']),
}
def run(argv,log):
    log.write('Command: '+repr([str(x) for x in argv])+'\n');log.flush()
    with subprocess.Popen([str(x) for x in argv],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace',bufsize=1) as proc:
        for line in proc.stdout:print(line,end='',flush=True);log.write(line);log.flush()
        if proc.wait():raise RuntimeError('Build command failed. See build log.')
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('tool',nargs='?',default='all',choices=['all',*TOOLS]);p.add_argument('--skip-install',action='store_true');a=p.parse_args()
    if os.name!='nt':p.error('Run this builder on 64-bit Windows, not Linux. PyInstaller is not a cross-compiler.')
    import struct
    if struct.calcsize('P')!=8:p.error('Use 64-bit Python 3.10 or newer.')
    if sys.version_info<(3,10):p.error('Use Python 3.10 or newer.')
    py=Path(sys.executable).resolve()
    if py.name.lower()=='pythonw.exe':py=py.with_name('python.exe')
    selected=['arbiter','madlab'] if a.tool=='all' else [a.tool]
    out=ROOT/'Windows_Builds';out.mkdir(exist_ok=True);logs=ROOT/'Build_Logs';logs.mkdir(exist_ok=True);stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f');job=ROOT/'_build'/stamp;job.mkdir(parents=True)
    lp=logs/f'Build_{stamp}.log'
    with lp.open('w',encoding='utf-8',buffering=1) as log:
        try:
            deps=sorted(set(['pyinstaller']+[d for key in selected for d in TOOLS[key][4]]))
            if not a.skip_install:run([py,'-m','pip','install',*deps],log)
            extra=[]
            if 'madlab' in selected:
                if not all((REPLAY_CORE/name).is_file() for name in REPLAY_REQUIRED):raise RuntimeError('MAD LAB replay dependencies missing; apply startup repair.')
                arbiter_route=ROOT/'Arbiter'/'x1nput_route.py'
                if arbiter_route.is_file() and (ROOT/'MAD LAB'/'x1nput_route.py').read_bytes()!=arbiter_route.read_bytes():raise RuntimeError('Shared hardware route copies differ; reconcile them first.')
                try:
                    if not a.skip_install:run([py,'-m','pip','install','winrt-Windows.Gaming.Input'],log)
                    run([py,'-c','from winrt.windows.gaming.input import Gamepad, GamepadVibration'],log);extra=['--collect-submodules','winrt','--collect-binaries','winrt']
                except Exception:log.write('Optional spectator WGI unavailable. Direct controller route remains available.\n')
            run([py,'-m','pip','freeze'],log)
            dest=out/stamp;dest.mkdir()
            for key in selected:
                folder,entry,name,windowed,_,flags,assets=TOOLS[key];src=ROOT/folder
                args=[py,'-m','PyInstaller','--noconfirm','--clean','--onedir','--name',name,'--distpath',job/'dist','--workpath',job/'work'/key,'--specpath',job,'--windowed' if windowed else '--console',*flags]
                if key=='madlab':args+=extra
                if key in ('arbiter','madlab'):args+=['--icon',str(src/'App.ico')]
                for asset in assets:args+=['--add-data',str(src/asset)+os.pathsep+'.']
                run([*args,src/entry],log)
                build=job/'dist'/name;exe=build/(name+'.exe')
                if not exe.is_file():raise RuntimeError('Missing expected executable: '+str(exe))
                target=dest/name;shutil.copytree(build,target)
                for asset in assets:shutil.copy2(src/asset,target/asset)
                if key in ('arbiter','madlab') and (src/'SDL3.dll').is_file():
                    if (src/'SDL3_LICENSE.txt').is_file():
                        shutil.copy2(src/'SDL3.dll',target/'SDL3.dll');shutil.copy2(src/'SDL3_LICENSE.txt',target/'SDL3_LICENSE.txt')
                    else:log.write('SDL3.dll not copied: provide SDL3_LICENSE.txt for redistribution.\n')
                if key in ('arbiter','madlab'):
                    notices=ROOT/'THIRD_PARTY_NOTICES.md'
                    if notices.is_file():shutil.copy2(notices,target/notices.name)
                    # Copy license files from installed dependencies and let PyInstaller retain its bundled Qt/Python notices.
                    license_dir=target/'Licenses';license_dir.mkdir(exist_ok=True)
                    packages=('frida','hidapi','pyinstaller') if key=='arbiter' else ('PySide6','PySide6-Essentials','PySide6-Addons','shiboken6','hidapi','pyinstaller','winrt-Windows.Gaming.Input','winrt-runtime')
                    versions=[]
                    for package in packages:
                        try:dist=importlib.metadata.distribution(package)
                        except importlib.metadata.PackageNotFoundError:continue
                        versions.append(package+' '+dist.version)
                        for file in dist.files or []:
                            if ('.dist-info/' in str(file).replace('\\','/') and any(token in file.name.lower() for token in ('license','copying','notice')) and Path(dist.locate_file(file)).is_file()):
                                d=license_dir/package;d.mkdir(exist_ok=True);shutil.copy2(dist.locate_file(file),d/file.name)
                    (license_dir/'INSTALLED_VERSIONS.txt').write_text('\n'.join(versions),encoding='utf-8')
                if key=='madlab':
                    captures=target/'Captures';captures.mkdir(exist_ok=True)
                    for stem in ('Vehicle-Demo','Combat-Demo'):
                        for suffix in ('.haptics.json','.pts.json','.mp4','.mkv','.mov','.webm'):
                            asset=src/'Captures'/(stem+suffix)
                            if asset.is_file():shutil.copy2(asset,captures/asset.name)
                if key=='capture':shutil.copy2(src/'import_capture.py',target/'import_capture.py')
                print('BUILT:',target/(name+'.exe'))
                log.write(f'EXE SHA256 {hashlib.sha256(exe.read_bytes()).hexdigest()} {name}\n')
            print('Build complete:',dest,'\nKeep each complete application folder together. Live game/hardware tests still required.')
        except Exception:
            log.write(traceback.format_exc());print('Build failed. Log:',lp);raise
if __name__=='__main__':main()
