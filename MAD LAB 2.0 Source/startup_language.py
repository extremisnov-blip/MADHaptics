"""First-launch language selection, with English fallback for untranslated UI strings."""
import json,sys
from pathlib import Path
from PySide6.QtCore import Qt,QEvent,QObject
from PySide6.QtWidgets import QDialog,QVBoxLayout,QComboBox,QLabel,QPushButton,QCheckBox

ASSETS=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
def packs():
    result={}
    for f in (ASSETS/'locales').glob('*.json'):
        try:result[f.stem]=json.loads(f.read_text(encoding='utf8'))
        except (OSError,ValueError):pass
    return result

class Language(QObject):
    def __init__(self,config):
        super().__init__()
        self.path=Path(config)/'language.json'
        self.packs=packs()
        try:self.code=json.loads(self.path.read_text(encoding='utf8'))['language']
        except (OSError,ValueError,KeyError,TypeError):self.code=None
        if self.code not in self.packs:self.code=None
    def tr_text(self,s):
        return self.packs.get(self.code,{}).get('strings',{}).get(s,s)
    def choose(self):
        d=QDialog()
        d.setWindowTitle('MAD LAB · Language')
        d.setWindowModality(Qt.WindowModality.ApplicationModal)
        d.setWindowFlag(Qt.WindowType.WindowCloseButtonHint,False)
        layout=QVBoxLayout(d)
        layout.addWidget(QLabel('Choose your language'))
        combo=QComboBox()
        for code,pack in sorted(self.packs.items(),key=lambda item:item[1]['name'].casefold()):
            combo.addItem(pack['name'],code)
        combo.setCurrentIndex(max(0,combo.findData('en')))
        layout.addWidget(combo)
        ok=QPushButton('Continue');layout.addWidget(ok)
        def save():
            code=combo.currentData()
            try:
                self.path.parent.mkdir(parents=True,exist_ok=True)
                self.path.write_text(json.dumps({'language':code}),encoding='utf8')
            except OSError:
                ok.setText('Could not save — retry')
                return
            self.code=code;d.accept()
        ok.clicked.connect(save)
        d.exec()
        return bool(self.code)
    def eventFilter(self,obj,event):
        if event.type()==QEvent.Type.Polish:
            if isinstance(obj,(QLabel,QPushButton,QCheckBox)) and not obj.property('footage'):
                original=obj.text()
                translated=self.tr_text(original)
                if translated!=original:obj.setText(translated)
            elif isinstance(obj,QDialog):obj.setWindowTitle(self.tr_text(obj.windowTitle()))
        return False
