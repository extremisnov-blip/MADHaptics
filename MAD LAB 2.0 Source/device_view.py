"""Controller artwork and discovery display. Layout selection never changes the output route."""
import math,sys,time
from pathlib import Path
from PySide6.QtCore import Qt,QRectF,QByteArray,QTimer
from PySide6.QtGui import QPainter,QColor,QPen
from PySide6.QtSvg import QSvgRenderer
from visualizer import ControllerView
sys.path.insert(0,str(Path(__file__).resolve().parent/'art'))
from pulse_art import MAP,ROOT
from PySide6.QtGui import QPixmap,QImage,QLinearGradient,QPainterPath
from PySide6.QtCore import QPointF

MODELS={'xbox':'Xbox Series','dualsense':'DualSense','ds4':'DualShock 4','steam':'Steam Controller','deck':'Steam Deck'}

def identify_layout(service):
    b=service.backend
    if not b:return None
    if str(service.selected_route).startswith('xinput:'):return 'xbox'
    name=(str(getattr(b,'model',''))+' '+b.name).lower()
    for key,words in [('dualsense',('dualsense',)),('ds4',('dualshock','ds4')),('deck',('steam deck',)),('steam',('steam controller',))]:
        if any(w in name for w in words):return key
    matches=set()
    for r in service.rows:
        if r.get('module')!='HID':continue
        v,p=r.get('vendor_id'),r.get('product_id')
        if v==0x054c and p in (0x0ce6,0x0df2):matches.add('dualsense')
        elif v==0x054c and p in (0x05c4,0x09cc,0x0ba0):matches.add('ds4')
        elif v==0x28de and p==0x1205:matches.add('deck')
        elif v==0x28de and p in (0x1102,0x1142,0x1302):matches.add('steam')
        elif v==0x045e:matches.add('xbox')
    if len(matches)==1:return matches.pop()
    if 'xinput' in name or 'x1nput' in name:return 'xbox'
    return 'unknown'

class DeviceView(ControllerView):
    def __init__(self,service):
        super().__init__()
        self.screen=None
        self.search_until=0
        self.screen_time=0
        self.service=service
        self.override=getattr(service,"layout_override",None)
        self.started=time.monotonic()
        self.radar=QTimer(self)
        self.radar.timeout.connect(self.update)
        self.radar.start(33)

    def model(self):
        if time.monotonic()<self.search_until:return None
        return getattr(self.service,'layout_override',None) or identify_layout(self.service) or (None if self.test_arrows else 'xbox')

    def select_layout(self,model):
        self.search_until=0
        self.override=model
        self.service.layout_override=model
        self.update()

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(),QColor('#14171a'))
        model=self.model()
        if model in MODELS:
            self.draw_pad(p,model)
        else:
            x,y=self.width()/2,self.height()/2-12
            rad=min(self.height()*.32,self.width()*.22)
            p.setPen(QPen(QColor('#39464b'),1))
            for f in (.35,.68,1):p.drawEllipse(QRectF(x-rad*f,y-rad*f,2*rad*f,2*rad*f))
            p.drawLine(int(x-rad),int(y),int(x+rad),int(y))
            p.drawLine(int(x),int(y-rad),int(x),int(y+rad))
            angle=(time.monotonic()-self.started)*1.8
            for j in range(24):
                a=angle-j*.018
                p.setPen(QPen(QColor(239,69,75,max(12,220-j*8)),2))
                p.drawLine(int(x),int(y),int(x+rad*math.cos(a)),int(y+rad*math.sin(a)))
            p.setPen(QColor('#c4c9d0'))
            p.drawText(QRectF(0,y+rad+4,self.width(),22),Qt.AlignmentFlag.AlignCenter,
                       'Searching for controller…' if not model else 'Controller detected · choose a layout')
        p.end()

    def capture_screen(self,frame):
        now=time.monotonic()
        if not frame.isValid() or (self.screen is not None and now-self.screen_time<.031):return
        image=frame.toImage()
        if image.isNull():return
        self.screen_time=now
        self.screen=image.scaled(878,541,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.FastTransformation)
        self.light=self.screen.scaled(1,1,Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.SmoothTransformation).pixelColor(0,0)

    def draw_screen(self,p):
        p.save()
        panel=QRectF(585,248,878,541)
        clip=QPainterPath();clip.addRoundedRect(panel,10,10)
        glow=self.light.lighter(145)
        for width,alpha in ((30,8),(18,16),(8,25)):
            glow.setAlpha(round(alpha*self.light.valueF()))
            p.setPen(QPen(glow,width));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(clip)
        p.setClipPath(clip);p.fillRect(panel,Qt.GlobalColor.black)
        target=QRectF(self.screen.rect());target.moveCenter(panel.center())
        p.drawImage(target,self.screen)
        glare=QLinearGradient(panel.topLeft(),panel.bottomRight())
        for pos,a in [(0,26),(.27,9),(.31,21),(.33,4),(.65,0),(1,6)]:
            glare.setColorAt(pos,QColor(220,239,255,a))
        p.fillRect(panel,glare)
        p.restore()

    def draw_pad(self,p,m):
        # All positions are in the respective approved SVG viewBox.
        face,dpad,left,right,back,start,r=POINTS[m]
        key=(m,self.width(),self.height(),self.devicePixelRatioF())
        if getattr(self,'cache_key',None)!=key:
            svg=QSvgRenderer(str(ROOT/MAP[m][0]))
            box=svg.viewBoxF()
            scale=min((self.width()-16)/box.width(),(self.height()-26)/box.height())
            if scale<=0:return
            d=self.devicePixelRatioF()
            pix=QPixmap(max(1,round(box.width()*scale*d)),max(1,round(box.height()*scale*d)))
            pix.fill(Qt.GlobalColor.transparent)
            q=QPainter(pix);svg.render(q);q.end()
            self.cache_key=key;self.cached=pix,box,scale
        pix,box,k=self.cached
        state=self.input_state or {};buttons=state.get('buttons',{})
        v=list(self.v)
        if m in ('ds4','deck'):
            for i in range(2):v[i+2]=max(v[i+2],v[i]);v[i]=0
        t=time.monotonic()
        p.save();p.translate(self.width()/2,self.height()/2+6)
        p.rotate((math.sin(t*42)*v[2]*.8+math.sin(t*78)*v[3]*.55)/100)
        p.scale(k,k);p.translate(-box.center())
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(box,pix,QRectF(pix.rect()))
        if m=='deck' and self.screen is not None:self.draw_screen(p)
        color=QColor('#42ff78' if m=='xbox' else '#419fff' if m in ('dualsense','ds4') else '#ff443e')
        def dot(x,y,size,color='#ff594b'):
            p.setBrush(QColor(color));p.setPen(QPen(QColor('#fff1d6'),1.4/k))
            p.drawEllipse(QPointF(x,y),size,size)
        for center,names in [(face,'abxy'),(dpad,('dpad_down','dpad_right','dpad_left','dpad_up'))]:
            x,y,g=center
            for key,(u,w) in zip(names,[(0,1),(1,0),(-1,0),(0,-1)]):
                if buttons.get(key):dot(x+u*g,y+w*g,r*.84)
        for name,(x,y) in [('back',back),('start',start)]:
            if buttons.get(name):dot(x,y,r*.6)
        for i,(name,(x,y)) in enumerate(zip('lr',(left,right))):
            dx=state.get(name+'x',0) or 0;dy=state.get(name+'y',0) or 0
            if buttons.get(name+'s'):dot(x,y,r*1.4,'#99ff563d')
            if max(abs(dx),abs(dy))>.12:dot(x+r*dx,y-r*dy,r*.43,'#ffb36b')
            tx,ty,_=MAP[m][1][i]
            if buttons.get(name+'b'):dot(tx,ty,r*.7)
            pressure=(state.get(name+'t',self.pressure[i]) or 0)/255
            value=v[i] if m in ('xbox','dualsense') else 0
            y0=box.top()-6/k+pressure*10/k+math.sin(t*86)*value*.025/k
            p.setPen(QPen(QColor('#677079'),5/k,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(tx-r*1.45,y0),QPointF(tx+r*1.45,y0))
            if pressure:
                p.setPen(QPen(QColor('#ff594b'),5/k,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(tx-r*1.45,y0),QPointF(tx+r*(2.9*pressure-1.45),y0))
        points=list(MAP[m][1])
        if m=='steam':points[:2]=[(450,387,75),(782,387,75)]
        for i,(x,y,rad) in enumerate(points):
            if not v[i]:continue
            p.setBrush(Qt.BrushStyle.NoBrush)
            for j in range(3):
                phase=(self.phase[i]+j/3)%1
                strength=(v[i]/100)**.38*(1-phase)**.65
                size=4/k+phase*max(rad,30/k)
                for width,opacity in ((10,.16),(6,.38),(2.8,1.)):
                    color.setAlphaF(strength*opacity)
                    p.setPen(QPen(color,width/k))
                    p.drawEllipse(QPointF(x,y),size,size)
        p.restore()

POINTS={
'xbox':((1457,741,119),(765,1027,91),(544,737),(1235,1008),(870,735),(1130,735),59),
'ds4':((1204,570,105),(309,562,76),(526,763),(986,763),(464,423),(1050,424),45),
'dualsense':((724,170,65),(171,170,47),(306,291),(590,291),(241,73),(654,73),27),
'steam':((882,162,49),(350,165,43),(490,204),(742,204),(462,104),(770,104),25),
'deck':((1689,319,44),(359,319,37),(503,343),(1545,343),(443,256),(1605,256),22)}
