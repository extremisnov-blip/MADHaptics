"""Offline only. Replay a matching observer ZIP and test log through the live mixer.

No process attachment, input synthesis, controller access or network calls.
Run with Python 3.10+ and the two file paths, in either order.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import queue
import zipfile

import FinalTest as app
from audio_forward import forwardable_audio
from x1nput_route import packet


def rows(source):
    for line in source:
        if line.strip():
            yield json.loads(line)


class ReplayClock:
    def __init__(self, origin):
        self.origin = origin
        self.ms = 0

    def monotonic(self):
        return 1000 + self.ms * .001

    def time(self):
        return (self.origin + self.ms) * .001


class Sink:
    def __init__(self, clock):
        self.clock = clock
        self.frames = []
        self.writes = 0

    def write(self, value):
        if len(value) != 4 or any(x < 0 or x > 100 for x in value):
            raise ValueError(value)
        if packet(value, 2)[2:6] != bytes(value):
            raise ValueError('Bluetooth channel encoding error')
        if packet(value, 1)[2:6] != bytes(round(x * 255 / 100) for x in value):
            raise ValueError('USB channel encoding error')
        self.writes += 1
        if not self.frames or self.frames[-1][1] != value:
            self.frames.append((self.clock.ms, value))
        return value


def prepare(archive, log):
    targets = json.loads((app.ROOT / 'MaxObserver/audio_targets.json').read_text(encoding='utf-8'))
    leaves = {n.rsplit('/', 1)[-1] for n in targets['names']}
    events = []
    armed = 0
    direct = False
    with open(log, encoding='utf-8-sig') as src:
        records = rows(src)
        first = next(records)
        origin = first['utc_ms'] - first['ms']
        for r in records:
            if r['type']=='field_input':events.append((r['ms'],r))
            if r['type']=='drink_input':
                events.append((r['ms'],dict(type='drink_input',down=r['down'])))
            elif r['type']=='native_request':
                events.append((r['ms'], dict(type='native_request', left=r['left'],
                              right=r['right'], ms=r.get('call_utc_ms'))))
            elif r.get('message', '').startswith('Setup complete'):
                armed = r['ms']
            elif r.get('message', '').startswith('Verified direct shield'):
                direct = True
            elif r['type']=='signal' and r.get('event', {}).get('type') == 'direct_gui':
                events.append((r['ms'], r['event']))
        end = r['ms']
    with zipfile.ZipFile(archive) as capture:
        for fn in ('timeline.jsonl', 'audio_observations.jsonl'):
            with capture.open(fn) as src:
                for r in rows(src):
                    if fn.startswith('audio') and (r.get('type') != 'audio_playback'
                                                  or not forwardable_audio(r, leaves)):
                        continue
                    stamp = r.get('host_utc_ms', r.get('utc_ms'))
                    if stamp is None:
                        continue
                    when = stamp - origin
                    if armed <= when <= end:
                        events.append((when, r))
    if not any(r['type'] == 'animation_playback' for _, r in events):
        raise ValueError('No matching animation times. Check that these files are from one run.')
    events.sort(key=lambda pair: pair[0])
    return origin, armed, end, direct, events


def replay(prepared, step=8, native=False):
    origin, armed, end, direct, events = prepared
    runtime = app.Runtime(queue.Queue(), native_enabled=native)
    clock = ReplayClock(origin)
    sink = Sink(clock)
    runtime.guard = app.GuardedOutput(sink, clock=clock.monotonic, start=False)
    runtime.armed_at = 1000 + armed * .001
    runtime.direct_gui = direct
    decisions = []
    def decision(msg, **data):
        decisions.append((clock.ms, msg, data))
    runtime.engine.log = decision
    runtime.record = lambda *a, **kw: None
    real = app.time
    pos = 0
    last_write = 0
    try:
        app.time = clock
        for tick in range(armed, end + 1201, step):
            while pos < len(events) and events[pos][0] <= tick:
                clock.ms, row = events[pos]
                pos += 1
                if row['type']=='field_input':
                    runtime.engine.pad_sample(row,clock.monotonic());continue
                if row['type'] in ('native_request', 'direct_gui','drink_input'):
                    runtime.put(row)
                else:
                    runtime.feed(row)
            clock.ms = tick
            runtime.drain()
            now = clock.monotonic()
            runtime.engine.tick(now)
            last_write = runtime.write_frame(now, last_write)
            runtime.guard.check_deadline()
            runtime.guard.refresh()
        if runtime.drops or runtime.guard.fault or not runtime.events.empty():
            raise ValueError((runtime.drops, runtime.guard.fault, runtime.events.qsize()))
    finally:
        app.time = real
    return decisions, sink


def summarize(log, sink):
    tally = Counter()
    for ms, msg, data in log:
        if msg == 'Grand closing impact':
            family = data['family']
            tally[family] += 1
            if family in ('disarm', 'arm'):
                phases = [(65, 0, 0, 100), (0, 0, 0, 0), (0, 65, 100, 0), (75, 75, 100, 100)]
                values = [v for t, v in sink.frames if ms <= t <= ms + 210]
                if values[:4] == phases:
                    tally[family + '_four_phases'] += 1
                else:
                    print('Check phases at', ms, family, values[:5])
        elif msg == 'Grand shiv completion':
            tally['shiv'] += 1
        elif msg.startswith('Melee Fury impact'):
            tally['melee_hits'] += 1
        elif msg == 'Fury gain observed':
            tally[data['name']] += 1
    return dict(sorted(tally.items()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs=2, type=Path)
    parser.add_argument('--step', default=8, type=int, choices=range(8, 21))
    parser.add_argument('--native', action='store_true')
    args = parser.parse_args()
    archive, log = sorted(args.files, key=lambda p: p.suffix.lower() != '.zip')
    decisions, sink = replay(prepare(archive, log), args.step, args.native)
    print(json.dumps(summarize(decisions, sink), indent=2))
    print(sink.writes, 'simulated writes, USB and Bluetooth encoding checked.')
    print('This replay estimates timing. It cannot measure physical motor response.')
