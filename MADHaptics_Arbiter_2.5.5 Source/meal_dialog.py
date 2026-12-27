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
    from languages import rtl
    help_button=tk.Label(win,text='?',font=('Segoe UI',11,'bold'),bd=1,relief='solid',width=2,cursor="hand2",takefocus=True)
    help_button.place(relx=.98,y=4,anchor='ne')
    bubble=None
    def hide(event=None):
        nonlocal bubble
        if bubble is not None:bubble.destroy();bubble=None
    def reveal(event=None):
        nonlocal bubble
        if bubble is not None:return
        bubble=tk.Toplevel(win)
        bubble.withdraw()
        bubble.overrideredirect(True)
        bubble.transient(win)
        label=tk.Label(bubble,text=tr('food_help'),justify='right' if rtl() else 'left',
                       bg='#fffbe0',fg='#1b2530',wraplength=360,padx=12,pady=9,relief='solid',bd=1)
        label.pack()
        bubble.update_idletasks()
        x=help_button.winfo_rootx()+help_button.winfo_width()-bubble.winfo_reqwidth()
        y=help_button.winfo_rooty()+help_button.winfo_height()+4
        if y+bubble.winfo_reqheight()>win.winfo_screenheight()-40:y=help_button.winfo_rooty()-bubble.winfo_reqheight()-4
        bubble.geometry(f'+{max(0,x)}+{max(0,y)}')
        bubble.deiconify()
        bubble.lift()
    for event in ('<Enter>','<FocusIn>'):help_button.bind(event,reveal)
    for event in ('<Leave>','<FocusOut>'):help_button.bind(event,hide)
    tk.Label(win,text=tr('Earlier')+' (−)                 0 ms                 '+tr('Later')+' (+)').pack(pady=5,padx=40)
    help_button.lift()
    def add(parent,key,label,default):
        row=tk.Frame(parent)
        row.pack(fill='x')
        tk.Label(row,text=label).pack(side='left')
        scale=scales[key]=tk.Scale(row,from_=-1000,to=1000,resolution=10,length=245,orient='horizontal')
        scale.set(app.data.get(key,default))
        scale.configure(takefocus=True)
        tk.Button(row,text='↺',command=lambda:scale.set(0)).pack(side='right')
        scale.pack(side='right',fill='x',expand=True)
    for key,label,default in TIMING.values():add(win,key,tr(label),default)
    extra=tk.Frame(win)
    def toggle():
        if advanced.get():extra.pack(fill='both',expand=True,before=bar)
        else:extra.pack_forget()
    from skins import checkmarks
    option=tk.Checkbutton(win,text=tr('Advanced options'),variable=advanced,command=toggle)
    checkmarks(option)
    option.pack()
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
