"""Arbiter support windows. Local tips only."""
import languages
from languages import tr
import json,webbrowser,hashlib,struct
from pathlib import Path
import tkinter as tk
from tkinter import ttk


REPO='https://github.com/extremisnov-blip/MADHaptics'
def inspect_game(path):
    digest=hashlib.sha256()
    with open(path,'rb') as f:
        head=f.read(4096)
        if head[:2]!=b'MZ':raise ValueError('Unexpected executable format')
        off=struct.unpack_from('<I',head,60)[0]
        f.seek(off)
        pe=f.read(84)
        if pe[:4]!=b'PE\0\0':raise ValueError('Missing executable header')
        size=struct.unpack_from('<I',pe,80)[0]
        f.seek(0)
        for chunk in iter(lambda:f.read(1024*1024),b''):digest.update(chunk)
    ref=json.loads((Path(__file__).parent/'MaxObserver'/'build.json').read_text())['size']
    return dict(image_size=size,expected_size=ref,sha256=digest.hexdigest(),size_match=size==ref)

def dialog(app,name):
    win=tk.Toplevel(app.root)
    win.title(tr(name))
    win.transient(app.root)
    win.resizable(False,False)
    page=tk.Frame(win,padx=12,pady=10)
    page.pack()
    win.bind('<Escape>',lambda e:win.destroy())
    win.grab_set()
    return page

def about(app):
    import compact_ui
    page=dialog(app,'About')
    app.surprise.count=0
    head=tk.Frame(page)
    head.pack(fill='x',pady=4)
    tk.Label(head,text='MADHaptics 2.5  ·  extremisnov-blip  ·  MIT').pack(side='left')
    ttk.Button(head,text='GitHub',command=lambda:webbrowser.open(REPO)).pack(side='right')
    app.fun=compact_ui.circle(page,app.surprise.click)


def troubleshoot(app):
    page=dialog(app,'Troubleshoot')
    box=tk.LabelFrame(page,text=tr('Troubleshoot'),padx=6,pady=3)
    box.pack(fill='x')
    tips=[        ('Vibration suddenly stopped','Check the battery, try a wired connection and reconnect the controller. Stop and start Arbiter again.'),
        ('No feedback or missing triggers','Connect one controller. Try a different Hardware output option and restart the session. XInput provides two main motors only. Check the impulse settings and disable unused virtual controllers.'),
        ('Game connection failed','Load into gameplay with the supported Steam version. Run both apps at the same permission level and press Start Arbiter.'),
        ('Report a problem','Enable Detailed diagnostics before starting. Reproduce the issue, choose Stop and restore and save a copy of the newest logs from Results beside Arbiter. Check for personal details before posting. Include the controller, connection, output option and steps to reproduce in a GitHub issue.')]
    index=[0]
    title=tk.StringVar(page)
    detail=tk.StringVar(page)
    warning=tk.StringVar(page)
    line=tk.StringVar(page)
    def refresh(step=0):
        index[0]=(index[0]+step)%len(tips)
        i=index[0]
        name,text=tips[i]
        if languages.code!='en':
            name=['Controller','Hardware output','Start Arbiter','Detailed diagnostics (keep sessions)'][i]
            text=['Check battery and USB cable.','Use one controller and restart Arbiter.','Start the Steam game first.','Before sharing logs, remove personal details.'][i]
        title.set(f'{i+1}/4   '+tr(name))
        detail.set(tr(text))
        warning.set(tr('warning'))
        line.set(joke(app))
    app.refresh_about=refresh
    nav=tk.Frame(box)
    nav.pack(fill='x')
    for arrow,step,side in [('‹',-1,'left'),('›',1,'right')]:
        tk.Button(nav,text=arrow,width=3,command=lambda step=step:refresh(step)).pack(side=side)
    tk.Label(nav,textvariable=title).pack(fill='x')
    tk.Label(box,textvariable=detail,wraplength=545,justify='left').pack(fill='x',pady=3)
    warn=tk.Label(box,textvariable=warning,wraplength=545,justify='left',padx=4,pady=3)
    warn.is_warning=True
    warn.pack(fill='x')
    row=tk.Frame(box)
    row.pack(fill='x',pady=2)
    ttk.Button(row,text='GitHub Issues',command=lambda:webbrowser.open(REPO+'/issues')).pack(side='right')
    tk.Label(row,textvariable=line,wraplength=405).pack(side='left')
    refresh()

def joke(app):
    from easter import marker
    code=languages.code
    strings=languages.PACKS.get(code,{}).get('strings',{})
    if code=='es':
        session=getattr(getattr(app.worker,'suppress',None),'session',None)
        if marker(getattr(session,'pid',None)):return strings.get('joke_cpy','')
    return strings.get('joke','')
