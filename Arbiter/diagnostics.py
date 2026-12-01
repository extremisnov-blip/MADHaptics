"""Opt-in detail, bounded default fault records. No system inventory collected."""
import queue, threading, json, time
class DiagnosticLog:
    def __init__(self,path,enabled):
        self.path=path;self.enabled=enabled;self.q=queue.Queue(2048);self.thread=None;self.dropped=0
    def __enter__(self):
        self.thread=threading.Thread(target=self._run,daemon=True);self.thread.start();return self
    def record(self,o,t0):
        if not self.enabled and o.get('type') not in ('runtime_fault','stop_error','hook_error','frida_error','capture_fault'):return
        try:self.q.put_nowait({'host_ms':round((time.monotonic()-t0)*1000),**o})
        except queue.Full:self.dropped+=1
    def flush(self):pass
    def _run(self):
        f=None
        try:
            while True:
                o=self.q.get()
                if o is None:break
                if f is None:f=self.path.open('w',encoding='utf-8',buffering=1)
                if not self.enabled and f.tell()>65536:continue
                f.write(json.dumps(o)+'\n')
        except Exception as e:print('Diagnostic writer unavailable:',e,flush=True)
        finally:
            if f:
                if self.dropped:f.write(json.dumps({'type':'diagnostic_gap','count':self.dropped})+'\n')
                f.close()
    def __exit__(self,*exc):
        try:self.q.put(None,timeout=.2)
        except queue.Full:return
        self.thread.join(1)
