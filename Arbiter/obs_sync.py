"""Read-only OBS WebSocket v5 observer. No OBS calls on the haptics thread."""
import base64, hashlib, json, threading, time, queue

def auth(password, salt, challenge):
    enc=lambda b:base64.b64encode(hashlib.sha256(b.encode()).digest()).decode()
    return enc(enc(password+salt)+challenge)

# Audible notifications are kept off both the OBS polling and motor threads.
TONES = {'started': ((880,100),(1320,150)), 'stopped': ((1320,100),(660,160)),
         'paused': ((880,180),), 'resumed': ((1100,120),(1320,100)),
         'lost': ((440,180),(440,180),(440,180))}

class AudioNotifier:
    def __init__(self):
        self.q=queue.Queue(16)
        self.thread=threading.Thread(target=self.run,daemon=True)
        self.thread.start()
    def __call__(self,kind):
        try:self.q.put_nowait(kind)
        except queue.Full:print('OBS audio notification queue full',flush=True)
    def run(self):
        try:import winsound
        except ImportError:return
        while True:
            kind=self.q.get()
            if kind is None:return
            try:
                for frequency,ms in TONES[kind]:
                    winsound.Beep(frequency,ms)
                    time.sleep(.045)
            except Exception as e:print('OBS notification sound unavailable:',e,flush=True)
    def close(self):
        try:self.q.put_nowait(None)
        except queue.Full:return
        self.thread.join(1.5)

class RecordingConfirmation:
    """Deduplicate the event and polling views of the same OBS transition."""
    def __init__(self,notify):self.state=None;self.notify=notify
    def update(self,state):
        old=self.state
        if old==state:return
        self.state=state
        if old is None:return # initial idle is not a stop
        if state=='active':self.notify('resumed' if old=='paused' else 'started')
        elif state=='paused' and old=='active':self.notify('paused')
        elif state=='idle' and old in ('active','paused'):self.notify('stopped')
    def event(self,state):
        mapped={'OBS_WEBSOCKET_OUTPUT_STARTED':'active','OBS_WEBSOCKET_OUTPUT_STOPPED':'idle',
                'OBS_WEBSOCKET_OUTPUT_PAUSED':'paused','OBS_WEBSOCKET_OUTPUT_RESUMED':'active'}
        if state in mapped:self.update(mapped[state])

class OBSObserver:
    def __init__(self,path,t0,password,port=4455,connect=None,notify=None):
        self.path=path;self.t0=t0;self.password=password;self.port=port;self.connect=connect
        self.notifier=notify;self.audio=None
        self.stop=threading.Event();self.ready=threading.Event();self.thread=None;self.error=None
    def __enter__(self):
        if self.notifier is None:self.audio=AudioNotifier();self.notifier=self.audio
        self.thread=threading.Thread(target=self.run,daemon=True);self.thread.start()
        return self
    def __exit__(self,*exc):
        self.stop.set();self.thread.join(4)
        if self.audio:self.audio.close()
    def us(self,t=None):return round(((time.monotonic() if t is None else t)-self.t0)*1e6)
    def run(self):
        with self.path.open('x',encoding='utf-8',buffering=1) as f:
            def emit(kind,**kw):f.write(json.dumps({'type':kind,'t_us':self.us(),**kw},separators=(',',':'))+'\n')
            emit('obs_sync_start',schema=2,clock='host_monotonic_us',poll_ms=200)
            def notify(kind):
                emit('obs_confirmation',state=kind)
                print('OBS CONFIRMED:',kind.upper(),flush=True)
                if self.notifier:self.notifier(kind)
            confirmation=RecordingConfirmation(notify)
            ws=None
            try:
                connect=self.connect
                if connect is None:
                    import websocket
                    connect=websocket.create_connection
                ws=connect(f'ws://127.0.0.1:{self.port}',timeout=2,subprotocols=['obswebsocket.json'],http_no_proxy=['127.0.0.1'])
                def read():
                    raw=ws.recv()
                    if not raw:raise ConnectionError('OBS disconnected')
                    return json.loads(raw)
                def send(op,data):ws.send(json.dumps({'op':op,'d':data}))
                hello=read();assert hello['op']==0
                d={'rpcVersion':1,'eventSubscriptions':64|2} # Outputs and Config
                if 'authentication' in hello['d']:
                    a=hello['d']['authentication'];d['authentication']=auth(self.password,a['salt'],a['challenge'])
                send(1,d)
                if read()['op']!=2:raise ConnectionError('OBS identification failed')
                emit('obs_connected',obs_version=hello['d'].get('obsStudioVersion'),protocol=hello['d'].get('obsWebSocketVersion'))
                seq=0;last=None;changing=False;first=True;event_generation=0
                def event(msg):
                    nonlocal changing,event_generation
                    data=msg['d'];kind=data.get('eventType');v=data.get('eventData',{})
                    if kind=='CurrentSceneCollectionChanging':changing=True
                    if kind=='CurrentSceneCollectionChanged':changing=False
                    if kind in ('RecordStateChanged','RecordFileChanged','CurrentSceneCollectionChanging','CurrentSceneCollectionChanged'):
                        emit('obs_event',event=kind,data=v)
                    if kind=='RecordStateChanged':
                        print('OBS:',v.get('outputState'),v.get('outputPath') or '',flush=True)
                        if self.ready.is_set():
                            state=v.get('outputState')
                            if state in ('OBS_WEBSOCKET_OUTPUT_STARTED','OBS_WEBSOCKET_OUTPUT_STOPPED','OBS_WEBSOCKET_OUTPUT_PAUSED','OBS_WEBSOCKET_OUTPUT_RESUMED'):
                                event_generation+=1;confirmation.event(state)
                # Polls provide request/response time bounds; events preserve recording file path and transitions.
                while not self.stop.is_set():
                    if changing:
                        event(read());continue
                    seq+=1;rid=str(seq);before=time.monotonic();event_at_request=event_generation;send(6,{'requestType':'GetRecordStatus','requestId':rid})
                    while True:
                        msg=read();after=time.monotonic()
                        if msg['op']==5:event(msg);continue
                        if msg['op']==7 and msg['d']['requestId']==rid:break
                    d=msg['d'];status=d['requestStatus']
                    if not status['result']:raise RuntimeError('OBS GetRecordStatus failed: '+str(status.get('code')))
                    v=d['responseData'];active=bool(v['outputActive']);paused=bool(v['outputPaused'])
                    emit('obs_status',send_us=self.us(before),receive_us=self.us(after),mid_us=self.us((before+after)/2),rtt_us=round((after-before)*1e6),active=active,paused=paused,duration_ms=v['outputDuration'],timecode=v['outputTimecode'],output_bytes=v.get('outputBytes'))
                    if first:
                        if active:raise RuntimeError('Stop the current OBS recording and relaunch the capture tool before recording a new take.')
                        print('OBS READY: idle, recording transitions will be detected automatically.',flush=True);self.ready.set();first=False
                    # A transition event during this request is newer than a potentially stale status snapshot.
                    if event_generation==event_at_request:confirmation.update('paused' if active and paused else 'active' if active else 'idle')
                    if (active,paused)!=last:print('OBS recording:', 'PAUSED' if paused else 'ACTIVE' if active else 'IDLE',flush=True);last=(active,paused)
                    self.stop.wait(.20)
            except Exception as e:
                self.error=type(e).__name__+': '+str(e);emit('obs_error',error=self.error);print('OBS SYNC LOST:',self.error,flush=True)
                if self.ready.is_set() and not self.stop.is_set():notify('lost')
            finally:
                if ws:
                    try:ws.close(timeout=.2)
                    except Exception:pass
                emit('obs_sync_end')
