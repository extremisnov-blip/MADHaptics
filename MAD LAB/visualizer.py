"""Approved screenshot-matched vector concept, Desktop 04 minimal layout."""
import time
from PySide6.QtCore import QRectF, QByteArray, QSize, QPointF, Qt
from PySide6.QtGui import QPainter, QColor, QPen, QPolygonF
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget, QSizePolicy
from controller_art import svg


class ControllerView(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(235)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.v = (0, 0, 0, 0)
        self.pressure = (0, 0)
        self.phase = [0.0] * 4
        self.t = time.monotonic()
        self.last_paint = 0
        self.dirty = True
        self.input_state = None
        self.test_arrows = False

    def sizeHint(self):
        return QSize(760, 320)

    def set_frame(self, v, pressure):
        now = time.monotonic()
        dt = min(.05, now - self.t)
        self.t = now
        old = self.v, self.pressure
        self.v = tuple(v)
        self.pressure = tuple(pressure)
        for i, x in enumerate(v):
            self.phase[i] = (self.phase[i] + dt * (.5 + 3.1 * x / 100)) % 1 if x else 0
        self.dirty = self.dirty or old != (self.v, self.pressure) or any(v)
        if now - self.last_paint >= 1 / 30 and self.dirty:
            self.last_paint = now
            self.dirty = False
            self.update()

    def set_input(self, state):
        if state != self.input_state:
            self.input_state = state
            self.dirty = True
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = min(self.width() / 958, self.height() / 400)
        art = svg(self.v, self.pressure, self.phase, time.monotonic(), self.input_state)
        r = QSvgRenderer(QByteArray(art.encode('utf-8')))
        x=(self.width()-958*s)/2;y=(self.height()-400*s)/2
        r.render(p, QRectF(x,y,958*s,400*s))
        if self.test_arrows:
            p.save();p.translate(x,y);p.scale(s,s);p.setOpacity(.78);p.setPen(QPen(QColor('#ef454b'),5,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap));p.setBrush(QColor('#ef454b'))
            # Coordinates refer to approved SVG viewBox (origin y=90).
            for i,(cx,cy) in enumerate(((111,190),(847,190),(282,331),(676,331))):
                if not self.v[i]:continue
                p.drawLine(QPointF(cx,cy-76),QPointF(cx,cy-34));p.drawPolygon(QPolygonF([QPointF(cx,cy-19),QPointF(cx-12,cy-39),QPointF(cx+12,cy-39)]))
            p.restore()
        p.end()
