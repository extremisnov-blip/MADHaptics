"""Arbiter window furniture, palettes and terminal."""
import os
import languages as lang
from compact_ui import outline
from collections import deque
import tkinter as tk
from tkinter import ttk

NAMES=('Wasteland','Glossy','Windows XP','Windows 98')
# workspace, panel, text, accent, outline, hint, button
PALETTE={
 'Wasteland':('#252421','#242627','#fff2d7','#ffc388','#866144','#38322c','#403b34'),
 'Glossy':('#100e22','#2c2b49','#f5f3ff','#c9bcff','#66638c','#242340','#393454'),
 'Windows XP':('#ece9d8','#ece9d8','#151515','#003399','#aca899','#ffffe1','#faf9f4'),
 'Windows 98':('#c0c0c0','#c0c0c0','#000000','#000080','#808080','#ffffe1','#c0c0c0')}
from pathlib import Path
from functools import lru_cache

@lru_cache(None)
def art(name):
    return tk.PhotoImage(file=str(Path(__file__).with_name('art')/(name+'.png')))

def blend(a,b,x):
    return '#'+''.join('%02x'%round(int(a[i:i+2],16)*(1-x)+int(b[i:i+2],16)*x) for i in (1,3,5))

def title(app,win,label,close,mini=False):
    c=tk.Canvas(win,width=1,height=36,bd=0,highlightthickness=0)
    c.pack(fill='x',side='top')
    win.chrome=c
    def draw(*args):
        if lang.code=='zorp':
            c.delete('all')
            c.create_text(16,18,text='MADHaptics   /   ZORP 2.5.5',fill='#9bff77',anchor='w')
            return
        width=c.winfo_width()
        if width<3:return
        skin=app.skin.get()
        classic=skin=='Windows 98'
        xp=skin=='Windows XP'
        rust=skin=='Wasteland'
        height=40 if rust else 24 if classic else 30 if xp else 32
        if int(c['height'])!=height:c.configure(height=height)
        c.delete('all')
        if rust:
            c.create_image(0,0,image=art('header'),anchor='nw')
            c.create_line(0,height-2,width,height-2,fill='#dc7840',width=2)
            key='MADHAPTICS' if mini and win is getattr(app,'root',None) else label.upper().replace(' ','_')
            logo=art(key)
            c.create_image(36,height//2,image=logo,anchor='w')
            if key=='MADHAPTICS':
                c.create_text(52+logo.width(),height//2,text='ARBITER    /    2.5.5',anchor='w',fill='#fff2d7',font=('Segoe UI',10,'bold'))
        elif skin=='Glossy':
            # Pearl surface with a soft blue-to-lilac reflection.
            for x in range(0,width,3):
                p=x/width
                tint=blend('#6440c9','#25243c',p)
                v=blend(tint,'#8871ff',.28*(1-abs(2*p-1)))
                c.create_line(x,0,x,height,width=3,fill=v)
            c.create_line(0,1,width,1,fill='white')
            c.create_line(0,height-1,width,height-1,fill='#7564a7')
        elif classic:
            for x in range(width):
                c.create_line(x,0,x,height,fill=blend('#000080','#1084d0',x/width))
        else:
            stops=('#6ba9ff','#1261e0','#0854d5','#073da9') if xp else ('#769bb8','#345d7d','#173e5d','#0b263f')
            for y in range(height):
                f=y/(height-1)
                color=blend(*stops[:2],f*2) if f<.5 else blend(*stops[2:],f*2-1)
                c.create_line(0,y,width,y,fill=color)
        cy=height//2
        if getattr(app,'logo',None):c.create_image(16,cy,image=app.logo)
        if not rust:c.create_text(32 if getattr(app,'logo',None) else 10,cy,text=label,anchor='w',fill='#faf9ff' if skin=='Glossy' else 'white',
                      font=('Tahoma' if classic or xp else 'Segoe UI',9 if classic else 11,'bold'))
    c.bind('<Configure>',draw);c.redraw=draw
    win.bind('<Map>',lambda e:win.after_idle(draw) if e.widget==win else None,add='+')
    win.protocol('WM_DELETE_WINDOW',close)

def surface(w, key):
    # Cover the entire frame, including its internal padding.
    if key:
        if not hasattr(w,'steel'):
            w.steel=tk.Label(w,anchor='nw',bd=0,highlightthickness=0)
            w.steel.is_surface=True
        w.steel.configure(image=art(key))
        w.steel.place(x=0,y=0,relwidth=1,relheight=1,bordermode='outside')
        w.steel.lower()
    elif hasattr(w,'steel'):
        w.steel.place_forget()

def checkmarks(w):
    """Keep native checkbox semantics with explicit, high-contrast glyphs."""
    if not hasattr(w,'tick_icons'):
        icons=[]
        for on in (False,True):
            im=tk.PhotoImage(master=w,width=18,height=14)
            im.put('#85909a',to=(0,0,14,14))
            im.put('#1466af' if on else '#222831',to=(1,1,13,13))
            if on:
                for x,y in [(3,7),(4,8),(5,9),(6,8),(7,7),(8,6),(9,5),(10,4)]:
                    im.put('#ffffff',to=(x,y-1,x+2,y+1))
            icons.append(im)
        w.tick_icons=icons
    w.configure(indicatoron=False,image=w.tick_icons[0],selectimage=w.tick_icons[1],
        compound='right' if lang.rtl() else 'left',relief='flat',offrelief='flat',
        selectcolor=w.cget('background'),padx=0,pady=0)

def material(w,rust):
    if isinstance(w,(tk.Frame,tk.LabelFrame)):
        surface(w,'options' if rust else None)
        return
    if not isinstance(w,(tk.Label,tk.Checkbutton)) or getattr(w,'is_surface',False):return
    check=isinstance(w,tk.Checkbutton)
    if not rust:
        if hasattr(w,'metal_defaults'):
            w.configure(**w.metal_defaults)
            if check:w.pack_configure(fill='x',anchor='center')
        return
    if w.cget('textvariable') or getattr(w,'is_warning',False):return
    if w.cget('image') and not hasattr(w,'metal_defaults'):return
    if not hasattr(w,'metal_defaults'):
        w.metal_defaults={k:w.cget(k) for k in ('image','compound','bd','highlightthickness','highlightbackground','padx','pady')}
    # Tk fills the unused portion of an expanded checkbutton with a solid
    # system colour. Let the textured parent occupy that space instead.
    if check:w.pack_configure(fill='none',anchor='e' if lang.rtl() else 'w')
    from tkinter.font import Font
    font=Font(font=w.cget('font'))
    width=max(1,font.measure(w.cget('text'))+4)
    height=font.metrics('linespace')+2
    tile=tk.PhotoImage(width=width,height=height)
    w.tile=tile
    def align(event=None):
        if not w.winfo_exists() or str(w.cget('image'))!=str(tile):return
        src=art('options')
        x=max(0,w.winfo_x()+(w.winfo_width()-width-1 if check else 0))
        y=max(0,w.winfo_y()+(w.winfo_height()-height)//2)
        x=min(x,max(0,src.width()-width))
        y=min(y,max(0,src.height()-height))
        tile.tk.call(str(tile),'copy',str(src),'-from',x,y,min(src.width(),x+width),min(src.height(),y+height))
    w.configure(image=tile,compound='center',bd=0,padx=0,pady=0,highlightthickness=1 if check else 0,highlightbackground='#23201c')
    if getattr(w,'texture_binding',None):w.unbind('<Configure>',w.texture_binding)
    w.texture_binding=w.bind('<Configure>',align,add='+')
    w.after_idle(align)

def menu_surface(w,rust):
    if not rust:
        if hasattr(w,'menu_defaults'):
            w.configure(**w.menu_defaults)
        return
    from tkinter.font import Font
    if not hasattr(w,'menu_defaults'):
        w.menu_defaults={k:w.cget(k) for k in ('image','compound','padx','pady','bd','highlightthickness','activeforeground','fg')}
    font=Font(font=w.cget('font'))
    width=font.measure(w.cget('text'))+8
    height=font.metrics('linespace')+6
    tile=tk.PhotoImage(width=width,height=height)
    w.menu_tile=tile
    def align(event=None):
        if not w.winfo_exists() or str(w.cget('image'))!=str(tile):return
        src=art('options')
        x=max(0,min(w.winfo_x(),src.width()-width))
        tile.tk.call(str(tile),'copy',str(src),'-from',x,0,x+width,height)
    w.configure(image=tile,compound='center',padx=0,pady=0,bd=0,highlightthickness=0,
                fg='#fff2d7',activeforeground='#fff2d7')
    outline(w,w.cget('bg'),'#fff2d7','#ffc388')
    if getattr(w,'menu_binding',None):w.unbind('<Configure>',w.menu_binding)
    w.menu_binding=w.bind('<Configure>',align,add='+')
    align()
    w.after_idle(align)

def restyle(app,win):
    name=app.skin.get();bg,card,ink,accent,border,hint,button=PALETTE[name]
    alien=lang.code=='zorp'
    if alien:
        bg,card,ink,accent,border,hint,button=('#061a0b','#102d18','#d2ffc8','#9bff77','#408d50','#153e23','#24592b')
    rust=name=='Wasteland' and not alien
    glass=name=='Glossy'
    if rust:
        if not hasattr(win,'metal_base'):
            win.metal_base=tk.Label(win,image=art('base'),anchor='nw',bd=0)
        win.metal_base.place(x=0,y=0,relwidth=1,relheight=1)
        win.metal_base.lower()
    elif hasattr(win,'metal_base'):win.metal_base.place_forget()
    if os.name=='nt':
        win.attributes('-alpha',.94 if name=='Glossy' else 1.0)
    style=ttk.Style()
    style.configure('TCombobox',padding=0,foreground='black',background=button,arrowcolor=accent,bordercolor=border)
    style.map('TCombobox',**{k:[('readonly',v),('!disabled',v)] for k,v in
        dict(foreground='#111111',fieldbackground='white',selectbackground='white',selectforeground='#111111').items()})
    style.configure('TButton',background=button,bordercolor=border,relief='raised',padding=(6,2))
    style.map('TButton',background=[('pressed',border),('active','#fff1ca' if name=='Windows XP' else '#d7eafa')])
    style.configure('Launch.TButton',font=('Tahoma',-12,'bold'),foreground='white' if name=='Glossy' else ink)
    style.map('Launch.TButton',background=[('disabled',border),('pressed',accent),('active','#2473a8' if name=='Glossy' else button),('!disabled',accent if name=='Glossy' else button)])
    if glass or rust:
        style.map('TCombobox',**{k:[('readonly',v),('!disabled',v)] for k,v in
            dict(foreground=ink,fieldbackground='#39271c' if rust else bg,selectbackground='#39271c' if rust else bg,selectforeground=ink).items()})
        style.map('Launch.TButton',background=[('disabled','#46415c'),('pressed','#5030b4'),('active','#8465ff'),('!disabled','#6747d8')])
    if rust:
        style.map('Launch.TButton',background=[('disabled','#46403c'),('pressed','#743418'),('active','#c35321'),('!disabled','#a23e15')])
    style.configure('TButton',foreground=ink,lightcolor=border,darkcolor=border)
    style.map('TButton',foreground=[('disabled','#9895ac' if glass or rust else '#777777'),('active','#17132f'),('!disabled',ink)])
    style.map('Launch.TButton',foreground=[('!disabled','white' if glass or rust else ink)])
    muted='#969696' if rust or glass or alien else '#777777'
    inactive='#383838' if rust or glass or alien else '#d0d0d0'
    def visit(w,inside=False):
        if isinstance(w,tk.Toplevel) and w!=win:return
        if isinstance(w,tk.Canvas) and getattr(w,'panel',False):
            w.configure(bg=bg)
            w.glass=glass
            w.rust=rust
            w.caption(rust)
            w.paint()
        if isinstance(w,tk.LabelFrame):
            inside=True
            w.configure(bg=card,fg=accent,font=('Tahoma',-12,'bold'),relief='flat' if glass or rust else 'groove',bd=0 if glass or rust else 2)
        elif isinstance(w,(tk.Frame,tk.Toplevel,tk.Tk)):w.configure(bg=card if inside else bg)
        elif isinstance(w,(tk.Label,tk.Checkbutton,tk.Menubutton,tk.Button)):
            w.configure(bg=hint if getattr(w,'is_hint',False) else card if inside else bg,fg=('#ffb6ac' if glass or rust else '#902400') if str(w.cget('fg')) in ('#902400','#ffb6ac') else ink)
            if isinstance(w,tk.Checkbutton):w.configure(selectcolor='#8b4521' if rust else '#4f4179' if glass else 'white',disabledforeground='#a6a2bf' if glass or rust else '#777777')
            if isinstance(w,(tk.Checkbutton,tk.Button,tk.Menubutton)):w.configure(activebackground='#754224' if rust else '#514680' if glass else '#bed8f1',activeforeground=ink)
        if isinstance(w,(tk.Label,tk.Menubutton,tk.Button,tk.Checkbutton,tk.LabelFrame)):
            if not hasattr(w,'original_font'):w.original_font=w.cget('font')
            w.configure(font=('Segoe UI',-12,'bold' if isinstance(w,tk.LabelFrame) else 'normal') if name=='Glossy' else w.original_font)
        if isinstance(w,(tk.Checkbutton,tk.Label,tk.Button)):w.configure(disabledforeground=muted)
        if isinstance(w,tk.Checkbutton):checkmarks(w)
        elif inside:material(w,rust)
        elif isinstance(w,tk.Frame):
            strip=any(isinstance(child,tk.Menubutton) for child in w.winfo_children())
            surface(w,('options' if strip else 'base') if rust else None)
        elif isinstance(w,(tk.Menubutton,tk.Button)) and any(isinstance(child,tk.Menubutton) for child in w.master.winfo_children()):
            menu_surface(w,rust)
        if getattr(w,"is_warning",False):w.configure(bg="#fff1cb",fg="#512900")
        if isinstance(w,tk.Menu):
            w.configure(bg=card,fg=ink,activebackground=ink,activeforeground=card,selectcolor=accent)
        if isinstance(w,(tk.Menubutton,tk.Button)):
            if any(isinstance(child,tk.Menubutton) for child in w.master.winfo_children()):
                outline(w,w.cget('bg'),ink,accent)
            else:w.configure(fg=ink,activebackground=ink,activeforeground=card)
        if isinstance(w,tk.Canvas):w.configure(bg=card if getattr(w,'red_button',False) else bg)
        if isinstance(w,tk.Checkbutton) and alien:w.configure(selectcolor=w.cget("bg"),activebackground=button,activeforeground=ink)
        for child in w.winfo_children():visit(child,inside)
    visit(win)
    win.chrome.redraw()
    if alien:
        style.map('TButton',foreground=[('disabled',border),('!disabled',ink)],background=[('active',card),('!disabled',button)])
        win.chrome.delete('all')
        win.chrome.configure(bg=bg)
        win.chrome.create_text(16,18,text='MADHaptics   /   ZORP 2.5.5',fill=accent,anchor='w')
        style.map('Launch.TButton',background=[('disabled',card),('!disabled',button)],foreground=[('!disabled',ink)])
        style.map('TCombobox',fieldbackground=[('readonly',card)],foreground=[('readonly',ink)])

    for key,value in [('foreground',muted),('selectforeground',muted),('arrowcolor',muted),
                      ('fieldbackground',inactive),('background',inactive),('selectbackground',inactive)]:
        old=style.map('TCombobox',query_opt=key)
        style.map('TCombobox',**{key:[('disabled',value)]+[row for row in old if row[0]!='disabled']})
    for widget in ('TCheckbutton','TRadiobutton'):
        style.map(widget,foreground=[('disabled','#808080')])
    style.map('Launch.TButton',foreground=[('disabled',muted),('!disabled','white' if glass or rust else ink)])

class Console:
    def __init__(self,app):
        self.app=app;self.lines=deque(maxlen=1200);self.window=None
    def say(self,text):
        self.lines.append(str(text))
        if self.window and self.window.state()!='withdrawn':self.append(str(text))
    def append(self,text):
        b=self.box;b.configure(state='normal');b.insert('end',text+'\n')
        if int(b.index('end-1c').split('.')[0])>1500:b.delete('1.0','301.0')
        b.see('end');b.configure(state='disabled')
    def toggle(self):
        if not self.app.show_terminal.get():
            if self.window:self.window.withdraw()
            return
        if not self.window:
            win=self.window=tk.Toplevel(self.app.root);win.title('Arbiter Terminal');win.geometry('690x370')
            def hide():
                self.app.show_terminal.set(False);win.withdraw()
            title(self.app,win,'Arbiter Terminal',hide,True)
            self.box=tk.Text(win,bg='black',fg='#dfdfdf',font=('Consolas',10),wrap='word',bd=0,padx=4,pady=2)
            scroll=ttk.Scrollbar(win,command=self.box.yview);scroll.pack(side='right',fill='y')
            self.box.configure(yscrollcommand=scroll.set);self.box.pack(fill='both',expand=True)
        self.window.deiconify();self.window.lift()
        self.box.configure(state='normal');self.box.delete('1.0','end');self.append('\n'.join(self.lines))

def panel(parent,label):
    shell=tk.Canvas(parent,width=1,height=1,highlightthickness=0,bd=0)
    shell.pack(fill='x',pady=1)
    shell.panel=True
    shell.glass=False; shell.rust=False
    box=tk.LabelFrame(shell,text=label,padx=3,pady=1,relief='groove')
    box.pack(fill='x',padx=4,pady=2)
    def caption(rust):
        if rust and lang.code=="en":
            box.pack_configure(padx=3,pady=1)
            key=label.split(' (')[0].upper().replace(' ','_')
            if not hasattr(box,'badge'):
                box.badge=tk.Label(box,image=art(key),bg='#242627',bd=0,compound='left',text='   (Intended)' if '(Intended)' in label else '')
            box.configure(labelwidget=box.badge)
        else:
            box.pack_configure(padx=4,pady=2)
            box.configure(labelwidget='',text=lang.tr(label))
    shell.caption=caption
    def paint(event=None):
        shell.delete('rim')
        if shell.rust:
            offset=sum(map(ord,label))
            shell.create_image(-offset%350-350,-offset%600-600,image=art('base'),anchor='nw',tags='rim')
            return
        if not shell.glass:return
        w,h=shell.winfo_width()-2,shell.winfo_height()-2
        if min(w,h)<24:return
        def curve(x,y,r):
            return [x+r,y,w-r,y,w,y,w,y+r,w,h-r,w,h,w-r,h,x+r,h,x,h,x,h-r,x,y+r,x,y]
        shell.create_polygon(curve(1,1,15),smooth=True,splinesteps=20,fill='#2c2b49',outline='#77709d',tags='rim')
        shell.create_line(2,h-18,2,16,2,2,16,2,w*.6,2,smooth=True,width=2,fill='#9581e6',tags='rim')
        shell.create_line(4,h-16,4,17,4,4,17,4,w*.45,4,smooth=True,width=2,fill='#584597',tags='rim')
        shell.create_line(5,18,5,5,18,5,w*.25,5,smooth=True,fill='#4b3b80',tags='rim')
    shell.paint=paint
    shell.bind('<Configure>',paint)
    return box
