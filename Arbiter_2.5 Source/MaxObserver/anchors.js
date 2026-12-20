'use strict';
const cfg=__BUILD__;
const game=Process.getModuleByName('MadMax.exe');
if(Process.pointerSize!==8 || game.size!==cfg.size) throw Error('The Steam build does not match the reference executable.');
const base=game.base, owners=new Map(), hooks=[];
for(const t of ['CCharacter','CPlayer']) for(const [v,adjust] of cfg.types[t]) owners.set(base.add(v).toString(),[t,adjust]);
function binding(b){
  const rec=base.add(b.record),fn=base.add(b.off);
  if(!rec.readPointer().equals(fn)||rec.add(8).readU32()!==b.hash||!(Process.findRangeByAddress(fn)?.protection||'').includes('x'))
    throw Error('Runtime binding validation failed at '+fn);
  return fn;
}
const pf=binding(cfg.player);
const active=new Map();
let last=-Infinity,paused=false,enabled=true,playerWrapper=null,vehicleSig=null,vehicleSigAt=-Infinity;
const start=Date.now();
let pending=[],pendingDropped=0;
const lastExtra=new Map();
function now(){return Date.now()-start;}
function rva(p){try{return p.compare(base)>=0&&p.compare(base.add(game.size))<0?'0x'+p.sub(base).toString(16):null;}catch(_){return null;}}
function emit(o){if(!enabled||paused)return;if(pending.length>=16384){pendingDropped++;return;}pending.push(Object.assign({ms:now(),utc_ms:Date.now()},o));}
function flush(){if(pendingDropped){pending.push({type:'agent_queue_dropped',count:pendingDropped,ms:now(),utc_ms:Date.now()});pendingDropped=0;}if(pending.length){const batch=pending;pending=[];send(batch);}}
function collect(p,out){try{const o=owners.get(p.readPointer().toString());if(o)out.set(p.sub(o[1]).toString(),o[0]);}catch(_){}}
// Decode the call sites before attaching any hook to GetPlayer.
const sites=[];
for(let p=pf;p.compare(base.add(cfg.player.end))<0;){const ins=Instruction.parse(p);if(ins.mnemonic==='call'&&ins.size>=5)sites.push(p);p=ins.next;}
function value(p){try{return p.readU64().toString()+'/'+p.add(8).readPointer();}catch(_){return '';}}
function completeConversion(t){if(t.proposed&&value(t.out)!==t.before&&t.out.readU32()===0x70000)t.conversions.push([value(t.out),t.proposed]);t.proposed=null;}
hooks.push(Interceptor.attach(pf,{
  onEnter(a){if(!enabled||paused||!this.returnAddress.equals(base.add(0x2fb7527))||Date.now()-last<750)return;last=Date.now();this.trial=true;active.set(this.threadId,{out:a[0],regs:new Map(),conversions:[]});},
  onLeave(r){if(!this.trial)return;const t=active.get(this.threadId);active.delete(this.threadId);try{
    if(!r.equals(t.out)||r.readU32()!==0x70000||r.add(4).readU32()!==0)throw Error();
    completeConversion(t);const w=r.add(8).readPointer();playerWrapper=w.toString();const val=[w.readPointer(),w.add(8).readPointer()],wrapped=new Map();if(due('player_descriptor_shadow',1000))emit({type:'decoder_audit',route:'GetPlayer',target:targetSnapshot(r)});collect(w,wrapped);
    for(const p of val){collect(p,wrapped);try{collect(p.readPointer(),wrapped);}catch(_){}}
    const conversion=[];for(const [out,items] of t.conversions)if(out===value(r))conversion.push(...items);
    send({type:'anchor',key:val.map(String).join('/'),wrapped:Array.from(wrapped),conversion,registers:Array.from(t.regs),agent_ms:now(),utc_ms:Date.now()});
  }catch(_){send({type:'anchor',key:null,wrapped:[],conversion:[],registers:[],agent_ms:now(),utc_ms:Date.now()});}}
}));
for(const site of sites){try{hooks.push(Interceptor.attach(site,function(){const t=active.get(this.threadId);if(!t)return;try{
  completeConversion(t);const c=this.context,args=[c.rcx,c.rdx,c.r8,c.r9],actors=new Map();collect(c.rax,t.regs);for(const a of args)collect(a,actors);
  if(actors.size===1&&args.some(p=>p.equals(t.out))){t.before=value(t.out);t.proposed=Array.from(actors);}
}catch(_){}}));}catch(e){emit({type:'hook_note',name:'GetPlayer conversion site',message:String(e)});}}

// Derive conservative readable object spans from the Steam executable's own vtables.
function fieldBound(type,minimum){let bound=minimum;const table=cfg.types[type].find(r=>r[1]===0);const vt=base.add(table[0]);
  for(let n=0;n<128;n++)try{let p=vt.add(8*n).readPointer();if(p.compare(base)<0||p.compare(base.add(game.size))>=0||!Process.findRangeByAddress(p)?.protection.includes('x'))break;
    for(let i=0;i<12;i++){const ins=Instruction.parse(p),ops=ins.operands;for(const op of ops)if(op.type==='mem'&&op.value.base==='rcx'&&!op.value.index&&op.value.disp>=0&&op.value.disp<8192&&ins.mnemonic!=='lea')bound=Math.max(bound,op.value.disp+(op.size||1));
      if(/^(call|j|ret|int|ud)/.test(ins.mnemonic)||(ins.regsWritten||[]).some(r=>['rcx','ecx','cx','cl'].includes(r)))break;
      if(ops[0]?.type==='reg'&&['rcx','ecx','cx','cl'].includes(ops[0].value))break;p=ins.next;}
  }catch(_){break;}return bound;}
const bounds={};
for(const [t,size] of [['CCharacter',952],['CPlayer',1128],['CAnimationInstanceImpl@NAnimationSystem',8],['CAnimatedModel',8]])bounds[t]=fieldBound(t,size);
try{hooks.push(Interceptor.attach(binding(cfg.vehicle),{onEnter(a){if(!enabled||paused||!this.returnAddress.equals(base.add(0x2fb754f)))return;try{
  if(a[2].readU32()===0x30000&&a[2].add(4).readU32()===0&&a[2].add(8).readFloat()===2)
    send({type:'collision',agent_ms:now(),utc_ms:Date.now()});
}catch(_){}}}));}catch(e){emit({type:'hook_note',name:'Vehicle collision binding',message:String(e)});}

// Shared, read-only event helpers. These offsets/callers are from the previously
// field-tested Game13 Observer 02 for this exact MadMax.exe fingerprint.
function tryHook(off,name,callbacks){try{const p=base.add(off),r=Process.findRangeByAddress(p);if(!r||!r.protection.includes('x'))throw Error('not executable');hooks.push(Interceptor.attach(p,callbacks));emit({type:'hook_status',name,status:'attached',rva:rva(p)});}catch(e){emit({type:'hook_status',name,status:'unavailable',error:String(e),rva:'0x'+off.toString(16)});}}
function slot(p){try{const tag=p.readU32();if(p.add(4).readU32()!==0)return null;const v=p.add(8);
  if(tag===0x30000){const n=v.readFloat();return Number.isFinite(n)?{tag,value:n}:null;}
  if(tag===0x10000){const n=v.readU32();return n<=1?{tag,value:n}:null;}
  if(tag===0x70000)return {tag,raw:v.readPointer().toString()};
  if((tag>>>16)===4){const n=tag&65535;if(n>0&&n<=160){const text=v.readPointer().readUtf8String(n);if(text&&/^[\x20-\x7e]+$/.test(text))return {tag,text};}}
  return {tag,raw:v.readPointer().toString()};
}catch(_){return null;}}
function cppstr(p){try{const n=p.add(16).readU64().toNumber(),c=p.add(24).readU64().toNumber();if(n<1||n>160||c<n||c>1000000)return null;return(c<16?p:p.readPointer()).readUtf8String(n);}catch(_){return null;}}
function due(key,period){const t=now(),prev=lastExtra.has(key)?lastExtra.get(key):-Infinity;if(t-prev<period)return false;lastExtra.set(key,t);if(lastExtra.size>8192)lastExtra.clear();return true;}

// Three named Game13 event-dispatch routes. Keep unknown event names as well.
for(const [off,route] of [[0x20fb590,'A'],[0x20fb650,'B'],[0x20fb710,'C']])tryHook(off,'Game event route '+route,{onEnter(a){
  if(!enabled||paused)return;const name=cppstr(a[1]);if(name&&/^[\x20-\x7e]+$/.test(name))emit({type:'game_event',name,route,caller_rva:rva(this.returnAddress),thread_id:this.threadId,...(/canteen|cantine|heal|drink|water|wall[_ .]?(finisher|kill)/i.test(name)?{raw_slots:[slot(a[2]),slot(a[3])]}:{})});
}});

// Relevant direct action dispatch (verified Observer 13 binding).
try{const q=binding({off:34401920,record:24829744,hash:2464879172});
 hooks.push(Interceptor.attach(q,{onEnter(a){if(!enabled||paused||rva(this.returnAddress)!=='0x2fb7596')return;
  const target=slot(a[2]),action=slot(a[3]);if(action?.text&&/canteen|cantine|heal|drink|water|wall[_ .]?(finisher|kill)/i.test(action.text)&&due('heal_action:'+action.text+':'+target?.raw,80))emit({type:'weapon_signal_candidate',name:action.text,target,player_match:!!(playerWrapper&&target?.raw===playerWrapper),caller_rva:rva(this.returnAddress)});if(!action?.text&&due('queueact_binary_shadow',250))emit({type:'decoder_audit',route:'QueueAct unresolved',method:methodSlot(a[3]),target:targetSnapshot(a[2]),caller_rva:rva(this.returnAddress)});if(action?.text&&/^(ACT_PRESS_JUMP|ACT_STEP_INTO_FALL|ACT_JUMP|MOD_DO_JUMP_TRANSITIONS)$/i.test(action.text)&&due('jump_action:'+action.text+':'+target?.raw,100))emit({type:'weapon_signal_candidate',name:action.text,target,player_match:!!(target?.raw&&playerWrapper&&target.raw===playerWrapper),caller_rva:rva(this.returnAddress)});if(action&&action.text&&/creature|health.full|extract.food|eat.creature/i.test(action.text)&&due('creature_action:'+action.text,150))emit({type:'weapon_signal_candidate',name:'creature_action_candidate',action:action.text,player_match:!!(target&&target.raw&&playerWrapper&&target.raw===playerWrapper)});if(action?.text&&/^(?:I?ACT_HARPOON_PULL(?:_LIGHT|_HEAVY)?)$/i.test(action.text)&&due('harpoon_pull:'+action.text+':'+target?.raw,150))emit({type:'weapon_signal_candidate',name:'harpoon_pull_candidate',action:action.text,target,caller_rva:rva(this.returnAddress)});if(action&&action.text==='ACT_HIT_BY_SPEAR')emit({type:'boarding_action',name:action.text,target,player_match:!!(target&&target.raw&&playerWrapper&&target.raw===playerWrapper),caller_rva:rva(this.returnAddress)});
 }}));emit({type:'hook_status',name:'QueueAct boarding action',status:'attached'});
}catch(e){emit({type:'hook_status',name:'QueueAct boarding action',status:'unavailable',error:String(e)});}
try{const v=binding({off:34375936,record:24827216,hash:1373660434});
 hooks.push(Interceptor.attach(v,{onEnter(a){this.keep=false;if(!enabled||paused||!playerWrapper)return;const x=slot(a[2]);if(x&&x.raw===playerWrapper&&due('player_vehicle',100)){this.keep=true;this.out=a[0];}else if(x?.tag===0x70000&&due('vehicle_ownership_shadow',500)){emit({type:'decoder_audit',route:'GetVehicle',target:targetSnapshot(a[2]),player_wrapper:playerWrapper,caller_rva:rva(this.returnAddress)});}},onLeave(r){if(!this.keep)return;const ret=slot(r),x=ret?.tag===0x70000?ret:slot(this.out);if(x&&x.tag===0x70000){vehicleSig=vehicleIdentity(x);vehicleSigAt=now();emit({type:'player_vehicle_candidate',name:'GetVehicle player wrapper match',inside:x.raw!=='0x0',result:x});}}}));
 emit({type:'hook_status',name:'GetVehicle player candidate',status:'attached'});
}catch(e){emit({type:'hook_status',name:'GetVehicle player candidate',status:'unavailable',error:String(e)});}
// Read-only typed vehicle observations. Only accept a fresh player GetVehicle identity.
function vehicleIdentity(x){try{if(!x||x.tag!==0x70000||x.raw==='0x0')return null;const p=ptr(x.raw),a=p.readU64().toString(16),b=p.add(8).readPointer();return a==='0'||b.isNull()?null:a+':'+b.toString();}catch(_){return null;}}
function ownedVehicle(x){return !!(vehicleSig&&now()-vehicleSigAt<1000&&vehicleIdentity(x)===vehicleSig);}
const velocityMatches=new Map();
tryHook(0x213f460,'StartEngine_candidate',{onEnter(a){if(enabled&&!paused&&rva(this.returnAddress)==='0x2fb754f'&&ownedVehicle(slot(a[2])))emit({type:'weapon_signal_candidate',name:'engine_start_candidate',vehicle:vehicleSig});}});
// Verified legacy Arbiter state bindings, gated on the existing player vehicle identity.
for(const [off,record,hash,name,tag,period] of [[34875120, 24851248, 3564408478, "rpm", 196608, 40], [34857856, 24852464, 4021857912, "gear", 196608, 40], [34873008, 24850864, 1029734043, "health", 196608, 40], [34862992, 24852272, 819593979, "boost", 65536, 40], [34866256, 24852720, 1709646031, "contact_candidate", 196608, 50], [34862560, 24852208, 2802896270, "load", 196608, 40], [34857648, 24851600, 2975003610, "accelerator", 196608, 80], [34858304, 24851664, 3402047676, "reverse_input", 196608, 80], [34859200, 24851728, 3439248686, "handbrake", 196608, 80], [34861984, 24852112, 2218793350, "engine_running", 65536, 120]])try{
 const f=binding({off,record,hash});hooks.push(Interceptor.attach(f,{onEnter(a){this.id=null;if(!enabled||paused||rva(this.returnAddress)!=='0x2fb754f'||!ownedVehicle(slot(a[2]))||!due('grand_vehicle_'+name,period))return;this.id=vehicleSig;},onLeave(r){if(!this.id||this.id!==vehicleSig)return;const x=slot(r);if(x&&x.tag===tag&&Number.isFinite(x.value))emit({type:'weapon_signal_candidate',name:'arbiter_vehicle_state',state:name,value:x.value,vehicle:this.id});}}));emit({type:'hook_status',name:'Grand vehicle '+name,status:'attached'});
}catch(e){emit({type:'hook_status',name:'Grand vehicle '+name,status:'unavailable',error:String(e)});}

try{const f=binding({off:0x213e6f0,record:0x17b3450,hash:0xda1e0f19});hooks.push(Interceptor.attach(f,{onEnter(a){this.id=null;if(enabled&&!paused&&ownedVehicle(slot(a[2]))&&due('player_fuel',120)){this.id=vehicleSig;this.out=a[0];}},onLeave(r){if(!this.id||this.id!==vehicleSig)return;const x=slot(r)||slot(this.out);if(x&&x.tag===0x30000&&x.value>=0&&x.value<100000)emit({type:'weapon_signal_candidate',name:'player_vehicle_fuel',value:x.value,vehicle:this.id});}}));emit({type:'hook_status',name:'Player vehicle fuel candidate',status:'attached'});}catch(e){emit({type:'hook_status',name:'Player vehicle fuel candidate',status:'unavailable',error:String(e)});}
try{const f=binding({off:0x213db60,record:0x17b3090,hash:0x66fefbbe});hooks.push(Interceptor.attach(f,{onEnter(a){this.id=null;if(enabled&&!paused&&ownedVehicle(slot(a[2]))&&due('player_velocity',80)){this.id=vehicleSig;this.out=a[0];}},onLeave(r){if(!this.id||this.id!==vehicleSig)return;const v=vehicleIdentity(slot(r)||slot(this.out));if(v){if(velocityMatches.size>64)velocityMatches.clear();velocityMatches.set(this.threadId,{id:v,vehicle:this.id,ms:now()});}}}));
const length=binding({off:0x23fe890,record:0x17c5900,hash:0x59dd69b2});hooks.push(Interceptor.attach(length,{onEnter(a){this.match=null;if(!enabled||paused)return;const m=velocityMatches.get(this.threadId);if(m&&m.vehicle===vehicleSig&&now()-m.ms<25&&vehicleIdentity(slot(a[2]))===m.id){this.match=m;this.out=a[0];velocityMatches.delete(this.threadId);}},onLeave(r){if(!this.match||this.match.vehicle!==vehicleSig)return;const x=slot(r)||slot(this.out);if(x&&x.tag===0x30000&&x.value>=0&&x.value<300)emit({type:'weapon_signal_candidate',name:'player_vehicle_speed',value:x.value,vehicle:this.match.vehicle});}}));emit({type:'hook_status',name:'Matched vehicle speed candidate',status:'attached'});}catch(e){emit({type:'hook_status',name:'Matched vehicle speed candidate',status:'unavailable',error:String(e)});}
// Read-only flame-state candidates from the corrected binding catalogue.
for(const [off,record,hash,phase] of [[0x20ceb80,0x17af890,0xbaaca03b,'on'],[0x20cec30,0x17af8b0,0x4e1d1c0d,'off']])try{
 const f=binding({off,record,hash});hooks.push(Interceptor.attach(f,{onEnter(a){if(!enabled||paused)return;const target=targetSnapshot(a[2]);if(target?.raw&&due('flame:'+phase+':'+target.raw,60))emit({type:'weapon_signal_candidate',name:'sideburner_flame',phase,target,caller_rva:rva(this.returnAddress)});}}));emit({type:'hook_status',name:'Flame '+phase,status:'attached'});
}catch(e){emit({type:'hook_status',name:'Flame '+phase,status:'unavailable',error:String(e)});}
// Test 12: typed binary identifier decoder. A string slot's payload is a pointer,
// not an inline hash. Four bytes may be binary, including NUL and invalid UTF-8.
function hex32(n){return '0x'+(n>>>0).toString(16).padStart(8,'0');}
function methodSlot(q){
 const o={valid:false};
 try{
  o.tag=q.readU32();o.flags=q.add(4).readU32();o.inline=q.add(8).readU32();o.payload=q.add(8).readPointer().toString();
  if(o.flags!==0)return o;
  if((o.tag>>>16)===4){
   o.length=o.tag&65535;if(o.length===0){o.text='';o.valid=true;return o;}
   if(o.length>160)return o;
   const bytes=new Uint8Array(q.add(8).readPointer().readByteArray(Math.min(o.length,32)));
   o.bytes=Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join('');
   if(o.length===4){o.binary=(bytes[0]|bytes[1]<<8|bytes[2]<<16|bytes[3]<<24)>>>0;o.binary_be=(bytes[0]<<24|bytes[1]<<16|bytes[2]<<8|bytes[3])>>>0;}
   if(o.length<=32&&bytes.every(b=>b>=32&&b<=126))o.text=String.fromCharCode(...bytes);
   o.valid=true;return o;
  }
  // Preserve legacy inline comparison separately, never mistake object/float/bool for a method.
  o.valid=true;return o;
 }catch(_){return o;}
}
function methodMatch(o,h,word){
 if(!o.valid)return null;
 if((o.tag>>>16)===4){
  // Call/Call1 hashes are stored in catalogue byte order (verified against Test11).
  // Only the independently observed ObjectEvent alias is accepted in reverse order.
  if(o.binary_be===h)return 'pointed_be32';
  if(h===0x27712957&&word==='@27712957'&&o.binary===h)return 'object_event_le_alias';
  if(o.text===word || (o.text&&o.text.toLowerCase()==='@'+hex32(h).slice(2)) || (o.text&&o.text.toLowerCase()===hex32(h)))return 'text';
  return null;
 }
 if(![0x70000,0x30000,0x10000].includes(o.tag)&&o.inline===h)return 'legacy_inline';
 return null;
}
function oldMethod(o,h,word){return o.flags===0&&(o.inline===h||o.text===word||o.text?.toLowerCase()===('@'+hex32(h).slice(2)));}
// A two-word snapshot is a descriptor candidate, NOT a proven game object identity.
function targetSnapshot(q){const x=slot(q);if(!x||x.tag!==0x70000||!x.raw||x.raw==='0x0')return x;try{const p=ptr(x.raw);x.descriptor=[p.readU64().toString(16),p.add(8).readPointer().toString()];}catch(_){}return x;}
const methods=[[0x43774782,'FireHeld','held','request'],[0xcb09a5f1,'FireNotHeld','notheld','request'],[0x0dfca641,'FirePressed','pressed','request'],[0xa0519207,'FireReleased','released','request'],[0xeac7f3dc,'SelectSideBurner','sideburner','selection'],[0xf506457c,'SelectHarpoon','harpoon','selection'],[0x40136e58,'SelectThunderstick','thunderstick','selection'],[0x6625eb29,'SelectShotgun','other','selection'],[0x2b9c00bb,'SelectSniper','other','selection'],[0xd7501961,'ToggleLeft','other','selection'],[0x464710be,'ToggleRight','other','selection'],[0x033d265b,'WeaponSelected','noarg','selection']];
const stats={},budgets=new Map();
function stat(route,key){const r=stats[route]||(stats[route]={});r[key]=(r[key]||0)+1;}
function audit(route,o,ctx,a,match){
 stat(route,'calls');
 const candidates=route==='ObjectEvent'?[[0x4702fafb,'@4702fafb'],[0x27712957,'@27712957']]:methods;
 const old=route==='ObjectEvent'?candidates.find(m=>o.flags===0&&(o.inline===m[0]||(m[0]===0x27712957&&o.text==="W)q'")||(m[0]===0x4702fafb&&o.text?.toLowerCase()==='@4702fafb'))):candidates.find(m=>oldMethod(o,m[0],m[1]));
 if(old)stat(route,'old:'+old[1]);
 if(match){stat(route,'new:'+match[1]);if(!old||old[0]!==match[0])stat(route,'recovered:'+match[1]);}else stat(route,'unmatched');
 if(old&&(!match||old[0]!==match[0]))stat(route,'old_only:'+old[1]);
 const t=now(),b=budgets.get(route)||{at:t,count:0};if(t-b.at>=1000){b.at=t;b.count=0;}budgets.set(route,b);
 // Bounded shadow logging; all calls counted, samples only. Never sent to motor state machines.
 if(b.count>=6)return;const key=route+':'+o.tag+':'+(o.bytes||o.text||hex32(o.inline||0))+':'+rva(ctx.returnAddress);
 if(!due('decode_audit:'+key,750))return;b.count++;
 emit({type:'decoder_audit',route,method:o,matched:match?match[1]:null,old_match:old?old[1]:null,target:targetSnapshot(a[2]),argument:route==='Call1'?methodSlot(a[4]):null,caller_rva:rva(ctx.returnAddress),thread_id:ctx.threadId});
}
function auditSummary(){if(Object.keys(stats).length)emit({type:'decoder_summary',routes:JSON.parse(JSON.stringify(stats)),cumulative:true});}
const auditTimer=setInterval(auditSummary,10000);
function findMethod(o){return methods.find(m=>methodMatch(o,m[0],m[1]));}
for(const [off,record,hash,route] of [[0x213aca0,0x17b4ad0,0x8cb1a480,'Call'],[0x213aed0,0x17b4af0,0x81073701,'Call1']])try{
 const q=binding({off,record,hash});hooks.push(Interceptor.attach(q,{onEnter(a){if(!enabled||paused)return;
  const o=methodSlot(a[3]),m=findMethod(o);audit(route,o,this,a,m);if(!m)return;
  const [h,word,mode,kind]=m,encoding=methodMatch(o,h,word),target=targetSnapshot(a[2]);
  const common={target,method:word,decode_encoding:encoding,old_match:oldMethod(o,h,word),method_hash:hex32(h),caller_rva:rva(this.returnAddress),thread_id:this.threadId};
  // Only the previously supported Call route is eligible for fire/selection output.
  // Other Call1 method hits are shadow evidence until their argument semantics are known.
  if(route==='Call1'){
   if(word!=='WeaponSelected')return;
   const v=methodSlot(a[4]);if((v.tag>>>16)!==4||!v.valid||!['','thunderstick'].includes(v.text))return;
   emit({type:'weapon_selection_candidate',name:word,mode:v.text==='thunderstick'?'thunderstick':'harpoon',evidence:'Game13 WeaponSelected Call1 argument',...common});return;
  }
  if(kind==='request'){
   if(target?.raw&&due('fire_req:'+(target.descriptor?.join(':')||target.raw)+':'+mode,mode==='held'||mode==='notheld'?120:25))emit({type:'weapon_signal_candidate',name:'weapon_fire_request',phase:mode,...common});
  }else emit({type:'weapon_selection_candidate',name:word,mode,evidence:mode==='noarg'?'Game13 WeaponSelected Call argument':'Game13 explicit selection method',...common});
 }}));emit({type:'hook_status',name:'Test12 binary decoder '+route,status:'attached'});
}catch(e){emit({type:'hook_status',name:'Test12 binary decoder '+route,status:'unavailable',error:String(e)});}
try{const q=binding({off:0x213b940,record:0x17b4b70,hash:0x1565fd39});hooks.push(Interceptor.attach(q,{onEnter(a){if(!enabled||paused)return;
 const o=methodSlot(a[3]);const m=[[0x4702fafb,'@4702fafb'],[0x27712957,'@27712957']].find(m=>methodMatch(o,m[0],m[1]));audit('ObjectEvent',o,this,a,m);if(!m)return;
 const target=targetSnapshot(a[2]);if(due('sideburner:'+target?.raw+':'+m[0],80))emit({type:'weapon_signal_candidate',name:'sideburner_object_event',target,event_hash:hex32(m[0]),event_text:o.text||null,decode_encoding:methodMatch(o,m[0],m[1]),old_pointer_low32:hex32(o.inline),caller_rva:rva(this.returnAddress),thread_id:this.threadId});
}}));emit({type:'hook_status',name:'Test12 binary object event decoder',status:'attached'});}catch(e){emit({type:'hook_status',name:'Test12 binary object event decoder',status:'unavailable',error:String(e)});}
// Exact named effect arguments only; candidate ownership is not established.
for(const [off,record,hash] of [[0x20cdd50,0x17af410,0x62f859c4],[0x20ce8d0,0x17af430,0xc64c251e]])try{
 const f=binding({off,record,hash});hooks.push(Interceptor.attach(f,{onEnter(a){if(!enabled||paused)return;for(let i=2;i<=4;i++){const v=slot(a[i]);if(v?.text&&/^(effect\.harpoon\.reelin|charpoon_reelin|harpoon_reelin|harpoon_retract_addon_0[1-7])$/i.test(v.text)&&due('reelin:'+v.text,160)){emit({type:'weapon_signal_candidate',name:'harpoon_reelin_candidate',effect:v.text,target:slot(a[2]),caller_rva:rva(this.returnAddress)});break;}}}}));emit({type:'hook_status',name:'Named reelin effect candidate',status:'attached'});
}catch(e){emit({type:'hook_status',name:'Named reelin effect candidate',status:'unavailable',error:String(e)});}
// Independent typed ThunderStick ammo flag, observed as a candidate only.
try {const flag=binding({off:0x20ba230,record:0x17aea10,hash:0x1dd894c2});
 hooks.push(Interceptor.attach(flag,{onEnter(a){if(!enabled||paused)return;try{
  const v=slot(a[3]);if(!v||v.tag!==0x10000||![0,1].includes(v.value))return;
  if(!due('thunderstick-flag:'+v.value,100))return;
  emit({type:'weapon_selection_candidate',name:'StateContainerDataHarpoonSetUseThunderStickAmmo',mode:v.value?'thunderstick':'harpoon',evidence:'typed ammo flag candidate',target:slot(a[2]),caller_rva:rva(this.returnAddress)});
 }catch(_){}}}));emit({type:'hook_status',name:'Thunderstick ammo flag',status:'attached'});
}catch(e){emit({type:'hook_status',name:'Thunderstick ammo flag',status:'unavailable',error:String(e)});}
// Graph outputs and direct combat/vehicle IDs.
tryHook(0x20e5080,'FireGraphOutput',{onEnter(a){if(!enabled||paused||rva(this.returnAddress)!=='0x2fb7596')return;const x=slot(a[3]);if(!x?.text&&due('graph_binary_shadow',250))emit({type:'decoder_audit',route:'Graph output unresolved',method:methodSlot(a[3]),target:targetSnapshot(a[2]),caller_rva:rva(this.returnAddress)});if(x&&x.text&&due('graph:'+x.text+':'+slot(a[2])?.raw,8))emit({type:'graph_output',name:x.text,object:slot(a[2]),...(/^OnCollision|^PlayCollisionEffect$/.test(x.text)&&ownedVehicle(slot(a[2]))&&due('legacyGraph:'+x.text,45)?{vehicle_match:true,vehicle:vehicleSig}:{}),player_match:!!(playerWrapper&&slot(a[2])?.raw===playerWrapper),caller_rva:rva(this.returnAddress),thread_id:this.threadId,...(/canteen|cantine|heal|drink|water|wall[_ .]?(finisher|kill)/i.test(x.text)?{raw_slots:[slot(a[4])]}:{})});}});
tryHook(0x217bda0,'Combat move ID',{onEnter(a){if(!enabled||paused||rva(this.returnAddress)!=='0x2fb7596')return;try{
  const x=a[2],y=a[3];if(x.readU32()!==0x30000||y.readU32()!==0x30000)return;const id=x.add(8).readFloat(),hits=y.add(8).readFloat();
  if(Number.isInteger(id)&&id>=0&&id<=255&&Number.isFinite(hits))emit({type:'combat_move',move_id:id,hit_count:hits,caller_rva:rva(this.returnAddress),thread_id:this.threadId});
}catch(_){}}});
tryHook(0x2122f00,'Vehicle telemetry ID',{onEnter(a){if(!enabled||paused||rva(this.returnAddress)!=='0x2fb754f')return;const x=slot(a[2]);if(x&&x.tag===0x30000&&Number.isInteger(x.value)&&x.value>=0&&x.value<=30)emit({type:'vehicle_telemetry',id:x.value,caller_rva:rva(this.returnAddress),thread_id:this.threadId});}});

// Weapon/Harpoon state candidates; these are contextual observations, not asserted actor ownership.
for(const [off,name,site] of [[0x20ba040,'harpoon_update','0x2fb7596'],[0x20ba180,'harpoon_clear','0x2fb754f'],[0x20ba310,'weapon_reload','0x2fb754f'],[0x20baa90,'state_active','0x2fb7596']])tryHook(off,name,{onEnter(a){
  this.keep=enabled&&!paused&&rva(this.returnAddress)===site&&due('weapon:'+name,25);
  if(this.keep){this.args=[targetSnapshot(a[2]),targetSnapshot(a[3]),targetSnapshot(a[4])];if(name==='state_active')for(const x of this.args)if(x?.descriptor)try{x.descriptor_rva=rva(ptr(x.descriptor[1]));}catch(_){}}
},onLeave(ret){if(this.keep)emit({type:'weapon_signal_candidate',name,args:this.args,result:slot(ret),caller_rva:site,thread_id:this.threadId});}});

// Camera shake and parry indicators provide useful independent event timestamps.
tryHook(0x20a5920,'Camera shake candidate',{onEnter(a){if(!enabled||paused||rva(this.returnAddress)!=='0x2fb75ea'||!due('camera_shake',25))return;emit({type:'camera_shake_candidate',args:[slot(a[2]),slot(a[3]),slot(this.context.rsp.add(40).readPointer())],caller_rva:rva(this.returnAddress),thread_id:this.threadId});}});
const lastIconSend={2:-Infinity,4:-Infinity};
tryHook(0x20bce30,'Parry icon progress',{onEnter(args){if(!enabled||paused||rva(this.returnAddress)!=='0x2fb75ea')return;try{
  const a=args[2],b=this.context.rsp.add(40).readPointer();if(a.readU32()!==0x30000||b.readU32()!==0x30000)return;const id=a.add(8).readFloat();if(id!==4&&id!==2)return;
  if(Date.now()-lastIconSend[id]<25)return;const progress=b.add(8).readFloat();
  if(id===4&&Number.isFinite(progress)&&progress>=0&&progress<=1){lastIconSend[id]=Date.now();emit({type:'parry_progress',remaining:progress,thread_id:this.threadId});}
  else if(id===2&&progress===-1){lastIconSend[id]=Date.now();emit({type:'unblockable_icon',remaining:progress,thread_id:this.threadId});}
}catch(_){}}});

// Small static binding-table probe for the two known event-registration APIs.
// This scans only the validated 128 KiB registration-table region, not process memory.
const registrationTargets=new Map([[913514137,'RegisterEventHandler'],[3591743614,'RegisterEventHandler1f']]);
const registrationHits=new Map();
for(let off=0x17a0000;off<0x17c0000;off+=16){
  const p=base.add(off);
  try{
    const name=registrationTargets.get(p.add(8).readU32());if(!name)continue;
    const target=p.readPointer(),site=rva(target),range=Process.findRangeByAddress(target);
    if(site&&range&&range.protection.includes('x')){if(!registrationHits.has(name))registrationHits.set(name,new Set());registrationHits.get(name).add(site);}
  }catch(_){ }
}
for(const name of registrationTargets.values()){
  const found=[...(registrationHits.get(name)||[])];
  if(found.length!==1||(name==='RegisterEventHandler1f'&&found[0]!=='0x213c410')){
    emit({type:'hook_status',name,status:'coverage_gap',reason:'Registration binding absent, ambiguous or inconsistent',matches:found});continue;
  }
  tryHook(parseInt(found[0],16),name,{onEnter(a){
    if(!enabled||paused)return;const event=slot(a[3]),handler=slot(a[4]);
    if(event&&event.text)emit({type:'event_registration',api:name,event_name:event.text,handler_name:handler?.text||null,object_candidate:slot(a[2]),caller_rva:rva(this.returnAddress),thread_id:this.threadId});
  }});
}

// Read-only native rumble tap. The known Mad Max output caller is 0x28d41ac;
// other game-origin call sites are retained as exploratory candidates.
const rumbleSeen=new Set(),rumbleLast=new Map();
let nativeSampling=false,sampled=null,poseTimer=null,eventTimer=null;
const tick64=new NativeFunction(Process.getModuleByName('kernel32.dll').getExportByName('GetTickCount64'),'uint64',[]);
try{
  const kernel=Process.getModuleByName('kernel32.dll');
  const state=Memory.alloc(32+48*4096),out=Memory.alloc(48*4096);
  const vt=base.add(cfg.types['CDefaultAnimationControl@NAnimationSystem'][0][0]);
  const alt=base.add(cfg.types.hkaDefaultAnimationControl[0][0]);
  state.add(8).writePointer(vt);state.add(16).writePointer(alt);
  const cm=new CModule(__NATIVE__,{state,try_lock:kernel.getExportByName('TryAcquireSRWLockExclusive'),release_lock:kernel.getExportByName('ReleaseSRWLockExclusive'),tick:kernel.getExportByName('GetTickCount64')});
  const drain=new NativeFunction(cm.drain,'uint',['pointer']);const targets=new Map();
  for(const v of [vt,alt])for(const [slot,expected] of [[3,0x2d66060],[5,0x2d66440],[6,0x2d66020]]){
    const fn=v.add(slot*8).readPointer();if(!fn.equals(base.add(expected))||!Process.findRangeByAddress(fn)?.protection.includes('x'))throw Error('Sampling virtual method differs from the Steam reference');
    targets.set(fn.toString(),slot===3?4:slot===5?1:2);
  }
  for(const [address,flag] of targets)hooks.push(Interceptor.attach(ptr(address),{onEnter:flag===4?cm.update:flag===1?cm.sample:cm.partial}));
  sampled={cm,state,out};
  poseTimer=setInterval(()=>{const n=drain(out);if(!n||paused)return;const rows=[];for(let i=0;i<n;i++){const r=out.add(i*48);rows.push([r.readPointer().toString(),r.add(8).readPointer().toString(),r.add(16).readU64().toNumber(),r.add(24).readU64().toNumber(),r.add(32).readFloat(),r.add(36).readFloat(),r.add(40).readU32(),r.add(44).readU32()]);}
    send({type:'pose',rows,full_table:state.add(28).readU32(),agent_ms:now(),utc_ms:Date.now()});},60);
  nativeSampling=true;
}catch(e){emit({type:'hook_note',name:'Native pose tap',message:'Unavailable; player control polling remains active. '+e});}

eventTimer=setInterval(flush,50);
rpc.exports={
  info(){return {path:game.path,base:base.toString(),pid:Process.id,sites:sites.length,bounds,pose:nativeSampling,tick:tick64().toNumber(),event_hooks:3,rumble_hooks:rumbleSeen.size};},
  pause(value){paused=value;},
  finish(){auditSummary();clearInterval(auditTimer);enabled=false;if(poseTimer)clearInterval(poseTimer);if(eventTimer)clearInterval(eventTimer);for(const h of hooks){try{h.detach();}catch(_){}}flush();return JSON.parse(JSON.stringify(stats));}
};
emit({type:'ready',event_channels:['Game event','Event registration','Graph output','Combat ID','Vehicle ID','Harpoon candidate','Camera shake','Parry'],native_rumble:false});flush();
