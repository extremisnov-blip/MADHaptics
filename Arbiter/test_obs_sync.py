import json, pathlib, tempfile, time
from obs_sync import OBSObserver, auth, RecordingConfirmation

class MockOBS:
    def __init__(self):
        self.messages=[{'op':0,'d':{'rpcVersion':1,'authentication':{'salt':'salt','challenge':'challenge'}}}]
        self.n=0
    def send(self,raw):
        m=json.loads(raw)
        if m['op']==1:
            assert m['d']['authentication']==auth('test','salt','challenge')
            self.messages.append({'op':2,'d':{'negotiatedRpcVersion':1}})
        else:
            assert m['d']['requestType']=='GetRecordStatus'
            self.n+=1
            active=self.n in (2,3,4);paused=self.n==3
            state={2:'STARTED',3:'PAUSED',4:'RESUMED',5:'STOPPED'}.get(self.n)
            if state:self.messages.append({'op':5,'d':{'eventType':'RecordStateChanged','eventData':{'outputActive':active,'outputState':'OBS_WEBSOCKET_OUTPUT_'+state,'outputPath':'test.mkv' if state=='STOPPED' else None}}})
            self.messages.append({'op':7,'d':{'requestId':m['d']['requestId'],'requestStatus':{'result':True},'responseData':{'outputActive':active,'outputPaused':paused,'outputDuration':{2:100,3:200,4:300}.get(self.n,0),'outputTimecode':'00:00:00.000','outputBytes':0}}})
    def recv(self):return json.dumps(self.messages.pop(0))
    def close(self,**kw):pass

with tempfile.TemporaryDirectory() as d:
    path=pathlib.Path(d)/'obs.jsonl';mock=MockOBS(); heard=[]
    with OBSObserver(path,time.monotonic(),'test',connect=lambda *a,**k:mock,notify=heard.append) as obs:
        assert obs.ready.wait(2)
        deadline=time.monotonic()+3
        while mock.n<5 and time.monotonic()<deadline:time.sleep(.02)
    rows=[json.loads(l) for l in path.read_text().splitlines()]
    assert not any(r['type']=='obs_error' for r in rows)
    states=[r['data']['outputState'] for r in rows if r['type']=='obs_event']
    assert states==['OBS_WEBSOCKET_OUTPUT_'+s for s in ('STARTED','PAUSED','RESUMED','STOPPED')],states
    assert any(r.get('data',{}).get('outputPath')=='test.mkv' for r in rows)
    assert all(r['send_us']<=r['mid_us']<=r['receive_us'] for r in rows if r['type']=='obs_status')
    assert 'password' not in path.read_text()
print('Mock OBS test passed: authenticated handshake, recording transitions, pause/resume, filename and timing anchors.')

# end-to-end observer confirmation deduplication
assert heard==['started','paused','resumed','stopped'],heard

heard=[]
c=RecordingConfirmation(heard.append)
c.update('idle');c.update('idle');c.event('OBS_WEBSOCKET_OUTPUT_STARTING');assert heard==[]
c.update('active');c.event('OBS_WEBSOCKET_OUTPUT_STARTED');c.event('OBS_WEBSOCKET_OUTPUT_STOPPING');c.update('idle');c.event('OBS_WEBSOCKET_OUTPUT_STOPPED')
assert heard==['started','stopped'],heard
print('Recording confirmation tests passed (events, polling fallback, no duplicate tones, initial idle silent).')
