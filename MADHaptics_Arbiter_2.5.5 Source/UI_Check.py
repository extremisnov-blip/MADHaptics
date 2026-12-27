"""Run after Run.cmd with .build-env/Scripts/python.exe UI_Check.py on Windows."""
import tkinter as tk
import FinalTest,desktop,languages,skins,sys
sys.argv.append('--config-only')
root=tk.Tk()
fail=[]
root.report_callback_exception=lambda *e:fail.append(str(e[1]))
app=desktop.App(root,FinalTest.Runtime)
before=app.values()
try:
    for skin in skins.NAMES:
        app.skin.set(skin)
        for code in languages.PACKS:
            languages.code=code
            languages.apply(app)
            root.update_idletasks()
            assert app.values()==dict(before,skin=skin),(skin,code)
            for column in (app.left,app.right):
                assert column.winfo_reqheight()<=column.winfo_height(),(skin,code,column.winfo_reqheight(),column.winfo_height())
            assert not fail,fail
    print('Language, skin and preference checks passed.')
finally:root.destroy()
