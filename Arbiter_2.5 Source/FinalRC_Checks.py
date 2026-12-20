import unittest, tempfile
from pathlib import Path
from unittest.mock import patch,MagicMock
import asi_config as ini, settings_panel as prefs, food25 as food
import languages as lang, surprise,easter,availability
class FinalRC(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        self.ini=self.root/'MADHaptics.ini'
    def test_defaults(self):
        self.assertEqual(ini.launch_profile(self.root),prefs.BASE)
        self.assertEqual(ini.read('MADHaptics.ini'),prefs.BASE)
        for raw in ('bad','[MADHaptics]\nschema=2','[MADHaptics]\nschema=1\nfood=maybe','[MADHaptics]\nschema=1\nfood_bite_1_ms=1111'):
            self.ini.write_text(raw)
            self.assertEqual(ini.launch_profile(self.root),prefs.BASE)
    def test_profiles(self):
        for name in prefs.FEELS:
            v=prefs.select(dict(prefs.BASE,food_tear_1_ms=-650,food_maggots_ms=300,native=True,skin='Glossy',shotgun='off',counter='50%',diagnostics=True),name)
            ini.export(self.ini,v)
            self.assertEqual(ini.read(self.ini),v)
            self.assertEqual(ini.launch_profile(self.root),v)
    def test_food_identity(self):
        plan=food.schedule({})
        for n in (1,2,3):
            for t in range(-1000,8000):
                self.assertEqual(food.shifted(n,t,plan),food.frame(n,t)[1])
    def test_parts(self):
        for kind,parts in food.PARTS.items():
            for title,start,length in parts:
                plan=food.schedule({food.partkey(title):-100})
                self.assertEqual(food.shifted(kind,start-100,plan),food.frame(kind,start)[1])
                self.assertNotEqual(food.shifted(kind,start-100,plan),food.ZERO)
    def test_languages(self):
        self.assertEqual(len(lang.PACKS),28)
        for key,pack in lang.PACKS.items():
            self.assertEqual(set(pack['strings'])-{'joke_cpy'},set(lang.PACKS['en']['strings']))
            self.assertTrue(all(v for k,v in pack['strings'].items() if k!='joke'))
            with patch.object(lang,'code',key):
                self.assertEqual(lang.rtl(),key in ('ur','he','ar','fa'))
                for k in ('combat_intensity','driving_feel','adrenaline','counter','shotgun','evade','trigger_strength','backend','fifth_gear_intensity'):
                    labels=prefs.LABELS[k]
                    self.assertEqual(len(set(map(lang.tr,labels))),len(labels),(key,k))
        self.assertEqual(lang.match('zh_HK'),'zh-TW')
        self.assertEqual(lang.match('pt_BR'),'pt-BR')
        self.assertEqual(lang.match('es_CU'),'es')
        self.assertEqual(lang.match('unknown'),'en')
    def test_toasts(self):
        with patch('easter.psutil.Process') as process:
            process.return_value.exe.return_value=str(self.root/'MadMax.exe')
            self.assertFalse(easter.selection('es',10))
            (self.root/'CPY.ini').touch()
            self.assertEqual(easter.selection('es',10),'¡Fuerza, Cuba!')
            process.side_effect=PermissionError()
            self.assertFalse(easter.selection('es',10))
            self.assertEqual(easter.selection('zh-CN'),'<3 - D')
            self.assertFalse(easter.selection('zh-TW'))
    def test_button(self):
        b=surprise.Button(Path('videos.txt'))
        self.assertEqual(len(surprise.videos(b.path)),15)
        with patch('surprise.webbrowser.open') as browser:
            for i in range(90):
                b.click()
                self.assertEqual(browser.call_count,(i+1)//30)
            calls=browser.call_args_list
            self.assertNotEqual(calls[0],calls[1])
            self.assertNotEqual(calls[1],calls[2])
    def test_dependencies(self):
        inactive=availability.blocked(True,False,False,False,True,False)
        self.assertTrue(set(('trigger_strength','pressure','adaptive','shifts','timing','combat_intensity','adapt','backend','verbose'))<=inactive.keys())
        for k in ('counter','drive_turbulence','shotgun_reload','adrenaline'):
            self.assertNotIn(k,inactive)
        self.assertEqual(set(availability.blocked(True,True,True,True,False,True)),{'pressure','fifth_gear_intensity'})
        self.assertEqual(set(availability.blocked(False,True,True,True,False,True)),{'trigger_strength','drive_cruise','drive_turbulence'})
    def test_fixed_native(self):
        stale=dict(prefs.BASE,native=False,redirect='off')
        for v in [prefs.read_profile(stale),prefs.public(stale)]:
            self.assertEqual((v['native'],v['redirect']),(True,'on'))
        ini.export(self.ini,stale)
        self.assertTrue(ini.read(self.ini)['native'])
    def test_documents(self):
        self.assertEqual(prefs.PATH.parent.name,'MADHaptics Settings')
        self.assertEqual(prefs.PATH.parent.parent,prefs.documents())
        dest=self.root/'Documents'/'MADHaptics Settings'/'arbiter25-settings.json'
        old=self.root/'legacy.json'
        with patch.object(prefs,'PATH',dest),patch.object(prefs,'LEGACY',old):
            prefs.save(dict(prefs.BASE,food=False),old)
            self.assertFalse(prefs.load()['food'])
            self.assertTrue(dest.exists())
            prefs.save(dict(prefs.BASE,food=True))
            self.assertTrue(prefs.load()['food'])
            self.assertIn('"food": false',old.read_text())
    def test_no_import_or_profile_export(self):
        from desktop import App
        for method in ('load','import_asi','export'):
            self.assertFalse(hasattr(App,method))
        self.assertTrue(hasattr(App,'export_asi'))
