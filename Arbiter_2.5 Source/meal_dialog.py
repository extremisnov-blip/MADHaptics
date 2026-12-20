import tkinter as tk
from food25 import PARTS,TIMING,partkey
from languages import tr

def show(app):
    win=tk.Toplevel(app.root)
    win.title(tr('Food haptics timing'))
    win.transient(app.root)
    win.resizable(True,True)
    advanced=tk.BooleanVar(win)
    scales={}
    tk.Label(win,text=tr('Earlier')+' (−)                 0 ms                 '+tr('Later')+' (+)').pack(pady=5)
    def add(parent,key,label,default):
        row=tk.Frame(parent)
        row.pack(fill='x')
        tk.Label(row,text=label).pack(side='left')
        scale=scales[key]=tk.Scale(row,from_=-1000,to=1000,resolution=50,length=225,orient='horizontal')
        scale.set(app.data.get(key,default))
        tk.Button(row,text='↺',command=lambda:scale.set(0)).pack(side='right')
        scale.pack(side='right',fill='x',expand=True)
    for key,label,default in TIMING.values():add(win,key,tr(label),default)
    extra=tk.Frame(win)
    def toggle():
        if advanced.get():extra.pack(fill='both',expand=True,before=bar)
        else:extra.pack_forget()
    tk.Checkbutton(win,text=tr('Advanced options'),variable=advanced,command=toggle).pack()
    for kind,parts in PARTS.items():
        box=tk.LabelFrame(extra,text=tr(TIMING[kind][1]))
        box.pack(side='left',fill='both',expand=True,padx=4)
        for title,_,_ in parts:add(box,partkey(title),tr(title),0)
    def commit():
        before=app.data.copy()
        app.data.update({k:s.get() for k,s in scales.items()})
        if app.save():win.destroy()
        else:app.data=before
    bar=tk.Frame(win)
    bar.pack(fill='x',pady=8)
    tk.Button(bar,text=tr('Reset to 0 ms'),command=lambda:[s.set(0) for s in scales.values()]).pack(side='left')
    tk.Button(bar,text=tr('Save'),command=commit).pack(side='right')
    tk.Button(bar,text=tr('Cancel'),command=win.destroy).pack(side='right')
    win.bind('<Escape>',lambda e:win.destroy())
    win.grab_set()
