"""Showcase transport, developer tools and editable Arbiter profile."""
import json,re,time,bisect
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import Qt,QSize,QPoint,QUrl,QTimer,QPropertyAnimation
from PySide6.QtGui import QActionGroup
from PySide6.QtWidgets import (QMenu,QPushButton,QLabel,QCheckBox,QComboBox,QSpinBox,
    QMessageBox,QFileDialog,QInputDialog,QDialog,QVBoxLayout,QLineEdit,QWidget,QHBoxLayout,QListWidgetItem)
from sets import DEFAULT,profile,replay
from release_state import read_json,write_json
from device_view import MODELS

GROUPS={
'Feedback':'native_intensity vehicle_triggers combat_triggers movement_triggers counter telegraph_intensity',
'Driving':'driving_feel trigger_strength drive_cruise drive_turbulence strong_rpm top_pressure boost_haptics strong_ramming fifth_gear_intensity pressure',
'Combat & weapons':'basic combat_intensity stronger_final_blows strangle topdog thunder_execution shotgun_reload shotgun sniper',
'On foot':'food drink fuel refill jump flash climbing ladders zipline strong_zipline evade adrenaline',
'Food timing · milliseconds':' '.join(profile.FOOD_DEFAULTS),
'Arbiter export only':'backend output experimental translate adaptive shifts pads auto_scan auto_tray auto_close diagnostics verbose skin'}
NAMES=dict(telegraph_intensity='Counter Telegraph',native_intensity='Rumble strength',drive_cruise='Adaptive Cruising',drive_turbulence='High-Speed Turbulence',
 strong_rpm='Strong RPM kicks',top_pressure='Stronger Top Speed Pressure',strong_ramming='Stronger Ramming Effect',
 basic='Basic hits and weapon fallback',combat_intensity='Basic hit rumble',strangle='Stealth strangle',
 topdog='Top Dog executions (experimental)',thunder_execution='Thunderstick executions',flash='Flashlight click',
 counter='Counter vibrations',adrenaline='Adrenaline heartbeat',food='Eating food',refill='Water refill',fuel='Fueling',
 drink='Drinking',trigger_strength='Impulse strength',translate='Trigger translation',adaptive='Adaptive triggers',
 shifts='Shift kicks',pads='Trackpad haptics',pressure='Legacy trigger pressure',auto_tray='Minimize to tray',
 verbose='Detailed diagnostic terminal',output='Motor adaptation')
CHOICES=dict(profile.VALUES,driving_feel=profile.FEELS,native_intensity=profile.SIMPLE)
LABELS=dict(profile.LABELS,native_intensity=['Default','Low','High','Very High','Mad Max'],
 output=['Automatic','Two motors'],experimental=['Off','DualShock 4','DualSense','Steam Deck','Steam Controller','Virtual'])

from PySide6.QtWidgets import QToolTip
from PySide6.QtCore import QEvent

class HintButton(QPushButton):
    def event(self,event):
        if event.type()==QEvent.Type.Enter and self.toolTip():
            QToolTip.showText(self.mapToGlobal(self.rect().bottomLeft()),self.toolTip(),self)
        elif event.type()==QEvent.Type.Leave:
            QToolTip.hideText()
        return super().event(event)

class Studio:
    def init_studio(self,head,left,transport):
        self.wait_custom=False;self.pool=ThreadPoolExecutor(1)
        self.profile_path=self.config/'arbiter25-settings.json'
        try:self.saved=profile.public(read_json(self.profile_path,DEFAULT))
        except (ValueError,TypeError):self.saved=DEFAULT.copy()
        self.lab_settings=self.saved.copy()
        self.resume_lab=False;self.custom=None;self.pending=None;self.auto_resume=False
        self.job_timer=QTimer(self);self.job_timer.timeout.connect(self.complete_job)
        self.cal=QTimer(self);self.cal.setTimerType(Qt.TimerType.PreciseTimer);self.cal.setSingleShot(True);self.cal.timeout.connect(self.calibrated)
        self.overlay=QLabel('',self.video,Qt.WindowType.ToolTip|Qt.WindowType.FramelessWindowHint)
        self.overlay.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.overlay.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.fade=QPropertyAnimation(self.overlay,b'windowOpacity',self)
        self.fade.setDuration(1000);self.fade.setStartValue(1.);self.fade.setEndValue(0.)
        self.fade.finished.connect(self.overlay.hide)
        dev=QPushButton('Developer');menu=QMenu(dev);self.dev_menu=menu;dev.setMenu(menu);head.addWidget(dev)
        menu.addAction('P.T.S. · Presentation range',self.edit_pts)
        sub=menu.addMenu('Controller layout · visuals only')
        self.layouts=QActionGroup(self)
        for k,name in [(None,'Automatic'),*MODELS.items()]:
            action=sub.addAction(name);action.setData(k);action.setCheckable(True)
            self.layouts.addAction(action);action.setChecked(k==self.svc.layout_override)
            action.triggered.connect(lambda checked,key=k:self.vis.select_layout(key))
        note=QLabel('Playing Mad Max yourself can feel different. Try the mod in game before judging the feedback.')
        note.setWordWrap(True);note.setFixedWidth(225);note.setObjectName('notice');left.addWidget(note)
        self.names=read_json(self.config/'titles.json')
        self.rename_count=0;self.rename_key=None

    def add_clip(self,c):
        key=c['path'].name
        c['title']=self.names.get(key,c['title'])
        row=QListWidgetItem();self.list.addItem(row)
        w=QWidget();line=QHBoxLayout(w);line.setContentsMargins(5,7,5,7)
        dot=QPushButton();dot.setFixedSize(12,12);dot.setStyleSheet('background:white;border-radius:6px;padding:0;border:none')
        dot.clicked.connect(lambda:self.rename_clip(c,row))
        line.addWidget(dot);label=QLabel(c['title']);label.setWordWrap(True)
        label.setTextFormat(Qt.TextFormat.PlainText);label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        label.setStyleSheet('background:transparent;color:'+('#efbc70' if c['error'] else '#ffffff'))
        line.addWidget(label,1);w.setToolTip(c['error'] or key);w.setStyleSheet('background:transparent')
        label.setProperty("footage",True);w.setFixedWidth(196);row.setSizeHint(QSize(198, max(44,w.heightForWidth(196))))
        self.list.setItemWidget(row,w)
    def rename_clip(self,c,row):
        key=c['path'].name
        self.rename_count=self.rename_count+1 if self.rename_key==key else 1;self.rename_key=key
        if self.rename_count<10:return
        self.rename_count=0
        d=QDialog(self);d.setWindowTitle('Rename footage');l=QVBoxLayout(d)
        edit=QLineEdit(c['title']);edit.setMaxLength(50);l.addWidget(edit)
        ok=QPushButton('Save');ok.clicked.connect(d.accept);l.addWidget(ok)
        joke=QLabel('Get the hell out of here');joke.setStyleSheet('font-size:10px;color:#90979e');l.addWidget(joke)
        if d.exec() and edit.text().strip():
            self.names[key]=edit.text().strip();write_json(self.config/'titles.json',self.names)
            c['title']=self.names[key];self.list.itemWidget(row).findChild(QLabel).setText(c['title'])
            row.setSizeHint(QSize(198,max(44,self.list.itemWidget(row).heightForWidth(196))))
            if self.list.currentItem()==row:self.title.setText(c['title'])

    def lab_widgets(self,l):
        self.lab_note=QLabel('Apply settings to preview changes in Custom. Intended and Native Rumble stay unchanged.')
        self.lab_note.setWordWrap(True);l.addWidget(self.lab_note)
        self.lab_controls={}
        for label,fn in [('Apply settings',self.save_lab),('Save named preset',self.preset),('Load preset',self.load_preset),
                         ('Export settings for Arbiter',self.export_lab),('Reset to defaults',lambda:self.fill(DEFAULT))]:
            b=HintButton(label);b.clicked.connect(fn);l.addWidget(b)
            if label=='Apply settings':
                self.save_button=b
                b.setStyleSheet('QPushButton:enabled{background:#1668c6;border:1px solid #399aff;color:white;} QPushButton:enabled:hover{background:#217ee0;} QPushButton:disabled{background:#252a30;color:#89919c;}')
                b.setToolTip('<p style="white-space:pre">Applies your changes to Custom playback in MAD LAB.<br>Intended, Native Rumble and your Arbiter file stay unchanged.</p>')
            elif label=='Export settings for Arbiter':
                self.export_button=b
                b.setToolTip('Exports your applied settings to Documents/MADHaptics Settings.<br>Replaces arbiter25-settings.json after confirmation. If the folder<br>or file is missing, it is created for Arbiter to load on its next launch.')
        self.section=QComboBox()
        for g in GROUPS:self.section.addItem(self.local(g),g)
        l.addWidget(self.section)
        self.rows={}
        for group,keys in GROUPS.items():
            for key in keys.split():
                name=NAMES.get(key,key.replace('_ms','').replace('_',' ').capitalize())
                if key in profile.FOOD_DEFAULTS:
                    name=' '.join(self.local(t.capitalize()) for t in name.split()[1:]) or name
                    name=('Critter · ' if 'tear' in key or 'bite' in key else 'Can · ' if 'scoop' in key or 'chew' in key or 'discard' in key else '')+name
                row=QWidget();col=QVBoxLayout(row);col.setContentsMargins(1,2,1,2)
                choices=CHOICES.get(key)
                if key in profile.FOOD_DEFAULTS:
                    cb=QSpinBox();cb.setRange(-1000,1000);cb.setSingleStep(10);cb.setSuffix(' ms')
                    cb.valueChanged.connect(lambda v,k=key:self.change(k,v))
                elif isinstance(DEFAULT[key],bool) or choices==('on','off'):
                    cb=QCheckBox(name)
                    cb.toggled.connect(lambda v,k=key:self.change(k,v if isinstance(DEFAULT[k],bool) else ('on' if v else 'off')))
                else:
                    cb=QComboBox()
                    labels=LABELS.get(key,())
                    for i,v in enumerate(choices):cb.addItem(self.local(labels[i] if len(labels)==len(choices) else v.replace('_',' ').title()),v)
                    cb.currentIndexChanged.connect(lambda i,k=key,w=cb:self.change(k,w.currentData()))
                if not isinstance(cb,QCheckBox):col.addWidget(QLabel(name))
                if key=='telegraph_intensity':
                    cb.setToolTip('Optional incoming attack warnings from HUD icons. Repeated HUD updates can produce extra cues. Off by default.')
                col.addWidget(cb);l.addWidget(row);self.rows[key]=(row,group);self.lab_controls[key]=cb
        self.section.currentIndexChanged.connect(self.lab_refresh);self.fill(self.saved)

    def change(self,key,value):
        self.lab_settings[key]=value;self.lab_refresh()
    def fill(self,d):
        self.lab_settings=d.copy()
        for key,w in self.lab_controls.items():
            w.blockSignals(True);v=d[key]
            if isinstance(w,QSpinBox):w.setValue(v)
            elif isinstance(w,QCheckBox):w.setChecked(v is True or v=='on')
            else:w.setCurrentIndex(w.findData(v))
            w.blockSignals(False)
        self.lab_refresh()
    def lab_refresh(self,*args):
        d=self.lab_settings;legacy=d['driving_feel']=='legacy'
        self.save_button.setEnabled(d!=self.saved)
        QTimer.singleShot(0,self.fit_tab)
        for key,(row,group) in self.rows.items():
            row.setVisible(group==self.section.currentData())
            enabled={'strong_zipline':d['zipline']=='on','combat_intensity':d['basic'],'verbose':d['diagnostics'],
             'trigger_strength':not legacy and d['vehicle_triggers']=='on','drive_turbulence':not legacy,
             'drive_cruise':not legacy,'pressure':legacy,'fifth_gear_intensity':legacy}.get(key,True)
            row.setEnabled(enabled and (key not in profile.FOOD_DEFAULTS or d['food']))
    def fit_tab(self):
        page=self.tabs.currentWidget()
        if page:
            page.layout().activate()
            self.tabs.setFixedHeight(max(230,page.layout().sizeHint().height()+self.tabs.tabBar().sizeHint().height()+12))
    def save_lab(self):
        try:
            d=profile.public(self.lab_settings);profile.save(d,self.profile_path)
        except Exception as e:QMessageBox.warning(self,'Save failed',str(e));return False
        self.saved=d;self.fill(d);self.prepare_custom();return True
    def preset(self):
        name,ok=QInputDialog.getText(self,'Save named preset','Preset name')
        if not ok:return
        if not re.fullmatch(r'[\w -]{1,48}',name.strip()):QMessageBox.warning(self,'Invalid name','Use letters, numbers, spaces or hyphens.');return
        dest=self.config/'Presets'/name.strip()/self.profile_path.name
        if dest.exists() and QMessageBox.question(self,'Replace preset?',name)!=QMessageBox.StandardButton.Yes:return
        if self.save_lab():self.write_profile(dest)
    def load_preset(self):
        path,_=QFileDialog.getOpenFileName(self,'Load preset',str(self.config/'Presets'),'Arbiter (*.json)')
        if path:
            try:self.fill(profile.public(json.loads(Path(path).read_text(encoding='utf-8-sig'))))
            except Exception as e:QMessageBox.warning(self,'Preset unavailable',str(e))
    def write_profile(self,path):
        try:profile.save(self.saved,path)
        except Exception as e:QMessageBox.warning(self,'Export failed',str(e))
    def export_lab(self):
        target=profile.PATH
        if self.lab_settings!=self.saved:
            QMessageBox.information(self,'Unapplied changes','Apply settings before exporting your changes to Arbiter.')
            return
        if target.exists() and QMessageBox.question(self,'Replace Arbiter settings?',
                f'Replace your current settings at {target} with the applied MAD LAB settings?',
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        try:profile.save(self.saved,target)
        except Exception as e:QMessageBox.warning(self,'Export failed',str(e));return
        QMessageBox.information(self,'Settings exported',f'Arbiter will load these settings on its next launch.\n{target}')

    def prepare_custom(self):
        if self.pending:self.pending.cancel()
        self.custom=None;self.pending=None
        if not self.data or 'archive' not in self.data:return
        self.adapted=bool(self.svc.backend and self.svc.backend.channels==2)
        self.pending=self.pool.submit(replay,self.data,self.saved.copy(),self.adapted)
        self.job_timer.start(75)
    def complete_job(self):
        if self.pending and not self.pending.done():return
        self.job_timer.stop()
        if not self.pending:return
        try:self.custom=self.pending.result()
        except Exception as e:
            self.cancel_cal();self.resume_lab=False
            self.notice.setText('Custom unavailable · '+str(e));self.mode='hybrid';self.check_modes()
        self.pending=None
        if (self.auto_resume or self.wait_custom) and not self.cal.isActive():self.calibrated()
    def lab_tab(self,i):
        self.lab_active=i==1
        self.tabs.widget(1-i).setSizePolicy(self.ignore_policy)
        self.tabs.widget(i).setSizePolicy(self.page_policy)
        self.tabs.updateGeometry();self.fit_tab();self.right_scroll.verticalScrollBar().setValue(0)
        if i:
            self.resume_lab=self.player.isPlaying() or self.auto_resume
            self.cancel_cal();self.player.pause();self.svc.stop()
        elif self.resume_lab:
            self.resume_lab=False;self.auto_resume=True;self.calibrated()
    def check_modes(self):
        for key,b in self.modes.items():b.setChecked(key==self.mode)
    def set_mode(self,m):
        if m==self.mode or self.lab_active:self.check_modes();return
        if m=='custom' and not (self.custom or self.pending):
            self.notice.setText('Select a replayable .madlab file first.');self.check_modes();return
        resume=self.player.isPlaying() or self.auto_resume
        self.cancel_cal();self.player.pause();self.svc.stop()
        self.mode=m;self.check_modes();self.auto_resume=resume
        self.toast(self.local('calibrating..'),True);self.cal.start(2000)
    def cancel_cal(self):
        self.wait_custom=False;self.cal.stop();self.auto_resume=False;self.overlay.hide()
    def calibrated(self):
        if self.mode=='custom' and self.pending:
            self.wait_custom=True;self.toast('Preparing Custom…',True);return
        self.wait_custom=False;self.overlay.hide();resume=self.auto_resume;self.auto_resume=False
        if resume and self.data and not (self.lab_active or self.in_setup or self.starting):self.player.play()
    def toast(self,text,bottom=False,guide=False):
        if not self.video.isVisible():return
        w=self.overlay;self.fade.stop();w.setWindowOpacity(1);w.setText(text)
        w.setStyleSheet('background:#b0101216;color:white;border-radius:12px;padding:10px;font-size:'+('14px' if bottom else '34px'))
        w.setWordWrap(guide)
        w.setMaximumWidth(min(390,self.video.width()-24) if guide else 16777215)
        w.adjustSize();r=self.video.rect()
        w.move(self.video.mapToGlobal(r.center())-w.rect().center() if not bottom else self.video.mapToGlobal(r.bottomLeft())+QPoint((r.width()-w.width())//2,-w.height()-12))
        w.show()
        if guide or not bottom:
            self.fade.setDuration(3400 if guide else 1000)
            self.fade.setKeyValueAt(.7,1. if guide else .3)
            self.fade.start()
