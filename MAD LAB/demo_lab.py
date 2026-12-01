"""MAD LAB 1.0.1 showcase and haptic experimentation."""
import json, logging, sys, time
from pathlib import Path

ROOT = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent
LOGS = ROOT / 'Logs'
LOGS.mkdir(exist_ok=True)
for n in range(1, 100000):
    try:
        logfile = LOGS / f'DemoLab_{n:04}.log'
        stream = logfile.open('x', encoding='utf-8', buffering=1)
        break
    except FileExistsError:
        pass
logging.basicConfig(stream=stream, level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s %(message)s')
log = logging.getLogger('demo')
log.info('MAD LAB 1.0.1 launch %s Python %s platform %s', n, sys.version, sys.platform)

from PySide6.QtCore import Qt, QTimer, QUrl, QPoint, QRectF, QEasingCurve, QEvent
from PySide6.QtGui import QDesktopServices, QShortcut, QKeySequence, QColor, QPainter, QPixmap, QIcon, QPainterPath, QPen, QFont, QTransform
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget,
    QPushButton, QSlider, QCheckBox, QComboBox, QMessageBox, QDialog, QFileDialog,
    QSpinBox, QFrame, QSizePolicy, QSizeGrip, QTabWidget, QScrollArea, QLineEdit, QTextEdit, QStackedWidget, QMenu
)
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget

from controller import Service, project_output
from timeline import ZERO, TRACK, catalog, frame
from visualizer import ControllerView
# Source tree uses the canonical Arbiter core; the Windows builder includes it unchanged.
if not getattr(sys,'frozen',False):
    shared = ROOT.parent / 'Arbiter'
    required = ('intensity_settings.py', 'replay.py', 'MadMax_HapticArbiter_Capture.py', 'native_origin.py', 'fifth_gear.py')
    core = shared if all((shared / name).is_file() for name in required) else ROOT / 'replay_core'
    sys.path.insert(0, str(core))
from intensity_settings import OPTIONS,LABELS,DISPLAY,DESCRIPTIONS,DEFAULTS,save_settings
from lab_playback import playback_levels,replay_available
from gear_preview import build_preview, preview_at, phase_at, legacy_vehicle_tracks, DURATION as GEAR_PREVIEW_DURATION
from release_state import read_json,write_json,device_key,lookup_review,save_review,parse_pts,format_pts,bounds,pts_path

STYLE = '''
QWidget{color:#eceff2;font-family:"Segoe UI Variable","Segoe UI",Arial,sans-serif;font-size:12px;font-weight:600;}
QDialog,QMessageBox,QComboBox QAbstractItemView{background:#15181c;}
QFrame#windowShell[maximized="true"]{border:0;border-radius:0;}
QFrame#titleBar[maximized="true"]{border-radius:0;}
QFrame#windowShell{background:#0f1114;border:1px solid #2f3338;border-radius:0;}
QFrame#titleBar{background:#15181c;border-radius:0;border-radius:0;}
QLabel#heading{font-size:22px;font-weight:800;color:#ef454b;letter-spacing:1px;}
QLabel#section{font-size:11px;font-weight:800;color:#a9b1ba;letter-spacing:2px;}
QPushButton,QComboBox,QSpinBox{background:#1d2126;border:1px solid #393e44;border-radius:0;padding:9px 11px;color:#f0f2f4;font-weight:700;}
QPushButton:hover,QComboBox:hover,QSpinBox:hover{border-color:#ef454b;background:#252a30;}
QPushButton:checked{background:#ef454b;color:#0f1114;border-color:#ef454b;}
QScrollArea{background:transparent;border:0;}
QScrollArea QWidget#playbackPanel{background:#0f1114;}
QTabWidget::pane{border:1px solid #393e44;background:#15181c;}
QTabBar::tab{background:#1d2126;color:#c3c8cf;padding:8px 15px;border:1px solid #393e44;}
QTabBar::tab:selected{color:#fff;background:#381a1d;border-color:#ef454b;}
QPushButton:disabled{color:#747981;border-color:#2a2e33;background:#171a1e;}
QListWidget{background:#14171a;border:1px solid #2f3439;border-radius:0;outline:none;}
QListWidget::item{padding:10px 11px;border-radius:0;}
QListWidget::item:selected{background:#381a1d;color:#fff5f5;}
QSlider::groove:horizontal{height:6px;background:#353a40;border-radius:0;}
QSlider::handle:horizontal{width:16px;margin:-5px 0;background:#ef454b;border-radius:0;}
QCheckBox{spacing:8px;}
QCheckBox::indicator{width:16px;height:16px;border:1px solid #52575d;border-radius:0;background:#15191d;}
QCheckBox::indicator:checked{background:#ef454b;border-color:#ef454b;}
QLabel#notice{font-weight:700;color:#c3c8cf;}
QLabel#subtle{font-size:10px;color:#9aa1a9;font-weight:700;}
QPushButton#closeBtn{background:#31181a;border:1px solid #5f2c30;color:#ffdfe1;}
QPushButton#minBtn,QPushButton#maxBtn{background:#1d2126;}
QPushButton#alertBtn{color:#ffb7bb;border-color:#a14449;background:#241417;font-size:16px;font-weight:800;}
QPushButton#modeNative{font-family:Arial,sans-serif;font-weight:400;}
QFrame#card{background:#15181c;border:1px solid #2f3439;border-radius:0;}
'''


def button(text, action=None, check=False, name=None, width=None):
    b = QPushButton(text)
    if name:
        b.setObjectName(name)
    b.setCheckable(check)
    if action:
        b.clicked.connect(action)
    if width:
        b.setFixedWidth(width)
    return b


def fmt(ms):
    return f'{int(ms)//60000:02d}:{int(ms)//1000%60:02d}'


class SplashCover(QWidget):
    """One window, painted cover: no second top-level splash or separate taskbar entry."""
    def __init__(self, parent, on_done):
        super().__init__(parent)
        self.on_done=on_done;self.started=time.monotonic()
        image=ROOT/'Splash_MadMax.jpg'
        if not image.is_file():image=Path(getattr(sys,'_MEIPASS',ROOT))/'Splash_MadMax.jpg'
        self.pix=QPixmap(str(image));log.info('Splash asset path=%s loaded=%s',image,not self.pix.isNull())
        logo=ROOT/'Mad_Lab_Logo.png'
        if not logo.is_file():logo=Path(getattr(sys,'_MEIPASS',ROOT))/'Mad_Lab_Logo.png'
        self.logo=QPixmap(str(logo));log.info('Splash logo path=%s loaded=%s',logo,not self.logo.isNull())
        self.setGeometry(parent.rect());self.show();self.raise_()
        self.timer=QTimer(self);self.timer.timeout.connect(self.advance);self.timer.start(16)
    def advance(self):
        if time.monotonic()-self.started>=3.0:
            self.timer.stop();self.hide();self.on_done();self.deleteLater()
        else:self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        elapsed=time.monotonic()-self.started
        rect=QRectF(self.rect());clip=QPainterPath();clip.addRect(rect);p.setClipPath(clip)
        p.setOpacity(max(0,min(1,(3.0-elapsed)/.65)))
        if self.pix.isNull():p.fillRect(rect,QColor('#0f1114'))
        else:
            # Cover, not stretch: crop equally on the long dimension.
            w,h=self.pix.width(),self.pix.height();scale=max(rect.width()/w,rect.height()/h);sw,sh=rect.width()/scale,rect.height()/scale
            p.drawPixmap(rect,self.pix,QRectF((w-sw)/2,(h-sh)/2,sw,sh))
        p.setOpacity(max(0,min(1,(1.95-elapsed)/.65)))
        if not self.logo.isNull():
            scale=min(rect.width()*.64/self.logo.width(),rect.height()*.65/self.logo.height())
            w,h=self.logo.width()*scale,self.logo.height()*scale
            p.drawPixmap(QRectF(rect.center().x()-w/2,rect.center().y()-h/2,w,h),self.logo,QRectF(self.logo.rect()))
        p.end()



class Setup(QWidget):
    def __init__(self, parent, svc):
        super().__init__(parent)
        self.svc = svc
        self.main=parent
        self.setObjectName('setupPage')
        self.results = {}
        self.current = None
        self.queue = []
        self.busy = False
        self.test_timer=QTimer(self);self.test_timer.setSingleShot(True);self.test_timer.timeout.connect(self.ask);self.last_diag=0.;self.last_auto=0.;self.last_activity=0.
        layout=QHBoxLayout(self);layout.setContentsMargins(20,20,20,20);layout.setSpacing(24)
        diag=QVBoxLayout();layout.addLayout(diag,1)
        heading=QLabel('CONTROLLER / DIAGNOSTICS');heading.setObjectName('heading');diag.addWidget(heading)
        self.warning=QLabel();self.warning.setWordWrap(True);self.warning.setStyleSheet('color:#efc56a;');diag.addWidget(self.warning)
        self.details=QTextEdit();self.details.setReadOnly(True);self.details.setStyleSheet('background:#15181c;border:1px solid #393e44;padding:10px;');diag.addWidget(self.details,1)
        diag.addWidget(button('Open logs', lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(LOGS)))))
        right_scroll=QScrollArea();right_scroll.setWidgetResizable(True);right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff);right_widget=QWidget();l=QVBoxLayout(right_widget);right_scroll.setWidget(right_widget);layout.addWidget(right_scroll,2)
        self.heading = QLabel('Detecting controller — press some buttons')
        self.heading.setObjectName('heading')
        self.heading.setWordWrap(True)
        l.addWidget(self.heading)
        self.status = QLabel('Scanning…')
        self.status.setWordWrap(True)
        l.addWidget(self.status)
        self.route = QComboBox()
        self.route.addItem('MInput — automatic', 'minput')
        self.route.addItem('X1nput unified — USB / Bluetooth', 'x1nput')
        self.route.addItem('Automatic (WGI first)', 'auto')
        self.route.addItem('Direct Windows.Gaming.Input', 'wgi')
        self.route.addItem('Direct Bluetooth HID', 'hid')
        self.route.addItem('X1nput USB only', 'x1nput-usb')
        self.route.addItem('X1nput Bluetooth only', 'x1nput-bluetooth')
        self.route.addItem('XInput (two-motor)', 'xinput')
        for m in ('gameinput', 'wgi', 'hidapi'):
            self.route.addItem('SDL3 / ' + m + ' (experimental)', 'sdl:' + m)
        l.addWidget(self.route)
        try:
            pref = json.loads((ROOT / 'Config' / 'controller_config.json').read_text(encoding='utf-8')).get('preferred_route', 'minput')
            idx = self.route.findData(pref)
            if idx >= 0:
                self.route.setCurrentIndex(idx)
        except Exception:
            pass
        self.rescan = button('Rescan', self.scan)
        self.test = button('Start motor qualification', self.start)
        l.addWidget(self.rescan)
        l.addWidget(self.test)
        self.cancel_test_button=button('Cancel motor test',self.cancel_test);self.cancel_test_button.hide();l.addWidget(self.cancel_test_button)
        self.vis=ControllerView();self.vis.setMinimumHeight(150);self.vis.setMaximumHeight(290);self.vis.test_arrows=True;l.addWidget(self.vis,1)
        self.question = QLabel('Feel the sequence of motor pulses, then confirm once. If any fail, select the affected tests.')
        self.question.setWordWrap(True)
        l.addWidget(self.question)
        row = QHBoxLayout(); self.answers = []
        for label, value in [('All felt correct', 'pass'), ('Something was wrong / unsure', 'fail')]:
            b = button(label, lambda checked=False, v=value: self.answer(v))
            b.setEnabled(False)
            row.addWidget(b)
            self.answers.append(b)
        l.addLayout(row)
        l.addStretch()
        self.fault_box=QWidget();self.fault_layout=QVBoxLayout(self.fault_box);self.fault_box.hide();l.addWidget(self.fault_box)
        self.continue_button=button('Continue to MAD LAB',self.finish);l.addWidget(self.continue_button)
        self.route.currentIndexChanged.connect(self.route_changed)
        self.poll = QTimer(self)
        self.poll.timeout.connect(self.activity)
        self.poll.start(33)
        if self.svc.backend:
            idx=self.route.findData(self.svc.selected_route)
            if idx>=0:self.route.setCurrentIndex(idx)
            self.heading.setText('Current controller');self.test.setEnabled(True)
        else:self.test.setEnabled(False)
        self.update_details()

    def update_details(self):
        b=self.svc.backend
        self.status.setText(self.svc.device_label+'\n'+self.svc.status)
        rows=[]
        for d in self.svc.rows:
            if d.get('module')=='HID':rows.append(f"HID: {d.get('vendor_id',0):04X}:{d.get('product_id',0):04X} · {d.get('connection','Unknown')} · {d.get('product','')}")
            else:rows.append(str(d.get('module',''))+': '+str(d.get('status',d.get('error',d.get('slots',d.get('count','available'))))))
        self.details.setPlainText('\n\n'.join([self.svc.device_label, self.svc.status, f'Output channels: {b.channels if b else 0} (API capability, not physical proof)', f'Writes: {self.svc.write_count}  |  Write errors: {self.svc.errors}', *rows]))
        warning=[]
        warning.append('1.0 is designed primarily for Xbox One / Series controllers. Other devices use compatibility routes.')
        if not b:warning.append('! Connect one controller or continue in visual-only mode.')
        elif not self.svc.qualified:warning.append('! Motor qualification is recommended, not required.')
        else:warning.append('Motor qualification: approved')
        if b and ('wgi' in b.name.lower() or 'windows.gaming.input' in b.name.lower()):warning.append('! WGI is focus-limited; physical intensity may differ.')
        if b and b.channels==2:warning.append('! Two-channel output; impulse effects are omitted unless fallback is enabled.')
        self.warning.setText('\n'.join(warning))
    def route_changed(self):
        if self.svc.selected_route != self.route.currentData():
            self.test.setEnabled(False)
            self.status.setText('New route selected — click Rescan before testing.')
        elif self.svc.backend:
            self.test.setEnabled(True)
            self.status.setText(self.svc.status)

    def activity(self):
        now=time.monotonic()
        if not self.busy and not self.svc.backend and now-self.last_auto>=3 and self.route.currentData() in ('minput','auto','x1nput','xinput','wgi'):
            self.last_auto=now;self.scan()
        if now-self.last_diag>=1:
            self.last_diag=now;self.update_details()
        if self.busy and self.current and self.svc.backend is self.test_backend:
            self.vis.set_frame(self.current[1] if self.svc.test_until and time.monotonic()<self.svc.test_until else ZERO,(0,0))
        else:self.vis.set_frame(ZERO,(0,0))
        if now-self.last_activity>=.2:
            self.last_activity=now
            if self.svc.input_activity() and self.heading.text().startswith('Detecting'):
                self.heading.setText('Controller input detected');log.info('Input activity confirmed')

    def scan(self):
        self.svc.stop(); self.results = {}; self.current = None; self.queue = []; self.busy = False; self.poll.start(33)
        self.heading.setText('Detecting controller — press some buttons')
        status = self.svc.scan(self.route.currentData())
        suffix = '' if self.svc.backend else '\nTry reconnecting, closing Steam or disabling Steam Input, then rescan.'
        self.status.setText(self.svc.device_label + "\n" + status + suffix)
        self.main.restore_review();self.update_details()
        self.test.setEnabled(bool(self.svc.backend))
        for b in self.answers:
            b.setEnabled(False)

    def start(self):
        if not self.svc.backend or self.svc.selected_route != self.route.currentData():
            return
        self.svc.qualified = False
        self.svc.enabled = False
        self.fault_box.hide();self.continue_button.setEnabled(False);self.cancel_test_button.show()
        self.results = {}
        self.test.setEnabled(False)
        self.rescan.setEnabled(False)
        self.route.setEnabled(False)
        self.test_generation=self.svc.scan_generation
        self.test_backend=self.svc.backend
        self.queue = [('Left body motor', (0, 0, 40, 0)), ('Right body motor', (0, 0, 0, 40))]
        if self.svc.backend.channels == 4:
            self.queue += [('Left impulse trigger', (45, 0, 0, 0)), ('Right impulse trigger', (0, 45, 0, 0)), ('Both triggers only', (40, 40, 0, 0)), ('All four motors', (35, 35, 35, 35))]
        else:
            self.queue += [('Both body motors', (0, 0, 40, 40))]
        self.core_count = len(self.queue)
        self.queue += [('Short body pulse', (0, 0, 30, 30)), ('Low intensity body pulse', (0, 0, 15, 15))]
        self.test_names=[name for name,_ in self.queue]
        self.api_failures=set()
        self.next()

    def next(self):
        for b in self.answers:
            b.setEnabled(False)
        if not self.svc.backend or self.svc.scan_generation!=self.test_generation or self.svc.backend is not self.test_backend:
            self.current=None;self.busy=False;self.svc.stop();self.svc.qualified=False
            self.question.setText('Controller changed during qualification; rescan and test again.')
            self.rescan.setEnabled(True);self.route.setEnabled(True);self.test.setEnabled(bool(self.svc.backend));self.continue_button.setEnabled(True);self.cancel_test_button.hide();self.vis.set_frame(ZERO,(0,0));self.update_details();return
        if not self.queue:
            self.current=None;self.busy=False;self.svc.stop();self.vis.set_frame(ZERO,(0,0));self.continue_button.setEnabled(True);self.cancel_test_button.hide()
            self.question.setText('Did all pulses feel correct? Confirm once or select faulty tests.')
            for b in self.answers:b.setEnabled(True)
            return
        self.current = self.queue.pop(0)
        name, v = self.current
        self.question.setText('Testing: ' + name + ' — feel the pulse. For trigger-only tests, check whether vibration is local to the trigger rather than the grips.')
        self.busy = True
        self.vis.set_frame(v,(0,0))
        self.pulse_errors = self.svc.errors
        seconds = 1.8 if name not in ('Short body pulse',) else .20
        ok = self.svc.pulse(v, seconds)
        self.pulse_ok = ok
        log.info('Qualification pulse %s accepted=%s seconds=%.2f', name, ok, seconds)
        self.test_timer.start(round(seconds * 1000) + 150)

    def cancel_test(self):
        self.test_timer.stop();self.svc.stop();self.queue=[];self.current=None;self.busy=False;self.vis.set_frame(ZERO,(0,0));self.cancel_test_button.hide();self.continue_button.setEnabled(True);self.rescan.setEnabled(True);self.route.setEnabled(True);self.test.setEnabled(bool(self.svc.backend));self.main.restore_review();self.question.setText('Test cancelled. You can continue without qualification.');self.update_details()

    def ask(self):
        if self.current is None:return
        self.busy=False
        if not self.pulse_ok or not self.svc.backend or self.svc.errors!=self.pulse_errors:self.api_failures.add(self.current[0])
        self.svc.stop();self.next()

    def answer(self, v):
        if self.busy or self.current is not None or not self.svc.backend:return
        if self.svc.scan_generation!=self.test_generation or self.svc.backend is not self.test_backend:return
        if v!='pass':
            while self.fault_layout.count():
                item=self.fault_layout.takeAt(0)
                if item.widget():item.widget().deleteLater()
            self.fault_layout.addWidget(QLabel('Select the tests that were missing, incorrect or uncertain:'))
            self.checks={name:QCheckBox(name) for name in self.test_names}
            for name,cb in self.checks.items():cb.setChecked(name in self.api_failures);self.fault_layout.addWidget(cb)
            self.fault_layout.addWidget(button('Save test results',self.save_faults));self.fault_box.show()
            for b in self.answers:b.setEnabled(False)
            return
        self.complete(set(self.api_failures))

    def save_faults(self):
        failed=set(self.api_failures)|{name for name,cb in self.checks.items() if cb.isChecked()}
        self.complete(failed or set(self.test_names))

    def complete(self,failed):
        if self.svc.scan_generation!=self.test_generation or self.svc.backend is not self.test_backend:return
        self.fault_box.hide();self.results={k:('fail' if k in failed else 'pass') for k in self.test_names}
        ok=not failed;self.svc.qualified=ok
        self.question.setText('Qualified — motor test approved.' if ok else 'Test saved — experimentation is still available.')
        self.test.setEnabled(bool(self.svc.backend));self.rescan.setEnabled(True);self.route.setEnabled(True)
        for b in self.answers:b.setEnabled(False)
        report={'launch':n,'backend':self.svc.backend.name,'connection':self.svc.backend.connection,'results':self.results,'qualified':ok,'inventory':self.svc.rows,'writes':self.svc.write_count,'errors':self.svc.errors}
        try:(LOGS/f'ControllerTest_{n:04}_{time.time_ns()}.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        except OSError:log.exception('Test report could not be saved')
        log.info('Qualification %s',report);self.main.store_review(report);self.update_details()

    def finish(self):
        if self.busy:return
        self.test_timer.stop();self.svc.stop();self.poll.stop();self.current=None;self.vis.set_frame(ZERO,(0,0))
        self.main.finish_setup(self)


class TitleBar(QFrame):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.setObjectName('titleBar')
        self.setFixedHeight(54)
        self.drag_pos = None
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 10, 12, 10)
        brand = QLabel('MAD LAB')
        brand.setObjectName('heading')
        lay.addWidget(brand)
        lay.addStretch()
        self.state = QLabel('READY')
        self.state.setObjectName('subtle')
        lay.addWidget(self.state)
        lay.addSpacing(14)
        self.min = button('—', lambda: self.main.showMinimized(), name='minBtn', width=38)
        self.max = button('□', self.main.full, name='maxBtn', width=38)
        self.close = button('✕', self.main.close, name='closeBtn', width=38)
        for b in (self.min, self.max, self.close):
            b.setFixedHeight(30)
            lay.addWidget(b)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.drag_pos = e.globalPosition().toPoint() - self.main.frameGeometry().topLeft()
            e.accept()

    def mouseMoveEvent(self, e):
        if self.drag_pos is not None and e.buttons() & Qt.MouseButton.LeftButton and not self.main.isMaximized():
            self.main.move(e.globalPosition().toPoint() - self.drag_pos)
            e.accept()

    def mouseReleaseEvent(self, e):
        self.drag_pos = None

    def mouseDoubleClickEvent(self, e):
        self.main.full()


class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('MAD LAB')
        icon=ROOT/'App.ico'
        if icon.is_file():self.setWindowIcon(QIcon(str(icon)))
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(1500, 900)
        self.setMinimumSize(940,690)
        self.cover=None;self.starting=True;self.last_health=0.;self.last_input=0.;self.last_reconnect=0.;self.scan_attempts=0
        self.svc = Service(ROOT)
        self.captures = []
        self.capture_signature = None
        self.data = None
        self.mode = 'hybrid'
        self.lab_settings=DEFAULTS.copy();self.lab_active=False;self.lab_error=False
        self.gear_preview_start=None;self.gear_preview_rows=None;self.legacy_gear_tracks=False
        self.last_pos = None
        self.pos_at = 0.0
        self.last_video_at = 0.0
        self.video_pts = None
        self.last_sent = None
        self.seek_active = False
        self.offset = 0
        self.last_log = 0
        self.frame_count = 0
        self.duration_checked = False
        self.duration_ok = False
        self.last_status = None
        self.in_setup = False
        self.setup_page=None;self.want_physical=True;self.review=None;self.clip_start=0;self.clip_end=0;self.countdown_remaining=0
        self.countdown=QTimer(self);self.countdown.setInterval(1000);self.countdown.timeout.connect(self.countdown_tick)
        self.last_gate = None
        self.sync_ms = 0
        self.trace_lock = __import__('threading').Lock()
        self.trace_file = (LOGS / f'PlaybackTrace_{n:04}.jsonl').open('x', encoding='utf-8', buffering=65536)
        self.svc.trace = self.trace
        self.config = ROOT / 'Config'; self.config.mkdir(exist_ok=True)
        self.caproot = ROOT/'Captures' if (ROOT/'Captures').is_dir() else Path.home() / 'Documents' / 'HF-MDK Captures'
        self.review_path=self.config/'controller_reviews.json';self.hardware_path=self.config/'hardware.json'
        self.mixed=read_json(self.hardware_path).get('trigger_fallback') is True
        try:
            saved = Path(json.loads((self.config / 'library.json').read_text(encoding='utf-8'))['folder'])
            if saved.is_dir():
                self.caproot = saved
        except Exception:
            pass
        self.caproot.mkdir(exist_ok=True)
        self.auto_route = 'minput'
        try:
            self.auto_route = json.loads((self.config / 'controller_config.json').read_text(encoding='utf-8')).get('preferred_route', 'minput')
        except Exception:
            pass

        shell_host = QWidget()
        self.setCentralWidget(shell_host)
        host_layout = QVBoxLayout(shell_host)
        self.host_layout=host_layout
        host_layout.setContentsMargins(12, 12, 12, 12)
        self.shell = QFrame()
        self.shell.setObjectName('windowShell')
        host_layout.addWidget(self.shell)
        outer = QVBoxLayout(self.shell)
        outer.setContentsMargins(0, 0, 0, 0)
        self.titlebar = TitleBar(self)
        outer.addWidget(self.titlebar)

        body_wrap = QWidget()
        body = QVBoxLayout(body_wrap)
        body.setContentsMargins(18, 16, 18, 18)
        body.setSpacing(14)
        self.pages=QStackedWidget();self.pages.addWidget(body_wrap);outer.addWidget(self.pages,1);self.body_wrap=body_wrap

        head = QHBoxLayout()
        left_head = QVBoxLayout(); left_head.setSpacing(2)
        t = QLabel('HAPTIC VISUALIZATION / SHOWCASE')
        t.setObjectName('section')
        left_head.addWidget(t)
        self.title = QLabel('Select a showcase')
        self.title.setObjectName('heading')
        left_head.addWidget(self.title)
        head.addLayout(left_head)
        head.addStretch()
        self.status = QLabel('● Controller not scanned')
        self.status.setObjectName('notice')
        head.addWidget(self.status)
        self.alert=QLabel('!');self.alert.setStyleSheet('color:#efc56a;font-size:18px;');head.addWidget(self.alert)
        head.addSpacing(10)
        head.addWidget(button('Controller setup', self.setup))
        body.addLayout(head)

        body_row = QHBoxLayout(); body_row.setSpacing(16); body.addLayout(body_row, 1)

        left = QVBoxLayout(); left.setSpacing(9)
        left.addWidget(self._section_card('CAPTURE LIBRARY'))
        self.list = QListWidget(); self.list.setFixedWidth(235); left.addWidget(self.list, 1)
        left.addWidget(button('Refresh captures', self.refresh))
        left.addWidget(button('Choose capture folder', self.choose_folder))
        left.addWidget(button('Open capture folder', lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.caproot)))))
        body_row.addLayout(left)

        center = QVBoxLayout(); center.setSpacing(10); body_row.addLayout(center, 1)
        self.video = QVideoWidget(); self.video.setMinimumSize(420, 225); self.video.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding); policy=self.video.sizePolicy();policy.setRetainSizeWhenHidden(True);self.video.setSizePolicy(policy)
        center.addWidget(self.video, 3)
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self); self.audio.setVolume(.8)
        self.player.setAudioOutput(self.audio); self.player.setVideoOutput(self.video)
        self.video.videoSink().videoFrameChanged.connect(self.video_frame)
        transport = QHBoxLayout()
        self.play = button('Play', self.toggle)
        transport.addWidget(self.play)
        self.clock = QLabel('00:00 / 00:00')
        transport.addWidget(self.clock)
        self.seek = QSlider(Qt.Orientation.Horizontal); self.seek.setRange(0, 1)
        transport.addWidget(self.seek, 1)
        self.seek.sliderPressed.connect(self.seek_start); self.seek.sliderReleased.connect(self.seek_end)
        self.seek.sliderMoved.connect(self.seek_preview); self.seek.valueChanged.connect(self.seek_key)
        self.pts_clicks=0
        self.pts_button=button('',self.pts_secret_click,name='ptsDot')
        self.pts_button.setFixedSize(16,16)
        self.pts_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.pts_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pts_button.setStyleSheet('QPushButton#ptsDot{background:#ef454b;border:0;border-radius:8px;padding:0;} QPushButton#ptsDot:hover{background:#ff6268;} QPushButton#ptsDot:pressed{background:#b93137;}')
        transport.addWidget(self.pts_button)
        self.video_full_button=button('Fullscreen', self.fullscreen);transport.addWidget(self.video_full_button)
        self.mute_button=button('🔊',self.toggle_mute);self.mute_button.setToolTip('Mute / unmute');transport.addWidget(self.mute_button)
        self.vol = QSlider(Qt.Orientation.Horizontal); self.vol.setRange(0, 100); self.vol.setValue(80); self.vol.setFixedWidth(86); self.vol.valueChanged.connect(lambda x: self.audio.setVolume(x / 100))
        transport.addWidget(self.vol)
        center.addLayout(transport)
        self.countdown_label=QLabel('');self.countdown_label.setAlignment(Qt.AlignmentFlag.AlignCenter);self.countdown_label.setStyleSheet('color:#ef454b;font-size:24px;font-weight:800;');self.countdown_label.hide();center.addWidget(self.countdown_label)
        self.notice = QLabel('Drop matching video and .haptics.json files in Captures. Matching filenames are linked automatically.')
        self.notice.setObjectName('notice'); self.notice.setWordWrap(True)
        center.addWidget(self.notice)
        self.vis = ControllerView(); self.vis.setMinimumHeight(245)
        center.addWidget(self.vis, 2)

        right_panel=QWidget();right_panel.setObjectName('playbackPanel');right = QVBoxLayout(right_panel);right.setContentsMargins(0,0,4,0);right.setSpacing(10)
        right.addWidget(self._section_card('PLAYBACK'))
        self.modes = {}
        mode_box = QFrame(); mode_box.setObjectName('card'); mode_l = QVBoxLayout(mode_box); mode_l.setContentsMargins(12, 12, 12, 12); mode_l.setSpacing(8)
        mode_specs=[('native','OnlyNative','modeNative'),('custom','OnlyNewHaptics',None),('hybrid','Intended Exp.',None),('off','Off',None)]
        for key,text,obj in mode_specs:
            b=button(text,lambda checked=False,m=key:self.set_mode(m),True,name=obj)
            b.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed);b.setMinimumWidth(215);b.setFixedHeight(48)
            if key=='hybrid':
                badge=QLabel('RECOMMENDED',b);badge.setStyleSheet('font-size:8px;font-weight:700;color:#e7a3a7;background:transparent;');badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents);badge.adjustSize()
                badge.move(215-badge.width()-7,3)
            mode_l.addWidget(b);self.modes[key]=b
        self.modes['hybrid'].setChecked(True)
        self.tabs=QTabWidget();self.tabs.addTab(mode_box,'SHOWCASE')
        lab=QWidget();lab_l=QVBoxLayout(lab);lab_l.setContentsMargins(8,8,8,8);lab_l.setSpacing(4)
        self.lab_note=QLabel('Edit settings and export to Arbiter.');self.lab_note.setWordWrap(True);lab_l.addWidget(self.lab_note)
        self.lab_controls={}
        for k,choices in OPTIONS.items():
            label=QLabel(LABELS[k]);label.setWordWrap(True);lab_l.addWidget(label)
            cb=QComboBox();cb.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon);cb.setMinimumContentsLength(18);cb.addItems(DISPLAY[k]);cb.setCurrentIndex(choices.index(self.lab_settings[k]));cb.setToolTip(DESCRIPTIONS[k][cb.currentIndex()]);cb.currentIndexChanged.connect(lambda i,key=k:self.lab_change(key,i));lab_l.addWidget(cb);self.lab_controls[k]=cb
        self.preview_kind=QComboBox();self.preview_kind.addItems(['5th gear','4th gear','Burnout release']);self.preview_kind.currentIndexChanged.connect(lambda _:self.stop_gear_preview());lab_l.addWidget(self.preview_kind)
        self.gear_preview_button=button('Preview selected vehicle effect',self.toggle_gear_preview);lab_l.addWidget(self.gear_preview_button)
        self.gear_preview_status=QLabel('');self.gear_preview_status.setWordWrap(True);lab_l.addWidget(self.gear_preview_status)
        self.lab_export=button('Export settings.json',self.export_lab);lab_l.addWidget(self.lab_export)
        lab_l.addWidget(button('Reset settings',self.reset_lab));self.tabs.addTab(lab,'LAB');self.tabs.currentChanged.connect(self.lab_tab);right.addWidget(self.tabs)

        control_box = QFrame(); control_box.setObjectName('card'); control_l = QVBoxLayout(control_box); control_l.setContentsMargins(12, 12, 12, 12); control_l.setSpacing(9)
        self.physical = QCheckBox('Physical playback'); self.physical.setEnabled(False); self.physical.toggled.connect(self.enable); control_l.addWidget(self.physical)
        self.fallback=QCheckBox('Mix impulse triggers into body motors');self.fallback.setChecked(self.mixed);self.fallback.setToolTip('Two-motor output only. Not recommended: may add excessive vibration.');self.fallback.toggled.connect(self.change_fallback);control_l.addWidget(self.fallback)
        fallback_note=QLabel('! Optional two-motor fallback (not recommended)');fallback_note.setWordWrap(True);fallback_note.setStyleSheet('color:#efc56a;font-size:10px;');control_l.addWidget(fallback_note)
        control_l.addWidget(QLabel('Output intensity'))
        self.gain = QSlider(Qt.Orientation.Horizontal); self.gain.setRange(0, 100); self.gain.setValue(100); control_l.addWidget(self.gain)
        control_l.addWidget(button('Stop motors', self.emergency))
        control_l.addWidget(QLabel('Haptic advance (ms)'))
        self.sync = QSpinBox(); self.sync.setRange(-1000, 1000); self.sync.setSingleStep(20); self.sync.setToolTip('Positive: haptics earlier. Negative: haptics later. Saved per capture.'); self.sync.valueChanged.connect(self.change_sync); control_l.addWidget(self.sync)
        control_l.addWidget(button('Reset sync to 0', lambda: self.sync.setValue(0)))
        self.input_preview = QCheckBox('Read controller inputs when idle')
        self.input_preview.setChecked(False)
        self.input_preview.toggled.connect(lambda checked:self.trace('input_preview_toggle',enabled=checked))
        self.input_preview.setToolTip('Live input preview is disabled automatically during video playback.')
        control_l.addWidget(self.input_preview)
        control_l.addWidget(button('Open logs', lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(LOGS)))))
        right.addWidget(control_box)
        right.addStretch()
        self.right_scroll=QScrollArea();self.right_scroll.setWidgetResizable(True);self.right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff);self.right_scroll.setMinimumWidth(290);self.right_scroll.setMaximumWidth(360);self.right_scroll.setWidget(right_panel);body_row.addWidget(self.right_scroll)
        self.lab_refresh()
        grip_row=QHBoxLayout();grip_row.addStretch();self.grip=QSizeGrip(self);grip_row.addWidget(self.grip);outer.addLayout(grip_row)

        self.list.currentRowChanged.connect(self.select)
        self.player.playbackStateChanged.connect(self.state)
        self.player.mediaStatusChanged.connect(self.media_status)
        self.player.errorOccurred.connect(self.media_error)
        self.player.durationChanged.connect(self.duration)
        self.player.positionChanged.connect(self.position)

        self.timer = QTimer(self); self.timer.setTimerType(Qt.TimerType.PreciseTimer); self.timer.timeout.connect(self.tick); self.timer.start(8)
        self.scan_timer = QTimer(self); self.scan_timer.timeout.connect(self.auto_refresh); self.scan_timer.start(4000)
        self.full_shortcut = QShortcut(QKeySequence('F11'), self); self.full_shortcut.activated.connect(self.fullscreen)
        self.space_shortcut=QShortcut(QKeySequence('Space'),self);self.space_shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut);self.space_shortcut.activated.connect(self.toggle)
        self.escape_shortcut = QShortcut(QKeySequence('Escape'), self); self.escape_shortcut.activated.connect(self.exit_video_fullscreen)
        self.video.installEventFilter(self)
        self.video.fullScreenChanged.connect(self.video_fullscreen_changed)
        self.refresh()
        # Start scans only after the main window/cover are painted.
    def begin_startup(self):
        self.video.hide();self.cover=SplashCover(self,self.finish_startup)
        QTimer.singleShot(120,self.auto_scan)
    def finish_startup(self):
        self.cover=None;self.starting=False
        if self.svc.backend and self.review is not None:
            self.video.show();self.restore_physical();self.update_status()
        else:self.setup()
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if getattr(self,'cover',None):self.cover.setGeometry(self.rect());self.cover.raise_()
    def changeEvent(self,event):
        super().changeEvent(event)
        if event.type()==QEvent.Type.WindowStateChange and hasattr(self,'shell'):
            expanded=self.isMaximized() or self.isFullScreen()
            self.host_layout.setContentsMargins(*( (0,0,0,0) if expanded else (9,9,9,9)))
            for w in (self.shell,self.titlebar):
                w.setProperty('maximized',expanded);w.style().unpolish(w);w.style().polish(w);w.update()
            self.grip.setVisible(not expanded)
            self.titlebar.max.setText('❐' if expanded else '□')
    def fullscreen(self):
        if self.starting or self.in_setup:return
        self.video.setFullScreen(not self.video.isFullScreen())
        if self.video.isFullScreen():self.video.setFocus()
    def exit_video_fullscreen(self):
        if self.video.isFullScreen():self.video.setFullScreen(False)
    def video_fullscreen_changed(self, active):
        self.video_full_button.setText('Exit fullscreen' if active else 'Fullscreen')
        self.trace('video_fullscreen',active=bool(active))
    def eventFilter(self, watched, event):
        if watched is self.video:
            if event.type()==QEvent.Type.KeyPress and event.key()==Qt.Key.Key_Space:
                self.toggle();return True
            if event.type()==QEvent.Type.KeyPress and event.key() in (Qt.Key.Key_Escape,Qt.Key.Key_F11) and self.video.isFullScreen():
                self.exit_video_fullscreen();return True
            if event.type()==QEvent.Type.MouseButtonDblClick and event.button()==Qt.MouseButton.LeftButton:
                self.fullscreen();return True
        return super().eventFilter(watched,event)


    def _section_card(self, text):
        lab = QLabel(text)
        lab.setObjectName('section')
        return lab

    def trace(self, kind, **kw):
        with self.trace_lock:
            if not self.trace_file.closed:
                self.trace_file.write(json.dumps({'event': kind, 'monotonic_ns': time.monotonic_ns(), **kw}, separators=(',', ':')) + '\n')

    def flush_trace(self):
        with self.trace_lock:
            self.trace_file.flush()

    def auto_scan(self):
        if self.in_setup or self.svc.backend:return
        self.scan_attempts+=1
        # WGI can enumerate zero on its first activation; retry before falling back.
        route='wgi' if self.scan_attempts<3 and self.auto_route in ('auto','wgi') else ('auto' if self.auto_route in ('auto','wgi') else self.auto_route)
        if route.startswith('x1nput') and not self.starting:
            try:
                import hid
                from x1nput_route import candidates
                transport={'x1nput':'auto','x1nput-usb':'usb','x1nput-bluetooth':'bluetooth'}[route]
                if len(candidates(hid.enumerate(),transport))!=1:return
            except Exception:return
        status=self.svc.scan(route)
        self.restore_review()
        if not self.starting and not self.in_setup:
            if self.svc.backend and self.review is None:self.store_review()
            self.restore_physical()
        self.trace('auto_scan',route=route,status=status,attempt=self.scan_attempts)
        self.update_status()
        if not self.svc.backend and self.starting and self.scan_attempts<3:QTimer.singleShot(650,self.auto_scan)
    def signature(self, caps):
        return [(str(c['path']), str(c['video']) if c.get('video') else None, c.get('error')) for c in caps]

    def auto_refresh(self):
        if self.countdown.isActive() or self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            return
        try:
            caps = catalog(self.caproot)
            sig = self.signature(caps)
            if sig != self.capture_signature:
                current = self.list.currentRow()
                self.capture_signature = sig
                self.list.blockSignals(True); self.list.clear(); self.captures = caps
                for c in self.captures:
                    self.list.addItem(c['title'] + ('  [missing/error]' if c['error'] else ''))
                self.list.blockSignals(False)
                if self.captures:
                    self.list.setCurrentRow(min(max(current, 0), len(self.captures) - 1))
                log.info('Auto-refreshed capture library count=%d', len(self.captures))
        except Exception:
            log.exception('Auto-refresh failed')

    def change_sync(self, x):
        self.svc.stop(); self.sync_ms = x; self.trace('sync_adjust', advance_ms=x)
        if self.data and self.list.currentRow() >= 0:
            key = str(self.captures[self.list.currentRow()]['path'].resolve()); p = self.config / 'sync.json'
            try: d = json.loads(p.read_text(encoding='utf-8'))
            except Exception: d = {}
            d[key] = x; p.write_text(json.dumps(d, indent=2), encoding='utf-8')

    def restore_review(self):
        self.review=lookup_review(self.review_path,self.svc.rows,self.svc.backend)
        if self.review is None and self.svc.backend:
            legacy=read_json(self.config/'controller_config.json').get('report')
            if isinstance(legacy,dict) and legacy.get('backend')==self.svc.backend.name and legacy.get('qualified') is True:
                key=device_key(self.svc.rows,self.svc.backend)
                if key and key==device_key(legacy.get('inventory',[]),self.svc.backend):
                    self.store_review(legacy)
        self.svc.qualified=bool(self.review and self.review.get('qualified') is True)

    def store_review(self,report=None):
        if not self.svc.backend:return
        if report is None:
            existing=lookup_review(self.review_path,self.svc.rows,self.svc.backend)
            report=existing or {'qualified':False,'results':{},'inventory':self.svc.rows,'backend':self.svc.backend.name,'connection':self.svc.backend.connection}
        try:save_review(self.review_path,self.svc.rows,self.svc.backend,report);self.review=report
        except OSError:log.exception('Controller review could not be saved')

    def restore_physical(self):
        ready=bool(self.svc.backend and self.want_physical)
        self.physical.blockSignals(True);self.physical.setChecked(ready);self.physical.blockSignals(False)
        self.svc.enabled=ready

    def status_reason(self):
        backend=self.svc.backend
        if not backend:return self.svc.status,'Connect one controller; visual playback remains available.'
        if not self.svc.enabled:return 'Physical playback off','Enable Physical playback to feel the track.'
        if not self.duration_ok:return 'Capture not verified','Choose matching video and timeline.'
        if 'wgi' in backend.name.lower() or 'windows.gaming.input' in backend.name.lower():return 'WGI · focus limited','Keep MAD LAB in the foreground; test physical output.'
        if not self.svc.qualified:return 'Not qualified','Motor testing is recommended, not required.'
        if backend.channels==2:return 'Two-motor mode','Trigger fallback is optional; default is off.'
        return 'Qualified','Physical playback ready.'

    def full(self):
        self.showNormal() if self.isMaximized() or self.isFullScreen() else self.showMaximized()

    def setup(self):
        if self.in_setup:return
        self.stop_gear_preview();self.cancel_countdown();self.exit_video_fullscreen();self.in_setup=True;self.player.pause();self.svc.enabled=False;self.svc.stop();self.video.hide()
        self.setup_page=Setup(self,self.svc);self.pages.addWidget(self.setup_page);self.pages.setCurrentWidget(self.setup_page)
        if not self.svc.backend:self.setup_page.scan()

    def finish_setup(self,page):
        self.store_review();self.auto_route=self.svc.selected_route or 'minput'
        try:write_json(self.config/'controller_config.json',{'preferred_route':self.auto_route})
        except OSError:log.exception('Controller preference could not be saved')
        self.pages.setCurrentWidget(self.body_wrap);self.pages.removeWidget(page);page.deleteLater();self.setup_page=None;self.in_setup=False;self.video.show();self.restore_physical();self.update_status()

    def update_status(self):
        if self.in_setup:return
        backend=self.svc.backend;ready=bool(backend and self.svc.enabled)
        reason,advice=self.status_reason();channels=backend.channels if backend else 0
        status_text=f'{backend.name} · {channels} API channels · {reason}' if backend else reason
        self.status.setText((self.svc.device_label.split(' · ')[0]+' | ' if backend else '')+status_text);self.status.setToolTip(self.svc.device_label+' | '+advice)
        warning=not ready or not self.svc.qualified or channels==2 or not self.duration_ok or 'WGI' in reason
        self.status.setWordWrap(True);self.status.setMaximumWidth(390);self.status.setStyleSheet('color:'+('#efc56a' if warning else '#80d798'))
        self.alert.setVisible(warning);self.alert.setToolTip(reason+' — '+advice)
        self.physical.setEnabled(bool(backend));self.fallback.setEnabled(bool(backend and channels==2))
        self.titlebar.state.setText('READY' if ready else 'ATTENTION')
        if self.last_status is True and not ready:self.trace('physical_unavailable',reason=reason,advice=advice)
        self.last_status=ready

    def change_fallback(self,checked):
        self.mixed=bool(checked);self.svc.stop()
        try:write_json(self.hardware_path,{'trigger_fallback':self.mixed})
        except OSError:log.exception('Hardware setting could not be saved')

    def toggle_mute(self):
        self.audio.setMuted(not self.audio.isMuted());self.mute_button.setText('🔇' if self.audio.isMuted() else '🔊')

    def choose_folder(self):
        self.cancel_countdown();self.player.pause(); self.svc.stop(); chosen = QFileDialog.getExistingDirectory(self, 'Choose universal capture folder', str(self.caproot))
        if chosen:
            self.caproot = Path(chosen); (self.config / 'library.json').write_text(json.dumps({'folder': str(self.caproot)}), encoding='utf-8'); self.refresh()

    def refresh(self):
        self.cancel_countdown();self.player.stop(); self.svc.stop(); self.data = None; self.list.blockSignals(True); self.list.clear(); self.captures = catalog(self.caproot); self.capture_signature = self.signature(self.captures)
        for c in self.captures:
            self.list.addItem(c['title'] + ('  [missing/error]' if c['error'] else ''))
        self.list.blockSignals(False)
        log.info('Capture scan count=%d errors=%s', len(self.captures), [(c['title'], c['error']) for c in self.captures if c['error']])
        self.list.setCurrentRow(0 if self.captures else -1)

    def select(self, i):
        self.stop_gear_preview();self.legacy_gear_tracks=False
        self.pts_clicks=0
        self.cancel_countdown();self.player.stop(); self.svc.stop(); self.data = None;self.clip_start=self.clip_end=0;self.lab_error=False;self.lab_refresh(); self.duration_checked = False; self.duration_ok = False; self.last_pos = None; self.last_video_at = 0; self.video_pts = None;self.player.setSource(QUrl())
        if not 0 <= i < len(self.captures):
            return
        c = self.captures[i]; self.title.setText(c['title']); self.notice.setText(c['error'] or 'Capture ready'); self.player.setSource(QUrl())
        if c['error']:
            self.update_status(); return
        self.data = c['data'];self.legacy_gear_tracks=legacy_vehicle_tracks(self.data);self.lab_error=False;self.reset_lab();self.offset = self.data.get('video_start_ms', 0)
        try: saved = json.loads((self.config / 'sync.json').read_text(encoding='utf-8'))
        except Exception: saved = {}
        self.sync_ms = max(-1000, min(1000, int(saved.get(str(c['path'].resolve()), 0))))
        self.sync.blockSignals(True); self.sync.setValue(self.sync_ms); self.sync.blockSignals(False)
        self.trace('capture_selected', path=str(c['path']), advance_ms=self.sync_ms, sync=self.data.get('sync'))
        self.player.setSource(QUrl.fromLocalFile(str(c['video'])))
        log.info('Loaded %s duration %.1f offset %.1f', c['title'], self.data['duration_ms'], self.offset)

    def duration(self, d):
        if d <= 0 or not self.data:
            return
        self.duration_checked = True
        expected = self.offset + self.data['duration_ms']
        self.duration_ok = (d + 300 >= expected and (self.offset > 0 or abs(d - expected) < 500))
        self.notice.setText(('Reconstructed haptics · original video' if self.data.get('reconstruction') else 'Capture ready · timestamp-based playback') if self.duration_ok else 'Video length differs from timeline. Physical output blocked.')
        log.info('Video duration=%d expected=%.1f aligned=%s', d, expected, self.duration_ok)
        capture=self.captures[self.list.currentRow()]['path']
        self.clip_start,self.clip_end=bounds(self.offset,self.data['duration_ms'],d,read_json(pts_path(capture)))
        self.apply_bounds()
        self.update_status()

    def video_frame(self, f):
        if f.isValid():
            self.last_video_at = time.monotonic(); self.frame_count += 1; pts = f.startTime() / 1000
            self.video_pts = pts if pts >= 0 and abs(pts - self.player.position()) < 400 else None
            self.trace('video_frame', pts_ms=pts, media_position_ms=self.player.position(), valid_pts=self.video_pts is not None, frame_index=self.frame_count)

    def apply_bounds(self):
        self.seek.blockSignals(True);self.seek.setRange(0,max(0,self.clip_end-self.clip_start));self.seek.setValue(0);self.seek.blockSignals(False)
        self.clock.setText(fmt(0)+' / '+fmt(self.clip_end-self.clip_start));self.player.setPosition(self.clip_start)

    def pts_secret_click(self, checked=False):
        if not self.data or not self.duration_checked:
            self.pts_clicks=0
            return
        self.pts_clicks+=1
        if self.pts_clicks>=10:
            self.pts_clicks=0
            self.edit_pts()

    def edit_pts(self):
        if not self.data or not self.duration_checked:return
        self.cancel_countdown();self.player.pause();self.svc.stop()
        dialog=QDialog(self);dialog.setWindowTitle('PTS · Presentation range');layout=QVBoxLayout(dialog)
        note=QLabel("you're not supposed to be here buddy");note.setWordWrap(True);layout.addWidget(note)
        lo,hi=bounds(self.offset,self.data['duration_ms'],self.player.duration())
        layout.addWidget(QLabel('Play from this timestamp'));start=QLineEdit(format_pts(self.clip_start));layout.addWidget(start)
        layout.addWidget(QLabel('End on this timestamp'));end=QLineEdit(format_pts(self.clip_end));layout.addWidget(end)
        error=QLabel('');error.setStyleSheet('color:#efc56a;');error.setWordWrap(True);layout.addWidget(error)
        def reset():start.setText(format_pts(lo));end.setText(format_pts(hi))
        def save():
            try:
                a,b=parse_pts(start.text()),parse_pts(end.text())
                if not lo<=a<b<=hi:raise ValueError('Range must be between '+format_pts(lo)+' and '+format_pts(hi)+', with start before end.')
                write_json(pts_path(self.captures[self.list.currentRow()]['path']),{'schema':1,'start_ms':a,'end_ms':b})
                self.clip_start,self.clip_end=a,b;self.apply_bounds();dialog.accept()
            except (ValueError,OSError) as e:error.setText('! '+str(e))
        layout.addWidget(button('Reset to full capture',reset));layout.addWidget(button('Save presentation range',save));layout.addWidget(button('Cancel',dialog.reject));dialog.exec()

    def position(self, ms):
        if ms != self.last_pos:self.last_pos=ms;self.pos_at=time.monotonic()
        rel=max(0,min(self.clip_end-self.clip_start,ms-self.clip_start))
        self.clock.setText(fmt(rel)+' / '+fmt(self.clip_end-self.clip_start))
        if not self.seek_active:
            self.seek.blockSignals(True);self.seek.setValue(round(rel));self.seek.blockSignals(False)
        if self.data and self.clip_end>self.clip_start and ms>=self.clip_end and self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState:
            self.svc.stop();self.player.pause();self.player.setPosition(self.clip_end)

    def seek_start(self):
        self.stop_gear_preview();self.cancel_countdown();self.seek_active=True;self.svc.stop();self.last_video_at=0

    def seek_preview(self,x):self.clock.setText(fmt(x)+' / '+fmt(self.clip_end-self.clip_start))
    def seek_end(self):self.seek_active=False;self.seek_to(self.seek.value())
    def seek_key(self,x):
        if not self.seek_active:self.seek_to(x)
    def seek_to(self,x):
        self.stop_gear_preview()
        if self.data:
            self.cancel_countdown();self.svc.stop();self.last_video_at=0;self.video_pts=None;self.last_pos=None;self.player.setPosition(round(self.clip_start+max(0,min(x,self.clip_end-self.clip_start))));log.info('Seek relative %d',x)

    def cancel_countdown(self):
        if self.countdown.isActive():self.countdown.stop();self.countdown_remaining=0;self.countdown_label.hide();self.play.setText('Play')

    def countdown_tick(self):
        self.countdown_remaining-=1
        if self.countdown_remaining<=0:
            self.countdown.stop();self.countdown_label.hide();self.play.setText('Play')
            if self.data and not self.in_setup and not self.starting:
                if self.clip_start<=self.player.position()<self.clip_end:self.player.play()
                else:self.notice.setText('! Requested start position is not ready. Press Play again after the seek completes.')
        else:self.countdown_label.setText(str(self.countdown_remaining));self.play.setText('Cancel · '+str(self.countdown_remaining))

    def toggle(self):
        self.stop_gear_preview()
        if not self.data or self.in_setup or self.starting or not self.duration_checked:return
        if self.countdown.isActive():self.cancel_countdown();return
        if self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState:self.player.pause();self.svc.stop();return
        if self.clip_end<=self.clip_start:return
        if not self.clip_start<=self.player.position()<self.clip_end-30:self.seek_to(0)
        self.svc.stop();self.countdown_remaining=3;self.countdown_label.setText('3');self.countdown_label.show();self.play.setText('Cancel · 3');self.countdown.start()

    def state(self, s):
        playing = s == QMediaPlayer.PlaybackState.PlayingState
        self.play.setText('Pause' if playing else 'Play')
        self.input_preview.setEnabled(not playing)
        if playing:self.stop_gear_preview();self.vis.set_input(None)
        log.info('Playback state %s pos=%d', s, self.player.position())
        if not playing:
            self.svc.stop(); self.vis.set_frame(ZERO, (0, 0))

    def media_status(self, s):
        log.info('Media status %s', s)
        if s in (QMediaPlayer.MediaStatus.StalledMedia, QMediaPlayer.MediaStatus.BufferingMedia, QMediaPlayer.MediaStatus.EndOfMedia, QMediaPlayer.MediaStatus.InvalidMedia, QMediaPlayer.MediaStatus.LoadingMedia):
            self.svc.stop()

    def media_error(self, e, msg):
        self.cancel_countdown();self.svc.stop(); self.notice.setText('Media error: ' + msg); log.error('Media %s %s', e, msg)

    def lab_available(self):return replay_available(self.data,self.lab_error)
    def lab_refresh(self):
        ok=self.lab_available()
        if ok and self.data.get('reconstruction'):note='Reconstructed vehicle showcase: original video and native track; updated custom effects inferred from captured telemetry. Not a fresh hardware recording.'
        elif ok and self.legacy_gear_tracks:note='Legacy vehicle capture: video replay uses its original fifth-gear tracks. Use the isolated vehicle previews for current 1.0.1 effects. Export uses current settings.'
        elif ok:note='Replay preview: changing settings changes the mixed track. Original native data is untouched. Showcase Off stays silent.'
        elif self.data:note='Recorded playback: this clip lacks usable replay data. Rumble still plays using the selected Showcase track. Edit and export settings for Arbiter; they will not change this clip.'
        else:note='Edit and export settings for Arbiter. Select a capture for playback; complete schema 3 data enables live preview.'
        self.lab_note.setText(note)
        for cb in self.lab_controls.values():cb.setEnabled(True)
        self.lab_export.setEnabled(True)
    def lab_change(self,key,i):
        self.stop_gear_preview()
        self.lab_settings[key]=OPTIONS[key][i];self.lab_controls[key].setToolTip(DESCRIPTIONS[key][i]);self.svc.stop()
    def reset_lab(self):
        self.stop_gear_preview()
        self.lab_settings=DEFAULTS.copy()
        if self.lab_available():
            start=self.data['replay_frames'][0]
            self.lab_settings.update({k:v for k,v in start.get('settings',{}).items() if k in OPTIONS and v in OPTIONS[k]})
        for k,cb in self.lab_controls.items():cb.blockSignals(True);cb.setCurrentIndex(OPTIONS[k].index(self.lab_settings[k]));cb.setToolTip(DESCRIPTIONS[k][cb.currentIndex()]);cb.blockSignals(False)
        self.lab_refresh();self.svc.stop()
    def lab_tab(self,i):
        self.stop_gear_preview()
        self.lab_active=i==1;self.svc.stop();self.lab_refresh()
    def export_lab(self):
        path,_=QFileDialog.getSaveFileName(self,'Export Arbiter settings','settings.json','JSON (*.json)')
        if path:
            try:save_settings(Path(path),self.lab_settings);QMessageBox.information(self,'Settings exported','Use Arbiter > Settings > Import settings, or place settings.json beside Arbiter.exe.')
            except Exception as e:QMessageBox.warning(self,'Export failed',str(e))
    def set_mode(self, m):
        self.stop_gear_preview();self.svc.stop(); self.mode = m; log.info('Selected %s', m)
        for k, b in self.modes.items():
            b.setChecked(k == m)

    def enable(self, x):
        if not x:self.stop_gear_preview()
        self.want_physical=bool(x);self.svc.stop();self.svc.enabled=bool(x and self.svc.backend);log.info('Physical playback %s',self.svc.enabled);self.update_status()

    def emergency(self):
        self.stop_gear_preview()
        self.want_physical=False;self.physical.setChecked(False); self.svc.enabled = False; self.svc.stop(); self.update_status()

    def stop_gear_preview(self):
        if self.gear_preview_start is None:return
        self.gear_preview_start=None;self.gear_preview_rows=None;self.svc.stop()
        self.gear_preview_button.setText('Preview selected vehicle effect');self.gear_preview_status.setText('');self.vis.set_frame(ZERO,(0,0))

    def toggle_gear_preview(self):
        if self.gear_preview_start is not None:self.stop_gear_preview();return
        if self.in_setup or self.starting or not self.lab_active:return
        self.cancel_countdown();self.player.pause();self.svc.stop()
        self.preview_type=('fifth','fourth','burnout')[self.preview_kind.currentIndex()]
        self.gear_preview_rows=build_preview(self.lab_settings['fifth_gear_intensity'],self.preview_type)
        self.gear_preview_start=time.monotonic();self.gear_preview_button.setText('Stop vehicle preview')
        self.gear_preview_status.setText('Synthetic selected effect only — no native or other vehicle effects.')

    def tick(self):
        now = time.monotonic()
        if now-self.last_health>=.5:
            self.last_health=now
            was=bool(self.svc.backend);self.svc.healthcheck()
            if was and not self.svc.backend and not self.in_setup:
                self.stop_gear_preview()
                self.physical.blockSignals(True);self.physical.setChecked(False);self.physical.blockSignals(False);self.update_status()
            if not self.svc.backend and not self.starting and not self.in_setup and now-self.last_reconnect>=(.5 if self.auto_route.startswith('x1nput') else 3):
                self.last_reconnect=now;self.auto_scan()
        if self.gear_preview_start is not None:
            elapsed=now-self.gear_preview_start
            if elapsed>=GEAR_PREVIEW_DURATION or self.in_setup or self.starting or not self.lab_active or self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState:
                self.stop_gear_preview()
            else:
                v=preview_at(self.gear_preview_rows,elapsed,self.lab_settings['custom_intensity'],self.lab_settings['vehicle_intensity'])
                if self.mode=='off':v=ZERO
                self.vis.set_input(None);self.vis.set_frame(v,(0,0))
                backend=self.svc.backend
                gate=bool(backend and self.svc.enabled and self.physical.isChecked() and self.want_physical and self.mode!='off')
                output=tuple(x*self.gain.value()/100 for x in project_output(v,backend.channels,self.mixed)) if gate else ZERO
                self.svc.submit(output)
                self.gear_preview_status.setText(f'{phase_at(elapsed,self.preview_type)} · {elapsed:.1f}/{GEAR_PREVIEW_DURATION:.0f}s\nSynthetic custom effect only; native and other effects excluded.')
                if tuple(output)!=self.last_sent:
                    self.trace('gear_preview_command',elapsed=round(elapsed,3),preset=self.lab_settings['fifth_gear_intensity'],requested=list(v),output=list(output),gate=gate);self.last_sent=tuple(output)
                return
        pos = self.player.position() - self.offset
        playing = self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        if playing and self.data and self.player.position() >= self.clip_end:
            self.player.pause(); self.svc.stop(); playing = False
        good = playing and self.data and not self.in_setup and not self.starting and self.clip_start<=self.player.position()<self.clip_end and not self.seek_active and self.player.mediaStatus() in (QMediaPlayer.MediaStatus.BufferedMedia, QMediaPlayer.MediaStatus.LoadedMedia) and now - self.last_video_at < .18 and now - self.pos_at < .35
        if good and self.video_pts is not None and abs(self.video_pts - (pos + self.offset)) < 400:
            pos = self.video_pts - self.offset
        f = frame(self.data, pos + self.sync_ms) if good and self.clip_start<=pos+self.offset<self.clip_end else None
        v,error=playback_levels(self.data,f,pos+self.sync_ms,self.mode,self.lab_active,self.lab_settings,self.lab_error)
        if error is not None:
            self.lab_error=True;self.lab_refresh();self.svc.stop();log.error('Replay rejected; using recorded track: %s',error)
        pressure = f[5] if f else (0, 0)
        if not playing and not self.in_setup and not self.starting and self.input_preview.isChecked():
            if now-self.last_input>=.033:
                self.last_input=now;state=self.svc.read_input();self.vis.set_input(state)
                if now-self.last_log>2:self.trace('input_preview_status',available=state is not None,backend=self.svc.backend.name if self.svc.backend else None)
        else:self.vis.set_input(None)
        self.vis.set_frame(v, pressure)
        backend = self.svc.backend
        gate = bool(f and self.duration_ok and backend and self.svc.enabled)
        output = tuple(x * self.gain.value() / 100 for x in project_output(v, backend.channels,self.mixed)) if gate else ZERO
        self.svc.submit(output)
        if gate != self.last_gate or tuple(output) != self.last_sent:
            self.trace('playback_command', mode=self.mode, video_ms=round(pos, 3), lookup_ms=round(pos + self.sync_ms, 3), sample_ms=f[0] if f else None, requested=list(v), output=list(output), gate=gate, qualified=self.svc.qualified, enabled=self.svc.enabled, backend=backend.name if backend else None, frame_age_ms=round((now - self.last_video_at) * 1000, 2) if self.last_video_at else None)
            self.last_gate = gate; self.last_sent = tuple(output)
        if now - self.last_log > 2:
            self.last_log = now
            self.update_status(); self.flush_trace(); log.info('Playback sample pos=%.1f mode=%s motors=%s pressure=%s frame_age_ms=%.1f writes=%d errors=%d physical=%s', pos, self.mode, v, pressure, (now - self.last_video_at) * 1000 if self.last_video_at else -1, self.svc.write_count, self.svc.errors, self.svc.enabled)

    def closeEvent(self, event):
        self.cancel_countdown();self.exit_video_fullscreen();
        if self.setup_page:self.setup_page.test_timer.stop();self.setup_page.poll.stop()
        self.timer.stop(); self.scan_timer.stop(); self.player.stop(); self.svc.close(); self.flush_trace(); self.trace_file.close(); log.info('Clean close video frames=%d', self.frame_count); event.accept()


if __name__ == '__main__':
    app=QApplication(sys.argv);app.setStyleSheet(STYLE);main=None
    def exception_hook(t,v,tb):
        log.error('Unhandled UI error',exc_info=(t,v,tb))
        if main:main.svc.enabled=False;main.svc.stop()
        sys.__excepthook__(t,v,tb)
    sys.excepthook=exception_hook
    try:
        main=Main();area=app.primaryScreen().availableGeometry();main.resize(min(1500,area.width()),min(900,area.height()));main.move(area.center()-main.rect().center());main.begin_startup();main.show();sys.exit(app.exec())
    except Exception:log.exception('Fatal desktop error');raise
    finally:
        if main and main.svc.running:main.svc.close()
