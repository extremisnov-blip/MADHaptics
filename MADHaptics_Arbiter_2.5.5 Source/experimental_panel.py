from languages import tr
"""Self-contained opt-in dialog. Auto Scan is suspended until it closes."""
import threading,queue,time
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
from experimental_output import open_route,ZERO

LABELS={'off':'Off — use home page hardware settings','ds4':'DualShock 4 • USB',
        'sense':'DualSense / Edge • USB (four channels)','steam_deck':'Steam Deck • Windows (two motors)',
        'steam_controller':'Steam Controller • latest generation • Windows (four channels)',
        'virtual':'Virtual XInput • Steam Input or DS4Windows'}
OPTIONS={'translate':'Translate impulse effects to L2 / R2 vibration',
         'adaptive':'Adaptive driving • gear pressure and braking',
         'shifts':'Gear shifts • release and kickback',
         'pads':'Enable Steam Controller trackpad impulse channels (latest generation only)'}
def trial(opts,kind):
    opts=opts.copy()
    if kind=='resistance':opts['adaptive']=True
    route=open_route(opts)
    try:
        route.write(ZERO)
        if kind=='reset':return
        if kind=='impulse' and route.channels!=4:raise RuntimeError(route.name)
        if kind=='resistance':
            t=time.monotonic()
            drive=SimpleNamespace(driving=True,gear=3,input=(0,180,t),airborne=False,
                                  readings=lambda *a:[3],pulses={})
            engine=SimpleNamespace(position='driver',drive=drive,envelope=1,focused=False,
                                   cfg={'vehicle_triggers':'on','impulses':'all'})
            route.live(engine,t,ZERO)
            time.sleep(.65)
        else:
            for v in ([(0,0,45,0),(0,0,0,45)] if kind=='body' else [(45,0,0,0),(0,45,0,0)]):
                for _ in range(9):
                    route.write(v)
                    time.sleep(.03)
                route.write(ZERO)
                time.sleep(.12)
    finally:
        try:route.write(ZERO)
        finally:route.close()

def show(app,preview=False):
    root=app.root
    win=tk.Toplevel(root)
    win.title('Arbiter 2.5.5  |  '+tr('Experimental Hardware'))
    if preview:win.withdraw()
    else:win.transient(root)
    win.resizable(False,False)
    panel=ttk.Frame(win,padding=14)
    panel.pack()
    def label(txt):
        ttk.Label(panel,text=tr(txt),wraplength=490,justify='left').pack(anchor='w',pady=4)
    label('Experimental • Windows only • Physically untested')
    label('Select one output. This overrides Hardware output and two-motor settings until switched Off. Use one controller. The game still needs compatible input.')
    device=tk.StringVar(win,value=app.data['experimental'])
    flags={k:tk.BooleanVar(win,value=app.data[k]) for k in OPTIONS}
    checks={};tests={}
    info=tk.StringVar(win);status=tk.StringVar(win)
    inbox=queue.SimpleQueue()
    def selected():
        dev=device.get()
        return dict(experimental=dev,**{k:v.get() for k,v in flags.items()})
    def sync():
        dev=device.get()
        for k,w in checks.items():
            allowed=dev==('steam_controller' if k=='pads' else 'sense')
            if k in ('adaptive','shifts') and not app.vars['vehicle_triggers'].get():allowed=False
            w.configure(state='normal' if allowed else 'disabled')
        triggers=(dev=='sense' and flags['translate'].get()) or (dev=='steam_controller' and flags['pads'].get())
        for k,w in tests.items():
            enabled=dev!='off' and (k!='impulse' or triggers) and (k!='resistance' or dev=='sense')
            w.configure(state='normal' if enabled else 'disabled')
        info.set(tr({
          'off':'Normal Arbiter hardware selection. All experimental overrides inactive.',
          'ds4':'Wired Sony pad. Two-motor adaptation. Avoid other apps writing rumble.',
          'sense':'USB only. Rest fingers lightly on the triggers during tests. Driving requires gamepad input in XInput slot 0. Resistance takes priority over continuous vibration.',
          'virtual':'Requires a single virtual Xbox pad in XInput slot 0. Two-motor adaptation. External apps may not see Steam Input.',
          'steam_deck':'Requires one Steam Input/XInput pad in slot 0. Uses the existing two-motor adaptation; no USB trackpad translation.',
          'steam_controller':'Latest Steam Controller only. Requires one XInput pad in slot 0 and the supported Valve USB interface (product 1302) for four-channel trackpad/grip effects. The original 2015 controller is not supported. Bluetooth and SteamOS are untested.'
        }[dev]))
    if not app.vars['vehicle_triggers'].get():label('Enable Vehicle under Impulse haptics for adaptive driving and gear shifts.')
    def pick_device():
        sync()
        from experimental_output import needs_wire,WIRE_NOTICE
        if not preview and needs_wire(device.get()):
            from tkinter import messagebox
            messagebox.showwarning(tr('Experimental Hardware'),tr(WIRE_NOTICE),parent=win)
    for k,title in LABELS.items():
        ttk.Radiobutton(panel,text=tr(title),value=k,variable=device,command=pick_device).pack(anchor='w')
    ttk.Separator(panel).pack(fill='x',pady=7)
    for k,title in OPTIONS.items():
        checks[k]=ttk.Checkbutton(panel,text=tr(title),variable=flags[k],command=sync)
        checks[k].pack(anchor='w')
    ttk.Label(panel,textvariable=info,wraplength=490,justify='left',width=65).pack(anchor='w',pady=8)
    row=ttk.Frame(panel);row.pack(fill='x')
    def poll():
        if inbox.empty():win.after(40,poll);return
        app.hardware_test=False
        status.set(inbox.get())
        for w in panel.winfo_children():
            if isinstance(w,(ttk.Radiobutton,ttk.Checkbutton)):w.configure(state='normal')
        save.configure(state='normal');cancel.configure(state='normal');sync()
    def test(k):
        if app.hardware_test:return
        data=selected()
        app.hardware_test=True
        for w in list(tests.values())+[save,cancel]+[w for w in panel.winfo_children() if isinstance(w,(ttk.Radiobutton,ttk.Checkbutton))]:
            w.configure(state='disabled')
        status.set('Sending a short test…')
        def run():
            try:trial(data,k)
            except Exception as exc:inbox.put('Test failed • '+str(exc)[:190])
            else:inbox.put('Commands sent. Confirm by feel. Output reset requested.')
        threading.Thread(target=run,daemon=True).start()
        win.after(40,poll)
    for k,title in [('body','Main motors'),('impulse','Impulses'),('resistance','Resistance'),('reset','Reset output')]:
        tests[k]=ttk.Button(row,text=tr(title),command=lambda k=k:test(k))
        tests[k].pack(side='left',padx=2)
    ttk.Label(panel,textvariable=status,wraplength=490,width=65).pack(anchor='w',pady=8)
    def close(commit=False):
        if app.hardware_test:return
        if commit:
            old=app.data.copy()
            app.data.update(selected())
            if not app.save():app.data=old;return
            app.hardware_label()
        app.launch.busy=False
        win.destroy()
    cancel=ttk.Button(panel,text=tr('Cancel'),command=close);cancel.pack(side='right')
    save=ttk.Button(panel,text=tr('Save'),command=lambda:close(True));save.pack(side='right',padx=6)
    sync()
    win.protocol('WM_DELETE_WINDOW',close)
    app.hardware_test=False
    if preview:return win
    app.launch.busy=True
    try:
        win.update_idletasks()
        if not win.winfo_viewable():win.wait_visibility()
        win.grab_set()
    except tk.TclError:
        app.launch.busy=False
        if win.winfo_exists():win.destroy()
        raise
    return win
