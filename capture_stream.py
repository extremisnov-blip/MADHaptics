"""Single producer, bounded memory. Disk failure never blocks controller shutdown."""
import gzip,json,queue,threading,time,os,shutil
from pathlib import Path
from collections import Counter

SCHEMA='arbiter.capture/1'
ORDER=['LT','RT','LM','RM']

def folder():
    from settings_panel import PATH
    return PATH.parent.parent/'MADHaptics Captures'

class Recorder:
    def __init__(self,directory,settings,channels,mode,start,notify):
        directory=Path(directory)
        directory.mkdir(parents=True,exist_ok=True)
        if shutil.disk_usage(directory).free<256*1024**2:raise OSError('Less than 256 MiB available')
        self.path=directory/('Arbiter_'+time.strftime('%Y%m%d_%H%M%S')+'_'+str(time.time_ns()%1000000)+'.jsonl.gz')
        self.partial=self.path.with_suffix('.gz.partial')
        self.notify=notify
        self.q=queue.Queue(16384)
        self.error=None
        self.count=0
        self.lost=0
        self.thread=threading.Thread(target=self.run,name='Arbiter capture writer',daemon=True)
        self.thread.start()
        self.send('header',schema=SCHEMA,baseline='2.5 Compact RC9',settings=settings,channels=channels,
                  mode=mode,start=start,order=ORDER,drink=os.getenv('HFMDK_DRINK_BUTTON','dpad_up').lower())
    def send(self,kind,**row):
        if self.error:return
        self.count+=1
        try:self.q.put_nowait(dict(seq=self.count,kind=kind,**row))
        except queue.Full:
            self.lost+=1
            if self.lost==1:self.notify('Capture queue overflow. Recording incomplete.')
    def run(self):
        try:
            with gzip.open(self.partial,'xt',encoding='utf8',compresslevel=1) as f:
                last=time.monotonic()
                while True:
                    row=self.q.get()
                    if row is None:break
                    f.write(json.dumps(row,separators=(',',':'),allow_nan=False)+'\n')
                    if time.monotonic()-last>3:
                        f.flush()
                        if shutil.disk_usage(self.path.parent).free<128*1024**2:raise OSError('Low disk space')
                        last=time.monotonic()
            self.partial.replace(self.path)
        except Exception as exc:
            self.error=str(exc)
            self.notify('Capture failed: '+self.error)
    def close(self,drops=0,error=None):
        if not self.error:
            try:
                self.q.put(dict(kind='end',seq=self.count+1,lost=self.lost,drops=drops,error=error,stop=time.monotonic()),timeout=5)
                self.q.put(None,timeout=5)
            except queue.Full:self.error='Writer stalled'
        self.thread.join(15)
        if self.thread.is_alive():self.error='Writer timeout'
        return self.path if not self.error else None
