(function () {
'use strict';
// Test 15: exact exported FMOD Ex ABI only. Metadata queries, never change audio.
const nullPointer=ptr(0), RATE=300, MAXROWS=1800, QUERY_NAMES=__QUERY_NAMES__;
const pending=new Map();let lastInstall=0;
let hooks=[], stopped=false, deadline=Date.now()+1800, batch=[], drops=0, count=0, second=0, queries=0, serial=0, busy=new Set(), names=new Map(), installed=false;
function emit(o){o.agent_utc_ms=Date.now();if(batch.length<MAXROWS)batch.push(o);else drops++;}
function flush(){if(batch.length)send({type:'audio_batch',rows:batch.splice(0)});if(drops){send({type:'audio_drops',count:drops});drops=0;}}
function allowed(){let t=Date.now();if(stopped||t>deadline)return false;if(t-second>=1000){second=t;count=0;queries=0;}if(count>=RATE){drops++;return false;}count++;return true;}
function ascii(p){try{if(p.isNull())return null;let s='';for(let i=0;i<512;i++){let c=p.add(i).readU8();if(!c)return s||null;if(c<32||c>126)return null;s+=String.fromCharCode(c);}return null;}catch(_){return null;}}
function address(m,n){let p=m.findExportByName(n);if(!p)return null;const r=Process.findRangeByAddress(p);return r&&r.protection.includes('x')?p:null;}
function keep(h,n){if(!n||h==='0x0')return;if(names.size>=4096&&!names.has(h))names.delete(names.keys().next().value);names.set(h,{name:n,at:Date.now()});}
function lookup(h){let q=names.get(h);return q&&Date.now()-q.at<30000?q.name:null;}
function install(){if(installed)return;let em=Process.findModuleByName('fmod_event64.dll'),sm=Process.findModuleByName('fmodex64.dll');if(!em||!sm)return;
let list=[], metadata=[];
function hook(m,s,cb){let p=address(m,s);if(!p)return false;try{hooks.push(Interceptor.attach(p,cb));list.push({module:m.name,symbol:s});return true;}catch(e){emit({type:'audio_warning',symbol:s,error:String(e)});return false;}}
if(em){
 const en='?start@Event@FMOD@@QEAA?AW4FMOD_RESULT@@XZ', ei='?getInfo@Event@FMOD@@QEAA?AW4FMOD_RESULT@@PEAHPEAPEADPEAUFMOD_EVENT_INFO@@@Z';
 const iname='?start@EventI@FMOD@@UEAA?AW4FMOD_RESULT@@XZ', ii='?getInfo@EventI@FMOD@@UEAA?AW4FMOD_RESULT@@PEAHPEAPEADPEAUFMOD_EVENT_INFO@@@Z';
 // Prefer public wrapper; attach just one event-start layer to avoid duplicate calls.
 const internal=!address(em,en)&&!!(address(em,iname)&&address(em,ii));const start=internal?iname:en, info=address(em,internal?ii:ei);
 const getInfo=QUERY_NAMES&&info?new NativeFunction(info,'int',['pointer','pointer','pointer','pointer']):null; if(getInfo)metadata.push('event_getInfo');
 hook(em,start,{onEnter(a){if(!allowed()||busy.has(this.threadId))return;this.h=a[0];this.id=++serial;this.at=Date.now();this.name=null;this.route='unresolved';this.tid=this.threadId;this.caller=this.returnAddress.toString();try{if(getInfo&&queries<RATE){queries++;busy.add(this.threadId);try{const out=Memory.alloc(Process.pointerSize),idx=Memory.alloc(4);out.writePointer(nullPointer);idx.writeS32(-1);if(getInfo(this.h,idx,out,nullPointer)===0){this.name=ascii(out.readPointer());this.route='event_getInfo';this.eventIndex=idx.readS32();}}finally{busy.delete(this.threadId);}}}catch(e){this.err=String(e);}if(!this.name){this.name=lookup(this.h.toString());if(this.name)this.route='observed_lookup';}},onLeave(ret){if(!this.id)return;emit({type:'audio_playback',layer:'event',symbol:start,call:this.id,call_utc_ms:this.at,thread_id:this.tid,caller:this.caller,handle:this.h.toString(),name:this.name,identity_route:this.route,event_index:this.eventIndex,result:ret.toInt32(),error:this.err});}});
 // Lookup names are evidence, not playback. Retain across the session for comparison only.
 for(const s of ['?getEvent@EventSystem@FMOD@@QEAA?AW4FMOD_RESULT@@PEBDIPEAPEAVEvent@2@@Z','?getEvent@EventGroupI@FMOD@@UEAA?AW4FMOD_RESULT@@PEBDIPEAPEAVEvent@2@@Z','?getEvent@EventProjectI@FMOD@@UEAA?AW4FMOD_RESULT@@PEBDIPEAPEAVEvent@2@@Z'])hook(em,s,{onEnter(a){if(stopped||Date.now()>deadline)return;this.n=ascii(a[1]);this.out=a[3];},onLeave(r){if(!this.n||r.toInt32()!==0)return;try{let h=this.out.readPointer().toString();keep(h,this.n);if(allowed())emit({type:'audio_lookup',symbol:s,name:this.n,handle:h});}catch(_){}}});
}
if(sm){const play='?playSound@System@FMOD@@QEAA?AW4FMOD_RESULT@@W4FMOD_CHANNELINDEX@@PEAVSound@2@_NPEAPEAVChannel@2@@Z', gn='?getName@Sound@FMOD@@QEAA?AW4FMOD_RESULT@@PEADH@Z';let p=address(sm,gn);let getName=QUERY_NAMES&&p?new NativeFunction(p,'int',['pointer','pointer','int']):null; if(getName)metadata.push('sound_getName');
 hook(sm,play,{onEnter(a){this.out=a[4];if(!allowed()||busy.has(this.threadId))return;this.h=a[2];this.id=++serial;this.at=Date.now();this.tid=this.threadId;this.name=null;this.paused=(a[3].toInt32()&255)!==0;this.out=a[4];this.caller=this.returnAddress.toString();try{if(getName&&!this.h.isNull()&&queries<RATE){queries++;busy.add(this.threadId);try{const b=Memory.alloc(512);b.writeU8(0);if(getName(this.h,b,512)===0)this.name=ascii(b);}finally{busy.delete(this.threadId);}}}catch(e){this.err=String(e);}},onLeave(r){if(!this.id){if(r.toInt32()===0)try{pending.delete(this.out.readPointer().toString());}catch(_){}return;}const row={type:'audio_playback',layer:'sample',symbol:play,call:this.id,call_utc_ms:this.at,thread_id:this.tid,caller:this.caller,handle:this.h.toString(),name:this.name,identity_route:'sound_getName',paused:this.paused,result:r.toInt32(),error:this.err};
   if(row.result===0)try{const h=this.out.readPointer().toString();row.channel_handle=h;pending.delete(h);if(this.paused&&this.name&&h!=='0x0'){if(pending.size>=512)pending.delete(pending.keys().next().value);pending.set(h,row);}}catch(_){}emit(row);}});
 const pause='?setPaused@Channel@FMOD@@QEAA?AW4FMOD_RESULT@@_N@Z',stop='?stop@Channel@FMOD@@QEAA?AW4FMOD_RESULT@@XZ';
 hook(sm,pause,{onEnter(a){if(stopped||Date.now()>deadline||(a[1].toInt32()&255)!==0)return;this.h=a[0].toString();this.row=pending.get(this.h);},onLeave(r){if(!this.row||r.toInt32()!==0||pending.get(this.h)!==this.row)return;pending.delete(this.h);if(Date.now()-this.row.call_utc_ms>2000)return;emit(Object.assign({},this.row,{symbol:pause,call:++serial,scheduled_utc_ms:this.row.call_utc_ms,call_utc_ms:Date.now(),paused:false,thread_id:this.threadId,phase:'unpaused'}));}});
 hook(sm,stop,{onEnter(a){pending.delete(a[0].toString());}});
}
installed=true; const eventHook=list.some(x=>x.symbol.startsWith('?start@Event')), sampleHook=list.some(x=>x.symbol.startsWith('?playSound@System@')); const ready=eventHook&&sampleHook&&metadata.length===2; emit({type:'audio_inventory',hooks:list,metadata_routes:metadata,ready:ready,status:ready?'metadata playback hooks attached':'required playback or name-query route unavailable'});
}
function listen(){recv('audio_lease',()=>{deadline=Date.now()+1800;listen();});}listen();
let timer=setInterval(()=>{try{if(!installed&&Date.now()<deadline&&Date.now()-lastInstall>=1000){lastInstall=Date.now();install();}flush();}catch(e){installed=true;emit({type:'audio_install_error',error:String(e)});flush();}},40);
rpc.exports={finish(){stopped=true;clearInterval(timer);for(const h of hooks)try{h.detach();}catch(_){}flush();return true;}};

})();
