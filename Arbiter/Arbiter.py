"""Public Arbiter window; single existing runtime worker, no duplicate mixer."""
import sys, json, threading, queue, traceback, tkinter as tk
from tkinter import ttk, messagebox, filedialog
from pathlib import Path
from intensity_settings import OPTIONS,LABELS,DISPLAY,DESCRIPTIONS,load_settings,save_settings,settings_path,validate
from MadMax_HapticArbiter_Capture import main

class TextPipe:
    def __init__(self,q):self.q=q
    def write(self,s):
        if s:
            try:self.q.put_nowait(('terminal',str(s)))
            except queue.Full:pass
        return len(s)
    def flush(self):pass

class App:
    def __init__(self,root):
        self.root=root;self.path=settings_path();self.settings=load_settings(self.path);self.q=queue.Queue(512);self.worker=None;self.stop=threading.Event();self.changes=queue.Queue();self.closing=False;self.diag=tk.BooleanVar(value=False);self.console=None;self.history='';self.original=(sys.stdout,sys.stderr)
        root.title('Arbiter 1.0.1');root.minsize(540,680)
        asset_root=Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent
        try:root.iconbitmap(str(asset_root/'App.ico'))
        except tk.TclError:pass
        self.hwpath=self.path.with_name('hardware.json')
        try:hw=json.loads(self.hwpath.read_text(encoding='utf-8'))
        except (OSError,ValueError):hw={}
        if not isinstance(hw,dict):hw={}
        self.fallback=tk.BooleanVar(value=hw.get('trigger_fallback') is True)
        bar=tk.Menu(root);settings=tk.Menu(bar,tearoff=False);settings.add_command(label='Import settings…',command=self.import_settings);settings.add_command(label='Export settings…',command=self.export_settings);bar.add_cascade(label='Settings',menu=settings)
        view=tk.Menu(bar,tearoff=False);view.add_command(label='Show / hide terminal',command=self.toggle_console);bar.add_cascade(label='View',menu=view)
        diagnostics=tk.Menu(bar,tearoff=False);diagnostics.add_checkbutton(label='Detailed local diagnostics (next start)',variable=self.diag,command=self.confirm_diag);bar.add_cascade(label='Diagnostics',menu=diagnostics);root.config(menu=bar)
        frame=ttk.Frame(root,padding=16);frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='ARBITER',font=('Segoe UI',23,'bold')).pack(anchor='w');ttk.Label(frame,text='Mad Max · Controller haptics · Xbox One / Series primary support').pack(anchor='w')
        self.status=tk.StringVar(value='Stopped · Start Mad Max and connect one controller');ttk.Label(frame,textvariable=self.status,wraplength=510).pack(fill='x',pady=(6,10))
        self.device=tk.StringVar(value='Controller: scan on Start');ttk.Label(frame,textvariable=self.device,wraplength=510).pack(fill='x');self.detect_device()
        ttk.Label(frame,text='Hardware output (next start)').pack(anchor='w')
        self.backend_values=['minput','x1nput','minput-xinput','minput-sdl'];self.backend=ttk.Combobox(frame,state='readonly',values=['MInput — automatic','X1nput — original direct','MInput — XInput (2 motors)','MInput — SDL HID (experimental)']);self.backend.current(0);self.backend.pack(fill='x',pady=(0,6))
        self.fallback_cb=ttk.Checkbutton(frame,text="Mix impulse triggers into body motors (2 motors only; not recommended)",variable=self.fallback,command=self.persist_hw);self.fallback_cb.pack(anchor="w",pady=(0,6))
        self.vars={};self.controls=[]
        for key,choices in OPTIONS.items():
            group=ttk.Frame(frame);group.pack(fill='x',pady=4)
            ttk.Label(group,text=LABELS[key],font=('Segoe UI',10,'bold')).pack(anchor='w')
            var=tk.StringVar(value=DISPLAY[key][choices.index(self.settings[key])]);self.vars[key]=var
            cb=ttk.Combobox(group,state='readonly',textvariable=var,values=DISPLAY[key]);cb.pack(fill='x');self.controls.append(cb)
            desc=ttk.Label(group,text=DESCRIPTIONS[key][choices.index(self.settings[key])],wraplength=510);desc.pack(anchor='w')
            cb.bind('<<ComboboxSelected>>',lambda e,k=key,c=cb,d=desc:self.changed(k,c.current(),d));setattr(self,'desc_'+key,desc)
        self.note=tk.StringVar(value='Changes save and apply live. Ctrl+F9/F10/F11 change the current session.')
        ttk.Label(frame,textvariable=self.note,wraplength=510).pack(fill='x',pady=8)
        buttons=ttk.Frame(frame);buttons.pack(fill='x');self.start_b=ttk.Button(buttons,text='Start Arbiter',command=self.start);self.start_b.pack(side='left',fill='x',expand=True);self.stop_b=ttk.Button(buttons,text='Stop',command=self.request_stop,state='disabled');self.stop_b.pack(side='left',padx=(8,0));root.protocol('WM_DELETE_WINDOW',self.close);root.after(80,self.poll)
    def persist_hw(self):
        try:self.hwpath.write_text(json.dumps({"trigger_fallback":self.fallback.get()}),encoding="utf-8")
        except OSError as e:self.note.set("Hardware preference could not be saved: "+str(e))
    def detect_device(self):
        try:
            from minput import label, enumerate_hid
            self.device.set('Controller: '+label(enumerate_hid()))
        except Exception:self.device.set('Controller: identity not available until Start')
    def changed(self,key,i,desc):
        self.settings[key]=OPTIONS[key][i];desc.configure(text=DESCRIPTIONS[key][i]);self.persist()
        if self.worker and self.worker.is_alive():self.changes.put((key,self.settings[key]))
    def persist(self):
        try:save_settings(self.path,self.settings);self.note.set('Saved settings · live changes apply in Arbiter.')
        except OSError as e:messagebox.showerror('Settings could not be saved',str(e))
    def import_settings(self):
        import json
        name=filedialog.askopenfilename(filetypes=[('Settings JSON','*.json')]);
        if not name:return
        try:
            self.settings=validate(json.loads(Path(name).read_text(encoding='utf-8-sig')))
            for k,v in self.settings.items():
                i=OPTIONS[k].index(v);self.vars[k].set(DISPLAY[k][i]);getattr(self,'desc_'+k).configure(text=DESCRIPTIONS[k][i])
            self.persist()
            if self.worker and self.worker.is_alive():
                for k,v in self.settings.items():self.changes.put((k,v))
        except Exception as e:messagebox.showerror('Import failed',str(e))
    def export_settings(self):
        name=filedialog.asksaveasfilename(defaultextension='.json',initialfile='settings.json',filetypes=[('Settings JSON','*.json')]);
        if name:
            try:save_settings(Path(name),self.settings)
            except OSError as e:messagebox.showerror('Export failed',str(e))
    def confirm_diag(self):
        if self.diag.get() and not messagebox.askyesno('Detailed diagnostics','Collect detailed game telemetry and controller output locally? Not recommended for normal gameplay. No system inventory is collected or uploaded. Applies next start.'):
            self.diag.set(False)
    def post(self,kind,text):
        try:self.q.put_nowait((kind,text))
        except queue.Full:pass
    def start(self):
        if self.worker and self.worker.is_alive():return
        self.stop.clear();self.changes=queue.Queue();self.status.set('Starting…');self.start_b.config(state='disabled');self.stop_b.config(state='normal');settings=self.settings.copy();diag=self.diag.get();backend=self.backend_values[self.backend.current()];self.backend.configure(state="disabled");fallback=self.fallback.get();self.fallback_cb.configure(state="disabled")
        def run():
            sys.stdout=sys.stderr=TextPipe(self.q)
            try:main(status_callback=lambda s:self.post('setting' if s.startswith('SETTING:') else ('device' if s.startswith('DEVICE:') else 'status'),s),stop_event=self.stop,settings_override=settings,diagnostics=diag,settings_queue=self.changes,backend_override=backend,trigger_fallback=fallback)
            except Exception as e:self.post('error',str(e));traceback.print_exc()
            finally:sys.stdout,sys.stderr=self.original;self.post('finished','')
        self.worker=threading.Thread(target=run,daemon=False);self.worker.start()
    def request_stop(self):self.stop.set();self.status.set('Stopping…');self.stop_b.config(state='disabled')
    def toggle_console(self):
        if self.console and self.console.winfo_exists():self.console.destroy();self.console=None;return
        self.console=tk.Toplevel(self.root);self.console.title('Arbiter terminal');self.console.geometry('740x340');self.text=tk.Text(self.console,wrap='word');self.text.pack(fill='both',expand=True);self.text.insert('end',self.history);self.text.see('end')
    def poll(self):
        for _ in range(128):
            try:k,s=self.q.get_nowait()
            except queue.Empty:break
            if k=='status':self.status.set(s)
            elif k=='device':self.device.set('Controller: '+s[7:])
            elif k=='setting':
                _,key,value=s.split(':',2)
                if key in OPTIONS and value in OPTIONS[key]:
                    i=OPTIONS[key].index(value);self.vars[key].set(DISPLAY[key][i]);getattr(self,'desc_'+key).configure(text=DESCRIPTIONS[key][i])
                    if value!=self.settings[key]:self.note.set('Live session preset differs from saved settings. Select an option to save it.')
            elif k=='terminal':
                self.history=(self.history+s)[-30000:]
                if self.console and self.console.winfo_exists():
                    self.text.insert('end',s)
                    if int(self.text.index('end-1c').split('.')[0])>1000:self.text.delete('1.0','500.0')
                    self.text.see('end')
            elif k=='error':self.status.set('Error: '+s);self.history=(self.history+'\nERROR: '+s+'\n')[-30000:]
            elif k=='finished':
                self.start_b.config(state='normal');self.stop_b.config(state='disabled');self.backend.configure(state='readonly');self.fallback_cb.configure(state='normal')
                if not self.status.get().startswith('Error'):self.status.set('Stopped')
        if self.closing and (not self.worker or not self.worker.is_alive()):self.root.destroy();return
        self.root.after(80,self.poll)
    def close(self):
        self.closing=True;self.stop.set()
        if self.worker and self.worker.is_alive():self.status.set('Stopping controller output before exit…')
        else:self.root.destroy()
if __name__=='__main__':
    root=tk.Tk();App(root);root.mainloop()
