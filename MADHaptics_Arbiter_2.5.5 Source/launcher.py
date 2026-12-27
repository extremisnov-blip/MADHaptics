"""Windows shortcut, single-instance notification and tray integration."""
import time,os,sys,subprocess,queue,threading,ctypes
from pathlib import Path
from tkinter import messagebox
import tkinter as tk

NAME='Mad Max — MADHaptics'
def game_running():
    import psutil
    return any((p.info.get('name') or '').casefold()=='madmax.exe' for p in psutil.process_iter(['name']))

def target_path(args):
    if '--launch-game' not in args:return None
    p=Path(args[args.index('--launch-game')+1])
    if not p.is_absolute() or not p.is_file() or p.suffix.lower() not in ('.exe','.lnk','.url'):
        raise ValueError('Game shortcut or executable missing. Recreate the shortcut from Arbiter.')
    return p

def shortcut_args(target):
    exe=Path(sys.executable)
    args=[]
    if not getattr(sys,'frozen',False):
        args.append(str(Path(__file__).resolve().with_name('Arbiter.py')))
        if exe.with_name('pythonw.exe').exists():exe=exe.with_name('pythonw.exe')
    return exe,subprocess.list2cmdline(args+['--launch-game',str(target)])

def browse_target():
    # WinForms can return the .lnk itself instead of dereferencing the shortcut.
    ps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    script="""
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
$d=New-Object System.Windows.Forms.OpenFileDialog
$d.Title='Choose Mad Max or its existing shortcut'
$d.Filter='Game or shortcut|*.exe;*.lnk;*.url|Windows shortcuts|*.lnk|Internet shortcuts|*.url|Executables|*.exe'
$d.DereferenceLinks=$false
[Console]::OutputEncoding=[Text.Encoding]::UTF8
if($d.ShowDialog() -eq 'OK'){Write-Output $d.FileName}
$d.Dispose()
"""
    result=subprocess.run([str(ps),'-NoProfile','-STA','-Command',script],capture_output=True,creationflags=0x08000000)
    if result.returncode:raise RuntimeError(result.stderr.decode('utf8','replace')[:450])
    return result.stdout.decode('utf-8-sig').strip()

def create_link(target,icon):
    exe,args=shortcut_args(target)
    env=dict(os.environ,ARB_EXE=str(exe),ARB_ARGS=args,ARB_NAME=NAME,
             ARB_ICON=str(exe if getattr(sys,'frozen',False) else icon),
             ARB_DIR=str(exe.parent if getattr(sys,'frozen',False) else Path(__file__).parent))
    # Paths travel as data, including spaces, apostrophes and ampersands.
    script="""
$ErrorActionPreference='Stop'
$d=[Environment]::GetFolderPath('DesktopDirectory')
$path=Join-Path $d ($env:ARB_NAME+'.lnk')
$i=2
while(Test-Path -LiteralPath $path){$path=Join-Path $d ($env:ARB_NAME+' ('+$i+').lnk'); $i++}
$sh=New-Object -ComObject WScript.Shell
$l=$sh.CreateShortcut($path)
$l.TargetPath=$env:ARB_EXE
$l.Arguments=$env:ARB_ARGS
$l.WorkingDirectory=$env:ARB_DIR
$l.IconLocation=$env:ARB_ICON+',0'
$l.Save()
if(!(Test-Path -LiteralPath $path)){throw 'Shortcut was not saved'}
[Console]::OutputEncoding=[Text.Encoding]::UTF8
Write-Output $path
"""
    ps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    result=subprocess.run([str(ps),'-NoProfile','-NonInteractive','-Command',script],env=env,
        capture_output=True,timeout=20,creationflags=0x08000000)
    if result.returncode:raise RuntimeError(result.stderr.decode('utf8','replace')[:450])
    return result.stdout.decode('utf8','replace').strip()

class Instance:
    def __init__(self):
        from ctypes import wintypes as w
        self.k=ctypes.WinDLL('kernel32',use_last_error=True)
        create=self.k.CreateEventW
        create.argtypes=[w.LPVOID,w.BOOL,w.BOOL,w.LPCWSTR];create.restype=w.HANDLE
        ctypes.set_last_error(0)
        self.handle=w.HANDLE(create(None,False,False,r'Local\MADHaptics.Arbiter.2.Show'))
        if not self.handle.value:raise ctypes.WinError(ctypes.get_last_error())
        self.primary=ctypes.get_last_error()!=183
        if not self.primary:self.k.SetEvent(self.handle)
    def requested(self):return self.k.WaitForSingleObject(self.handle,0)==0
    def close(self):self.k.CloseHandle(self.handle)

def enter(appclass,runtime):
    root=tk.Tk();root.withdraw()
    lock=None
    try:
        lock=Instance()
        try:
            p=target_path(sys.argv[1:])
            if p and not game_running():
                if p.name.lower()=='arbiter.exe' or p.stem.startswith(NAME):raise ValueError('Select the original game shortcut.')
                if p.suffix.lower()=='.exe':os.startfile(str(p),cwd=str(p.parent))
                else:os.startfile(str(p))
        except Exception as exc:messagebox.showerror('Launch Mad Max',str(exc))
        if not lock.primary:return
        app=appclass(root,runtime)
        app.launch.instance=lock
        root.deiconify()
        root.mainloop()
    finally:
        if lock:lock.close()

class Session:
    def __init__(self,app,icon):
        self.app=app;self.root=app.root;self.icon=icon
        self.instance=self.tray=self.banner=None
        self.bus=queue.SimpleQueue()
        self.paused=self.manual=self.busy=self.connected=self.closing=False
        self.count=0
        self.scan_start=False
        self.reset_scan()
    def reset_scan(self):
        self.automatic=False
        self.failures=0
        self.next_try=0
        self.seen=False
    def retry(self,error):
        reason=str(error)
        if (self.closing or self.manual or not self.enabled('auto_scan')
                or any(term in reason.lower() for term in (
                    'fingerprint','mismatch','not a verified','unsupported','access denied',
                    'permission denied','unverified','wrong build','unsupported build'))):
            return False
        if self.failures>=4:return False
        delay=(2,4,8,12)[self.failures]
        self.failures+=1
        self.next_try=time.monotonic()+delay
        self.paused=False
        self.app.status.set(f'Auto Scan retry {self.failures}/4 in {delay}s • {reason}')
        return True
    def enabled(self,k):return self.app.vars[k].get()
    def shortcut(self):
        was_busy=self.busy
        self.busy=True
        try:
            path=browse_target()
            if not path:return
            p=target_path(['--launch-game',path])
            if p.name.casefold()=='arbiter.exe' or p.stem.startswith(NAME):
                raise ValueError('Select the original game shortcut or MadMax.exe.')
            if self.app.save():
                dest=create_link(p,self.icon)
                messagebox.showinfo('Shortcut created',dest)
        except Exception as e:messagebox.showerror('Create Shortcut',str(e))
        finally:self.busy=was_busy
    def scan(self):
        if self.closing:return
        if not self.busy and not self.paused and self.enabled('auto_scan') and not (self.app.worker and self.app.worker.is_alive()):
            try:
                if time.monotonic()<self.next_try:pass
                elif not game_running():
                    self.reset_scan()
                    self.app.status.set('Waiting for MadMax.exe  •  Scanning every 2 seconds')
                elif not self.seen:
                    self.seen=True
                    self.app.status.set('Mad Max detected. Waiting for startup…')
                else:
                    self.automatic=self.scan_start=True
                    try:self.app.start()
                    finally:self.scan_start=False
            except Exception as e:
                self.busy=False
                if not self.retry(e):
                    self.paused=True
                    self.app.status.set('Auto Scan paused. '+str(e))
        self.root.after(2000,self.scan)
    def ready(self):
        if self.connected or self.manual or self.closing:return
        self.reset_scan()
        self.connected=True
        if not self.enabled('auto_tray'):return
        try:
            if not self.tray:
                import pystray
                from PIL import Image
                menu=pystray.Menu(pystray.MenuItem('Open Arbiter',lambda:self.bus.put('show'),default=True),
                                  pystray.MenuItem('Exit',lambda:self.bus.put('exit')))
                with Image.open(self.icon) as ico:
                    self.tray=pystray.Icon('MADHaptics',ico.copy(),'Arbiter 2.5.5',menu)
                threading.Thread(target=self.tray.run,daemon=True).start()
            self.banner=tk.Button(self.root,font=('Segoe UI',15,'bold'),bg='#36261e',fg='#fff1d4',
                activebackground='#65452d',activeforeground='white',command=self.cancel)
            self.banner.place(relx=.5,rely=.5,anchor='center')
            self.count+=1
            self.tick(self.count,5)
        except Exception as e:
            self.cancel();self.app.status.set('Tray unavailable. '+str(e))
    def tick(self,seq,n):
        if seq!=self.count or self.closing:return
        if not self.enabled('auto_tray') or not self.connected:self.cancel();return
        if n:
            self.banner.configure(text=f'Minimizing to tray in {n} second'+('s' if n!=1 else '')+'…\nClick to stay open')
            import languages
            if languages.code!='en':self.banner.configure(text=f'{n} s · '+languages.tr('Click to stay open'))
            self.root.after(1000,lambda:self.tick(seq,n-1))
        else:
            self.cancel()
            if self.tray and self.tray.visible:
                if self.app.show_terminal.get():
                    self.app.show_terminal.set(False);self.app.console.toggle()
                self.root.withdraw()
            else:self.app.status.set('Tray unavailable. Arbiter will stay open.')
    def cancel(self):
        self.count+=1
        if self.banner:self.banner.destroy();self.banner=None
    def show(self):
        self.cancel();self.root.deiconify();self.root.lift()
    def pump(self):
        if self.instance and self.instance.requested():self.show()
        while not self.bus.empty():
            if self.bus.get()=='exit':self.app.close();return
            self.show()
    def ended(self):
        self.cancel()
        failed=self.automatic and not self.connected and not self.manual
        self.automatic=False
        exit_now=self.connected and not self.manual and self.enabled('auto_close')
        self.paused=self.manual or not self.connected
        self.connected=self.busy=False
        if self.closing:return
        if failed:
            worker=self.app.worker
            error=getattr(worker,'error',None) or 'Connection ended before startup completed.'
            reader=getattr(worker,'reader_thread',None)
            if reader and reader.is_alive():
                self.app.status.set('Auto Scan paused. Reader still closing. '+error)
            elif self.retry(error):return
            else:self.app.status.set('Auto Scan paused. Open Troubleshoot. '+error)
        if exit_now:
            self.paused=True
            self.root.after_idle(self.app.close)
        else:
            self.show()
            if self.manual:self.app.status.set('Stopped. Click Start or toggle Auto Scan to resume.')
    def shutdown(self):
        self.closing=True;self.cancel()
        if self.tray:self.tray.stop();self.tray=None
