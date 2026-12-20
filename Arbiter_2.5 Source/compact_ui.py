"""Compact desktop controls, independent of the motor scheduler."""
import tkinter as tk

def size(sw,sh):
    return min(620,max(320,int(sw*.94))),min(610,max(300,sh-90))

def outline(w,background,ink,accent):
    w.configure(fg=ink,activeforeground=ink,activebackground=background,
                highlightthickness=1,highlightbackground=background,
                highlightcolor=accent,bd=0,relief='flat')
    if isinstance(w,tk.Button):w.configure(overrelief='flat')
    w.hover_colors=(background,accent)
    if not getattr(w,'outline_ready',False):
        w.outline_ready=True
        w.bind('<Enter>',lambda e:w.configure(highlightbackground=w.hover_colors[1]),add='+')
        w.bind('<Leave>',lambda e:w.configure(highlightbackground=w.hover_colors[0]),add='+')

def hit(x,y):
    return (x-18)**2+(y-18)**2<=16**2

def circle(parent,action):
    c=tk.Canvas(parent,width=36,height=36,highlightthickness=0,bd=0,takefocus=True)
    c.red_button=True
    c.pack()
    c.create_oval(2,2,34,34,fill='#600e16',outline='#41070a')
    face=c.create_oval(3,3,33,31,fill='#e33235',outline='#ff7470')
    c.create_arc(7,6,29,25,start=55,extent=75,style='arc',outline='#ff9b93',width=2)
    focus=c.create_oval(1,1,35,35,outline='#ff9933',state='hidden')
    c.timer=None
    c.armed=False
    def reset():
        c.timer=None
        c.itemconfigure(face,fill='#e33235')
    def pulse():
        if c.timer is not None:c.after_cancel(c.timer)
        c.itemconfigure(face,fill='#8c101a')
        c.timer=c.after(145,reset)
    def press(e):
        c.armed=hit(e.x,e.y)
        if c.armed:
            c.focus_set()
            pulse()
    def release(e):
        ok=c.armed and hit(e.x,e.y)
        c.armed=False
        if ok:action()
    def key(e):
        pulse()
        action()
        return 'break'
    c.bind('<ButtonPress-1>',press)
    c.bind('<ButtonRelease-1>',release)
    c.bind('<Motion>',lambda e:c.configure(cursor='hand2' if hit(e.x,e.y) else ''))
    c.bind('<FocusIn>',lambda e:c.itemconfigure(focus,state='normal'))
    c.bind('<FocusOut>',lambda e:c.itemconfigure(focus,state='hidden'))
    c.bind('<KeyRelease-space>',key)
    c.bind('<KeyRelease-Return>',key)
    from languages import tr
    tk.Label(parent,text=tr('Button that does nothing'),pady=0).pack()
    return c

def fit(app):
    """Measure translated labels after layout and compress only when necessary."""
    from tkinter.font import Font
    if not app.root.winfo_ismapped():return
    for col in (app.left,app.right):
        if col.winfo_width()<100:continue
        crowded=col.winfo_reqheight()>col.winfo_height()
        def adjust(parent):
            for w in parent.winfo_children():
                if isinstance(w,(tk.Checkbutton,tk.Label)) and not getattr(w,'is_surface',False):
                    text=w.cget('text')
                    if not text or w.cget('textvariable'):continue
                    available=col.winfo_width()-48 if isinstance(w,tk.Checkbutton) else w.winfo_width()-4
                    if available<40:continue
                    font=Font(font=w.cget('font'))
                    if crowded or font.measure(text)>available:
                        for px in (11,10):
                            font.configure(size=-px)
                            if font.measure(text)<=available:break
                        w.configure(font=('Segoe UI',-px))
                adjust(w)
        adjust(col)
