"""Bounded archive fingerprint index for Max and Chumbucket character clips."""
import csv, hashlib, json, struct, os, tempfile, zlib
from collections import defaultdict
from pathlib import Path, PureWindowsPath

import sys
HERE = Path(sys._MEIPASS) / 'MaxObserver' if hasattr(sys,'_MEIPASS') else Path(__file__).resolve().parent
LIMIT = 192 * 1024**2

def u32(buf, offset): return struct.unpack_from('<I', buf, offset)[0]

def signature(header, fragments):
    return hashlib.sha256(header[16:32] + header[56:84] + header[160:164] + b''.join(fragments)).hexdigest()

def sample_offsets(size):
    if size < 16 or size > LIMIT: raise ValueError('unsupported compressed spline size')
    return (0, (size-16)//2, size-16)

def ban_key(b):
    if len(b)<256 or b[:8]!=bytes.fromhex('57e0e05710c0c010') or b[16:18]!=b'\x08\x01': return None
    names=u32(b,84)
    base,local,glob,virt,end,_,_=struct.unpack_from('<7I',b,212)
    if not (base+end<=len(b) and local<=glob<=virt<=end): return None
    for p in range(base+virt,base+end-11,12):
        obj,sec,name=struct.unpack_from('<III',b,p)
        if sec or bytes(b[names+name:names+name+29]).split(b'\0',1)[0]!=b'hkaSplineCompressedAnimation': continue
        h=b[base+obj:base+obj+168]
        for i in range(base+local,base+glob-7,8):
            field,target=struct.unpack_from('<II',b,i)
            if field!=obj+152: continue
            size=u32(h,160)
            if target+size>local: return None
            return signature(bytes(h),[bytes(b[base+target+o:base+target+o+16]) for o in sample_offsets(size)])
    return None

def pack_members(blob):
    if blob[4:8]!=b'SARC': return
    end=16+u32(blob,12)
    if end>len(blob): raise ValueError('bad SARC directory')
    p=16
    while p+12<=end:
        n=u32(blob,p)
        if not n: break
        if n>4096 or p+12+n>end: raise ValueError('bad SARC name')
        name=blob[p+4:p+4+n].rstrip(b'\0').decode('utf-8','replace').lower().replace('\\','/')
        off,size=struct.unpack_from('<II',blob,p+4+n)
        if off+size>len(blob): raise ValueError('bad SARC member length')
        yield name,memoryview(blob)[off:off+size]
        p+=n+12

def archive_entries(tab):
    buf=tab.read_bytes();p=8
    for _ in range(u32(buf,4)): p+=8+8*u32(buf,p+4)
    if p>len(buf) or (len(buf)-p)%16: raise ValueError('unsupported TAB layout')
    return struct.iter_unpack('<IIII',buf[p:])

def read_entry(f,offset,stored,size):
    if max(stored,size)>LIMIT: raise ValueError('entry exceeds bounded reader')
    f.seek(offset);data=f.read(stored)
    if len(data)!=stored: raise ValueError('truncated ARC')
    if stored==size:return data
    for w in [-15,15]:
        try:
            d=zlib.decompressobj(w);out=d.decompress(data,size+1)
            if d.eof and len(out)==size:return out
        except zlib.error:pass
    raise ValueError('compression not recognized zlib/raw-deflate')

def catalogue():
    with (HERE/'clips.csv').open(encoding='utf-8-sig',newline='') as f:
        return {r['path'].lower():r for r in csv.DictReader(f)}

def gameplay_path(name):
    name=name.lower()
    max_path=name.startswith('animations/characters/mmax/')
    chum_path=name.startswith('animations/characters/core_npc/chumbucket/')
    return (max_path or chum_path) and name.endswith('.ban') and not any(
        t in name for t in ('cutscene','cinematic','facialmetadata','/cine/','_cin_'))

def ingest(blob,index,paths):
    for name,data in pack_members(blob):
        if name in paths or gameplay_path(name):
            key=ban_key(data)
            if key:index.setdefault(key,set()).add(name)

def dictionary(root,note,stopped):
    paths=catalogue();index={k:set(v) for k,v in json.loads((HERE/'seed.json').read_text()).items()}
    need=defaultdict(lambda:defaultdict(set))
    for name,r in paths.items():
        need[r['first_archive']][int(r['container_hash'],16)].add(name)
    stamp=[str(root),hashlib.sha256((HERE/'seed.json').read_bytes()+(HERE/'clips.csv').read_bytes()).hexdigest()]
    for arc in sorted(need):
        path=root.joinpath(*PureWindowsPath(arc).parts)
        for file in (path,path.with_suffix('.tab')):
            try:st=file.stat();stamp.extend([st.st_size,st.st_mtime_ns])
            except OSError:stamp.extend([None,None])
    cache=HERE/'clip_index_cache.json'
    try:
        saved=json.loads(cache.read_text())
        if saved['stamp']==stamp:return saved['index'],[]
    except (KeyError,ValueError,OSError):pass
    issues=[];total=len(need)
    for i,(arc,wanted) in enumerate(sorted(need.items()),1):
        if stopped():break
        path=root.joinpath(*PureWindowsPath(arc).parts)
        try:
            entries={h:(off,n,size) for h,off,n,size in archive_entries(path.with_suffix('.tab')) if h in wanted}
            with path.open('rb') as f:
                for h in wanted:
                    if stopped():break
                    try:
                        if h not in entries:raise ValueError('container absent')
                        ingest(read_entry(f,*entries[h]),index,paths)
                    except (OSError,ValueError,struct.error) as e:issues.append([arc,format(h,'08X'),str(e)])
        except (OSError,ValueError,struct.error) as e:issues.append([arc,'',str(e)])
        try:note(path.name,i,total)
        except TypeError:note(path.name)
    result={k:sorted(v) for k,v in index.items()}
    if not issues and not stopped():
        try:
            with tempfile.NamedTemporaryFile('w',dir=HERE,delete=False,encoding='utf8') as tmp:
                json.dump({'stamp':stamp,'index':result},tmp,separators=(',',':'))
            os.replace(tmp.name,cache)
        except OSError:pass
    return result,issues
