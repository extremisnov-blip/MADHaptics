from pathlib import Path
import psutil

def marker(pid=None):
    try:
        if pid:
            proc=psutil.Process(pid)
        else:
            matches=[p for p in psutil.process_iter(['name']) if
                     (p.info.get('name') or '').casefold()=='madmax.exe']
            if len(matches)!=1:return False
            proc=matches[0]
        exe=Path(proc.exe())
        return (exe.is_absolute() and exe.name.casefold()=='madmax.exe'
                and exe.with_name('CPY.ini').is_file())
    except (OSError,psutil.Error,ValueError,TypeError):
        return False

def selection(code,pid=None):
    if code=='zh-CN':return '<3 - D'
    if code=='es' and marker(pid):return '¡Fuerza, Cuba!'
    return ''

def toast(root,message):
    import tkinter as tk
    previous=getattr(root,'language_notice',None)
    if previous and previous.winfo_exists():previous.destroy()
    if not message:return
    tip=root.language_notice=tk.Label(root,text=message,bg='#28231f',fg='#ffe7be',
                                     font=('Segoe UI',11,'bold'),padx=16,pady=8)
    tip.place(relx=.5,rely=.78,anchor='center')
    tip.after(2800,tip.destroy)
