"""MADHaptics Arbiter 2.5.5 Windows entry point."""
import tkinter as tk
from FinalTest import Runtime
from desktop import App
if __name__=='__main__':
    import sys
    from pathlib import Path
    if '--bundle-check' in sys.argv:
        from catalog import HERE
        import json
        for name in ('build.json','movement_candidates.json','seed.json','event_catalog.json','clip_index_cache.json','supplemental_index.json','paired_clips.json','audio_targets.json'):
            json.loads((HERE/name).read_text(encoding='utf-8-sig'))
        for name in ('anchors.js','audio_observer.js','probes.c','clips.csv'):
            if not (HERE/name).stat().st_size:raise RuntimeError(name)
    if '--bundle-check' not in sys.argv:
        from launcher import enter
        enter(App,Runtime)
        raise SystemExit
    import psutil,pystray
    from PIL import Image
    import pystray._win32
    root=tk.Tk()
    if '--bundle-check' in sys.argv:root.withdraw()
    app=App(root,Runtime)
    if '--bundle-check' in sys.argv:
        import experimental_panel
        # Exercise the packaged UI without touching hardware or saving preferences.
        root.update_idletasks()
        dialog=experimental_panel.show(app,preview=True)
        root.update_idletasks()
        dialog.destroy()
        from skins import NAMES
        from desktop import prefs
        failures=[]
        root.report_callback_exception=lambda *exc:failures.append(str(exc[1]))
        import languages
        if len(languages.PACKS)!=28:raise RuntimeError('Missing language files')
        before=app.values()
        for code in ('es','zh-CN','ar','zorp','en'):
            languages.code=code
            languages.apply(app)
            root.update_idletasks()
            if app.values()!=before:raise RuntimeError('Language changed settings')
        for theme in NAMES:
            app.skin.set(theme)
            app.change_skin()
            root.update_idletasks()
            root.chrome.redraw()
        for feel in prefs.FEELS:
            app.controls['driving_feel'].current(prefs.FEELS.index(feel))
            app.sync_driving()
            if prefs.feel(app.values())!=feel:raise RuntimeError('Driving feel failed startup check')
        if failures:raise RuntimeError(str(failures))
        root.destroy()
        Path('bundle.ok').write_text('Arbiter 2.5.5')
    else:root.mainloop()
