"""No Frida session, controller, or hardware writes. Stream one session at a time."""
import gzip,json,csv,queue,sys,itertools,math
from collections import Counter
from pathlib import Path
from FinalTest import Runtime,Lab

class Echo:
    def write(self,requested):return tuple(requested)
    def send(self,kind,**data):
        if kind=='frame':self.frame=data

def simulation(header):
    d=header['settings']
    r=Runtime(queue.Queue(),d['native'],d['evade'])
    r.engine.configure(d)
    r.engine.hardware_channels=header['channels']
    if d.get('experimental','off')!='off':r.engine.cfg['output']='normal'
    if header['mode']!=r.engine.output_mode():raise ValueError('Output mode mismatch')
    r.engine.set_basic(d['basic'])
    r.drink_key=header['drink']
    r.armed_at=r.start_at=header['start']
    r.lab=Lab()
    r.lab.stealth.enabled=False
    r.lab.crate_enabled=False
    r.lab.food.offsets=r.engine.food_offsets.copy()
    r.lab.food.plan=r.engine.food_plan
    r.lab.food_enabled=r.engine.food_enabled
    r.lab.reload_enabled=r.engine.reload_enabled
    r.guard=r.capture=Echo()
    return r
