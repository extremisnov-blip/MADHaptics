"""HF-MDK Haptic Arbiter 2.5 — dedicated gameplay tuning build. Native vibration ON.
Direct X1nput-style USB/Bluetooth preferred; Bluetooth HID fallback. Combat origin proxy, protected silence, native passthrough through selected route.
Vehicle native/custom headroom mixing; independent intensity presets.
F12 toggles custom priority / native-only comparison. F1 combat, F8 traversal, Ctrl+C stops.
Testing: event/output log and 50 ms tuning samples; no recording or OBS connection.
Experimental: requires live validation of XInput import and callback, latency and output fidelity.
"""
from collections import Counter
import argparse, collections, datetime, json, math, pathlib, queue, time, threading, statistics
from native_origin import NativeOrigin
from intensity_settings import (load_settings, save_settings, settings_path, NATIVE_OPTIONS, CUSTOM_GAINS, COMBAT_GAINS, COMBAT_OPTIONS, FIFTH_OPTIONS, TELEGRAPH_OPTIONS, OPTIONS, scale_native, scale_custom, scale_vehicle, scale_combat, scale_telegraph, mad_active, cycle_setting)
from fifth_gear import FifthGearTexture, BurnoutRelease, burnout_levels
from calculated_drive import LiveRoad
from new_driving import shift_peak, DriveTexture, smooth as drive_smooth, BRAKE_GAIN, BOOST_HOLD, BOOST_FADE, GAINS, MAIN_GAIN, EVENT_GAIN, EVENT_MAIN_GAIN, GEAR_MAIN_GAIN, BURNOUT_MAIN_GAIN

JS = r'''
'use strict';
const game=Process.getModuleByName('MadMax.exe'),base=game.base;
if(game.size!==98074624)throw Error('Unexpected game image size');
const records=[[24826032,34233904,2187915155],[24827216,34375936,1373660434],[24832464,34316352,540689712],[24832496,34316672,1363318136],[24832560,34317072,3283330119],[24833072,34318992,4135795653],[24834768,34398208,2514015840],[24834800,34398384,837394743],[24834864,34398784,3064153057],[24837200,34328112,2168946225],[24837776,34492544,2708909699],[24850288,34855136,2094846113],[24850576,34855776,1727986622],[24850608,34856032,3767900875],[24850864,34873008,1029734043],[24850960,34874160,2654724412],[24851248,34875120,3564408478],[24851472,34876960,1110311220],[24851504,34877216,2992315636],[24851600,34857648,2975003610],[24851664,34858304,3402047676],[24851728,34859200,3439248686],[24852112,34861984,2218793350],[24852144,34862176,3306956793],[24852208,34862560,2802896270],[24852272,34862992,819593979],[24852464,34857856,4021857912],[24852720,34866256,1709646031],[24854544,34855552,137207966],[24854672,34879920,3056528875],[24855056,34880768,1576716551],[24855600,34884480,3447785662],[24857936,35110304,16342092],[24858032,34746112,1870138567],[24926464,37742736,1507682738],[24838576,34232608,2632710288]];for(const [r,c,h] of records){const p=base.add(r);if(!p.readPointer().equals(base.add(c))||p.add(8).readU32()!==h)throw Error("Binding mismatch: "+c.toString(16));}

const motionProbe=__MOTION_PROBE__, driftProbe=__DRIFT_PROBE__, driftFeedback=__DRIFT_FEEDBACK__, vehicleAudit=__VEHICLE_AUDIT__, effectProbe=__EFFECT_PROBE__;
const start=Date.now(), hooks=[], seen=new Set(), identity=new Map(), last=new Map();
let enabled=true, pending=[], driving=false, dropped=0, modeKnown=false, modeVoteAt=-Infinity, modeVoteCount=0;
function now(){return Date.now()-start;}
function rva(p){return p.compare(base)>=0&&p.compare(base.add(game.size))<0?p.sub(base).toString():null;}
function emit(o){if(pending.length>=1024){dropped++;return;}pending.push({ms:now(),...o});}
function flush(){if(dropped){pending.push({type:'dropped',count:dropped,ms:now()});dropped=0;}if(pending.length){send(pending);pending=[];}}
function hook(off,name,cb){try{const p=base.add(off),r=Process.findRangeByAddress(p);if(!r||!r.protection.includes('x'))throw Error('not executable');hooks.push(Interceptor.attach(p,cb));emit({type:'hook',name,rva:rva(p)});}catch(e){emit({type:'hook_error',name,error:String(e)});}}
function slot(p){try{const tag=p.readU32();if(p.add(4).readU32()!==0)return null;const v=p.add(8);if(tag===0x30000){const n=v.readFloat();return Number.isFinite(n)?{tag,value:n}:null;}if(tag===0x10000){const n=v.readU32();return n<=1?{tag,value:n}:null;}if(tag===0x70000)return {tag,raw:v.readPointer().toString()};if((tag>>>16)===4){const n=tag&65535;if(n>0&&n<=160){const text=v.readPointer().readUtf8String(n);if(text&&/^[\x20-\x7e]+$/.test(text))return {tag,text};}}return {tag,raw:v.readPointer().toString()};}catch(e){return null;}}
function objectSample(x){try{if(!x||x.tag!==0x70000||!x.raw)return null;const p=ptr(x.raw),r=Process.findRangeByAddress(p);if(!r||!r.protection.includes('r')||p.add(32).compare(r.base.add(r.size))>0)return null;const b=new Uint8Array(p.readByteArray(32));return Array.from(b,v=>v.toString(16).padStart(2,'0')).join('');}catch(e){return null;}}
function cppstr(p){try{const n=p.add(16).readU64().toNumber(),c=p.add(24).readU64().toNumber();if(n<1||n>160||c<n||c>1000000)return null;return(c<16?p:p.readPointer()).readUtf8String(n);}catch(e){return null;}}
function context(a,tid){return tid+':'+a[1].toString();}
function recent(k){const e=identity.get(k);return !!(e&&e.value===1&&now()-e.ms<250);}
function anyRecent(){for(const [k,v] of identity)if(v.value===1&&now()-v.ms<250)return true;return false;}
function due(k,period){const t=now();if(t-(last.get(k)??-Infinity)<period)return false;last.set(k,t);if(last.size>4096)last.clear();return true;}

const combatTargets=new Set(__COMBAT_EVENTS__);
let player=null,playerAt=-Infinity,car=null,carAt=-Infinity,candidate=null,votes=0,candidateAt=-Infinity,known=false;
function sig(x){try{if(!x||x.tag!==0x70000||x.raw==='0x0')return null;const p=ptr(x.raw),a=p.readU64().toString(16),b=p.add(8).readPointer();return a==='0'||b.isNull()?null:a+':'+b.toString();}catch(e){return null;}}
function obj(x){return x&&x.tag===0x70000&&x.raw!=='0x0'?x.raw:null;}
function owned(x){return !!(car&&now()-carAt<1000&&sig(x)===car);}
function setCar(next,source){if(next===car&&known)return;const bootstrap=!known;known=true;car=next;carAt=now();driving=!!car;identity.clear();last.clear();emit({type:'mode',driving,vehicle:car,bootstrap,name:source,reset:true});}
function vote(next){const t=now();if(next!==candidate||t-candidateAt>600){candidate=next;votes=0;}candidateAt=t;votes++;if(next===car&&known){carAt=t;return;}if(votes>=2)setCar(next,'player_getvehicle');}
for(const [off,n] of [[0x20fb590,'A'],[0x20fb650,'B'],[0x20fb710,'C']])hook(off,'event_'+n,{onEnter(a){if(!enabled)return;const s=cppstr(a[1]);if(!driving&&n==='A'&&combatTargets.has(s)&&(rva(this.returnAddress)==='0x20fcd4b'||s==='global.berserker_attack.initiated'))emit({type:'combat_event',name:s,tid:this.threadId,caller:rva(this.returnAddress)});if(s&&/cam\.activate\.player\.driving|cam\.deactivate\.player\.driving|onground\.camera\.coordinator\.activate|harpoon|checkpoint/i.test(s)&&due('event:'+s,100))emit({type:'event',name:s});}});
hook(0x20a5e30,'GetPlayer_identity',{onEnter(a){this.ok=enabled&&rva(this.returnAddress)==='0x2fb7527';},onLeave(ret){if(!this.ok)return;const p=sig(slot(ret));if(p){if(player&&p!==player){setCar(null,'player_changed');candidate=null;votes=0;}player=p;playerAt=now();}}});
hook(0x20c8900,'GetVehicle_identity',{onEnter(a){this.ok=enabled&&rva(this.returnAddress)==='0x2fb754f'&&player&&now()-playerAt<1000&&sig(slot(a[2]))===player;},onLeave(ret){if(!this.ok)return;const x=slot(ret);if(!x)return;const v=sig(x);if(v||x.tag===0)vote(v);}});
hook(0x21439b0,'GetVehicleDriver_identity',{onEnter(a){this.id=enabled&&rva(this.returnAddress)==='0x2fb754f'&&owned(slot(a[2]))?car:null;},onLeave(ret){if(!this.id||this.id!==car)return;const p=sig(slot(ret));if(due('driver',500))emit({type:'driver_candidate',vehicle:car,match:p===player,driver:p});}});
hook(0x213d8e0,'IsPlayerVehicle_identity',{onEnter(a){this.id=null;if(enabled&&rva(this.returnAddress)==='0x2fb754f'&&owned(slot(a[2]))){this.id=car;this.k=context(a,this.threadId);}},onLeave(ret){if(!this.id||this.id!==car)return;const x=slot(ret);if(x&&x.tag===0x10000){identity.set(this.k,{value:x.value,ms:now()});if(due('identity',500))emit({type:'identity_check',vehicle:car,value:x.value});}}});
hook(0x213f460,'StartEngine_candidate',{onEnter(a){if(enabled&&rva(this.returnAddress)==='0x2fb754f'&&owned(slot(a[2])))emit({type:'engine_start_candidate',vehicle:car});}});
for(const [off,name,tag,period] of [[0x21426f0,'rpm',0x30000,40],[0x213e380,'gear',0x30000,40],[0x2141eb0,'health',0x30000,40],[0x213f790,'boost',0x10000,40],[0x2140450,'contact_candidate',0x30000,50],[0x213f5e0,'load',0x30000,40],[0x213e2b0,'accelerator',0x30000,80],[0x213e540,'reverse_input',0x30000,80],[0x213e8c0,'handbrake',0x30000,80],[0x213f3a0,'engine_running',0x10000,120]])hook(off,name,{onEnter(a){this.id=null;if(!enabled||rva(this.returnAddress)!=='0x2fb754f')return;const x=slot(a[2]);if(!owned(x)||!due(name,period))return;this.id=car;},onLeave(ret){if(!this.id||this.id!==car)return;const x=slot(ret);if(x&&x.tag===tag)emit({type:'state',name,value:x.value,context:this.id,vehicle:this.id});}});
for(const [off,name] of [[0x213da80,'properties'],[0x2143d00,'chassis'],[0x213dc60,'local_velocity'],[0x2142e20,'vehicle_identifier'],[0x2142f20,'model'],[0x2142330,'top_speed'],[0x2144b80,'material']])hook(off,name+'_candidate',{onEnter(a){this.id=null;if(enabled&&rva(this.returnAddress)==='0x2fb754f'&&owned(slot(a[2]))&&due(name,200))this.id=car;},onLeave(ret){if(!this.id||this.id!==car)return;const x=slot(ret);emit({type:'vehicle_candidate',name,vehicle:this.id,value:x,object_candidate:sig(x)});}});
hook(0x2122f00,'VehicleTelemetry_candidate',{onEnter(a){if(!enabled||rva(this.returnAddress)!=='0x2fb754f')return;const x=slot(a[2]);if(x&&x.tag===0x30000&&Number.isInteger(x.value)&&x.value>=0&&x.value<=30)emit({type:'vehicle_telemetry',id:x.value,eligible:false});}});
const graphNames=new Set(['OnCollisionImpact','OnCollisionImpactUnderside','OnCollisionSlide','OnCollisionRoll','OnDamageTaken','PlayCollisionEffect','ShiftGear','OffThrottle']);
hook(0x20e5080,'FireGraphOutput_candidate',{onEnter(a){if(!enabled||rva(this.returnAddress)!=='0x2fb7596')return;const x=slot(a[3]),matched=owned(slot(a[2]));if(x&&graphNames.has(x.text)&&due('graph:'+x.text+':'+matched,45))emit({type:'graph',name:x.text,eligible:matched,player_context:matched,vehicle:car,object_candidate:sig(slot(a[2]))});}});
// Weapon and effect signals are observation only; do not attribute generic NPC activity to player.
if(effectProbe){for(const [off,name,site] of [[0x20ba040,'harpoon_update','0x2fb7596'],[0x20ba180,'harpoon_clear','0x2fb754f'],[0x20ba310,'weapon_reload','0x2fb754f'],[0x20baa90,'state_active','0x2fb7596']])hook(off,name,{onEnter(a){this.ok=enabled&&driving&&rva(this.returnAddress)===site&&due(name,100);if(this.ok){this.arg=sig(slot(a[2]));this.second=site==='0x2fb7596'?slot(a[3]):null;this.second_identity=sig(this.second);}},onLeave(ret){if(this.ok)emit({type:'weapon_candidate',name,object_candidate:this.arg,second:this.second,second_identity:this.second_identity,value:slot(ret),vehicle:car});}});}

if(motionProbe){
 const motion=new Map();
 hook(0x213db60,'GetVelocity_motion_candidate',{onEnter(a){this.id=null;if(enabled&&rva(this.returnAddress)==='0x2fb754f'&&owned(slot(a[2]))&&due('velocity',45))this.id=car;},onLeave(ret){if(!this.id||this.id!==car)return;const x=slot(ret),id=sig(x);if(id)motion.set(this.threadId,{id,vehicle:this.id,ms:now()});}});
 hook(0x23fe890,'VectorLength_motion_candidate',{onEnter(a){this.match=null;if(!enabled||!driving||rva(this.returnAddress)!=='0x2fb754f')return;const m=motion.get(this.threadId);if(!m||m.vehicle!==car||now()-m.ms>15)return;if(sig(slot(a[2]))===m.id){this.match=m;motion.delete(this.threadId);}},onLeave(ret){if(!this.match||this.match.vehicle!==car)return;const x=slot(ret);if(x&&x.tag===0x30000&&x.value>=0&&x.value<300)emit({type:'motion_speed_candidate',value:x.value,context:car,vehicle:car,source:'matched_velocity_vector_length'});}});
}
// Read-only effect lifecycle probe: candidate bindings, not a verified screen-crack trigger.
if(effectProbe){
 hook(0x20a5920,'camera.Shake_candidate',{onEnter(a){if(enabled&&rva(this.returnAddress)==='0x2fb75ea'&&due('camera_shake',40))emit({type:'camera_shake_candidate',args:[slot(a[2]),slot(a[3]),slot(this.context.rsp.add(40).readPointer())],vehicle:car});}});
 for(const [off,n,site] of [[0x20ce000,'play','0x2fb754f'],[0x20ce0b0,'stop','0x2fb754f'],[0x20ce240,'parameter','0x2fb75ea']])hook(off,'Spawner_'+n+'_candidate',{onEnter(a){if(!enabled||!driving||rva(this.returnAddress)!==site)return;const o=obj(slot(a[2]));if(!o||!due('spawner:'+n+':'+o,100))return;const p=n==='parameter'?slot(a[3]):null,v=n==='parameter'?slot(a[4]):null;emit({type:'effect_candidate',action:n,object_candidate:o,parameter:p?.text??null,value:v?.value??null,context:context(a,this.threadId),player_context:recent(context(a,this.threadId))});}});
}
const arbitrate=__ARBITER__;
let arbTarget=null,arbCallback=null,arbOriginal=null,arbTimer=null,arbLive=false,arbFault=null;
let hostBeat=Date.now(),lastNativeAt=-Infinity,nativeL=0,nativeR=0,nativeCount=0,lastReport=0;
function nativeReport(kind){send([{type:kind,left:nativeL,right:nativeR,count:nativeCount,age_ms:Number.isFinite(lastNativeAt)?Math.max(0,Date.now()-lastNativeAt):null,live:arbLive,fault:arbFault,ms:now()}]);lastReport=Date.now();}
function arbFail(reason){if(!arbLive)return;arbFault=reason;arbLive=false;nativeReport('arbiter_status');}
function watchHost(){if(arbLive&&Date.now()-hostBeat>600)arbFail('host heartbeat timeout');}
let captureEnabled=false;
function listenCapture(){recv("capture-state",msg=>{captureEnabled=!!msg.enabled;listenCapture();});}listenCapture();
function listenBeat(){recv('arbiter-heartbeat',()=>{hostBeat=Date.now();listenBeat();});}
function installArbiter(){
 const call=base.add(0x28d41a7),thunk=base.add(0x2fb4e40),iat=base.add(0x32c33a8);
 if(call.readU8()!==0xe8||!call.add(5).add(call.add(1).readS32()).equals(thunk))throw Error('XInput caller fingerprint mismatch');
 if(thunk.readU8()!==0xff||thunk.add(1).readU8()!==0x25||!thunk.add(6).add(thunk.add(2).readS32()).equals(iat))throw Error('XInput thunk fingerprint mismatch');
 const target=iat.readPointer();let module=null;
 for(const m of Process.enumerateModules()){if(!/^xinput.*\.dll$/i.test(m.name))continue;const f=m.findExportByName('XInputSetState');if(f&&f.equals(target)){module=m.name;break;}}
 if(!module)throw Error('Live XInput IAT target not a verified export');
 const range=Process.findRangeByAddress(target);if(!range||!range.protection.includes('x'))throw Error('Invalid XInput export');
 arbOriginal=new NativeFunction(target,'uint32',['uint32','pointer']);
 arbCallback=new NativeCallback(function(index,report){
   watchHost();
   if(index!==0||!arbLive||!enabled)return arbOriginal(index,report);
   if(report.isNull()){arbFail('null vibration pointer');return arbOriginal(index,report);}
   try{
     const l=report.readU16(),r=report.add(2).readU16(),changed=l!==nativeL||r!==nativeR||nativeCount===0;
     nativeL=l;nativeR=r;lastNativeAt=Date.now();nativeCount++;
     if(changed){flush();nativeReport('native_request');}
     return 0; // ERROR_SUCCESS: accepted by the arbiter; only the host writes to the selected controller route.
   }catch(e){arbFail('capture failed: '+String(e));return arbOriginal(index,report);}
 },'uint32',['uint32','pointer']);
 Interceptor.replace(target,arbCallback);Interceptor.flush();arbTarget=target;arbLive=true;hostBeat=Date.now();listenBeat();
 arbTimer=setInterval(()=>{watchHost();if(Date.now()-lastReport>=90)nativeReport('arbiter_status');},50);
 emit({type:'arbiter_installed',module,caller:'0x28d41ac',target:target.toString()});
}
function stopArbiter(){arbLive=false;if(arbTimer!==null)clearInterval(arbTimer);if(arbTarget){Interceptor.revert(arbTarget);Interceptor.flush();arbTarget=null;}}
if(!arbitrate){
for(const m of Process.enumerateModules()){if(!/^xinput.*\.dll$/i.test(m.name))continue;try{const p=m.findExportByName('XInputSetState');if(!p||seen.has(p.toString()))continue;seen.add(p.toString());let prev='';hooks.push(Interceptor.attach(p,{onEnter(a){if(!enabled||rva(this.returnAddress)!=='0x28d41ac'||a[0].toUInt32()!==0)return;try{const l=a[1].readU16(),r=a[1].add(2).readU16(),k=l+':'+r;if(k!==prev){prev=k;emit({type:'native',left:l,right:r});}}catch(e){}}}));}catch(e){}}
}
// Input is used only for the deliberate stationary-rev experiment, never RPM.
for(const m of Process.enumerateModules()){if(!/^xinput.*\.dll$/i.test(m.name))continue;try{const p=m.findExportByName('XInputGetState');if(!p||seen.has(p.toString()))continue;seen.add(p.toString());hooks.push(Interceptor.attach(p,{onEnter(a){this.vehicleInput=driving;this.keep=enabled&&(driving||captureEnabled)&&a[0].toUInt32()===0&&!!rva(this.returnAddress)&&due(this.vehicleInput?'input':'capture_input',35);if(this.keep)this.out=a[1];},onLeave(ret){if(!this.keep||!enabled||ret.toUInt32()!==0)return;try{emit({type:this.vehicleInput?'input':'capture_input',lt:this.out.add(6).readU8(),rt:this.out.add(7).readU8(),steer:this.out.add(8).readS16()/32768});}catch(e){}}}));emit({type:'hook',name:'controller_input',module:m.name});}catch(e){emit({type:'hook_error',name:'controller_input',error:String(e)});}}
const lastIconSend = {2:-Infinity,4:-Infinity};
try {
 const icon=base.add(0x20bce30), rr=Process.findRangeByAddress(icon);
 if(!rr||!rr.protection.includes('x'))throw Error('icon function not executable');
 hooks.push(Interceptor.attach(icon,{onEnter(args){
  if(!enabled||driving||rva(this.returnAddress)!=='0x2fb75ea')return;
  const now=Date.now();
  try {
   const a=args[2], b=this.context.rsp.add(40).readPointer();
   if(a.readU32()!==0x30000||b.readU32()!==0x30000)return;
   const id=a.add(8).readFloat();
   if(id!==4&&id!==2)return;
   if(now-lastIconSend[id]<25)return;
   const progress=b.add(8).readFloat();
   if(id===4){
    if(!Number.isFinite(progress)||progress<0||progress>1)return;
    lastIconSend[id]=now;emit({type:'parry_progress',remaining:progress});
   }else{
    // show_parry_icon sets IconData=-1 for an unblockable warning.
    if(progress!==-1)return;
    lastIconSend[id]=now;emit({type:'unblockable_icon',icon:2,remaining:progress});
   }
  }catch(e){}
 }}));emit({type:'parry_hook',rva:rva(icon),status:'installed'});
}catch(e){emit({type:'parry_hook_error',error:String(e)});}
// Direct move telemetry: validated 2-argument caller and float slots.
// No throttling of move notifications. Read only the two observed values.
const combat=base.add(0x217bda0), combatRange=Process.findRangeByAddress(combat);
if(!combatRange||!combatRange.protection.includes('x'))throw Error('Combat telemetry address is not executable');
hooks.push(Interceptor.attach(combat,{onEnter(args){
 if(!enabled||driving||rva(this.returnAddress)!=='0x2fb7596')return;
 try{
  const a=args[2], b=args[3];
  if(a.readU32()!==0x30000||b.readU32()!==0x30000)return;
  const id=a.add(8).readFloat(), hitCount=b.add(8).readFloat();
  if(!Number.isInteger(id)||id<0||id>255||!Number.isFinite(hitCount))return;
  emit({type:'combat_move',move_id:id,hit_count:hitCount,tid:this.threadId});
 }catch(e){}
}}));emit({type:'combat_hook',rva:rva(combat),status:'installed'});


if(arbitrate)installArbiter();
const timer=setInterval(()=>{if(car&&now()-carAt>1000){setCar(null,'occupancy_timeout');candidate=null;votes=0;}flush();},arbitrate?8:16);rpc.exports={armoccupied(){emit({type:'occupancy_status',player,car,age:now()-carAt});flush();return !!car;},finish(){enabled=false;clearInterval(timer);stopArbiter();for(const h of hooks)h.detach();flush();}};emit({type:'ready'});flush();
'''

# Each profile: label, priority, sequence of (ms, LT, RT, L, R).
# L is the low-frequency main motor, R the high-frequency main motor.
PROFILES = {
    # Ordinary hit classes use only the main motors. Critical is exceptional.
    'ply.camera.shake.light': ('light', 3, [(45,0,0,12,68),(95,0,0,54,10),(40,0,0,16,0)]),
    'ply.camera.shake.medium': ('medium', 4, [(65,0,0,55,95),(175,0,0,95,45),(80,0,0,48,15)]),
    'ply.camera.shake.heavy': ('heavy', 5, [(110,0,0,95,25),(190,0,0,85,0),(140,0,0,55,0),(60,0,0,20,0)]),
    'ply.camera.shake.critical': ('critical', 9, [(85,100,100,100,100),(45,0,0,0,0),(180,95,100,100,75),(170,40,50,80,30),(100,0,0,35,0)]),
    'ply.counter.ready': ('counter_ready', 11, [(300,100,100,0,0)]),
    'ply.limb_breaking_counter.ready': ('limb_ready', 8, [(225,100,100,0,0)]),
    'ply.counter.executed': ('counter_hit', 10, [(55,0,0,20,90),(35,0,0,0,0),(90,0,0,95,28),(65,0,0,35,0)]),
}
# Do not let fury gain or dramatic-start cues add triggers to ordinary hits.
LOG_ONLY = ('ply.camera.combat.dramatic.start','fury_gain_1','fury_gain_2','fury_gain_3','global.berserker_attack.initiated')
# Script-defined IDs; 0, 25 and 26 are not yet verified in our live samples.
# Existing approved vibration envelopes are intentionally unchanged.
MOVE_MAP = {
    0: ('light_strike', 'ply.camera.shake.light'),
    1: ('heavy_strike', 'ply.camera.shake.heavy'),
    4: ('chain_1', 'ply.camera.shake.light'),
    5: ('chain_2', 'ply.camera.shake.light'),
    6: ('chain_3', 'ply.camera.shake.light'),
    7: ('chain_4', 'ply.camera.shake.light'),
    8: ('chain_5', 'ply.camera.shake.medium'),
    25: ('ground_strike_experimental', 'ply.camera.shake.heavy'),
    26: ('ground_finisher_experimental', 'ply.camera.shake.critical'),
}
CAMERA_EVENTS = frozenset(k for k in PROFILES if k.startswith('ply.camera.shake.'))
REFRESH = .012
MAX_QUEUE_AGE = .120
def combat_packet(lt, rt, left, right, units):
    # Same Bluetooth HID report as the verified four-motor hardware test.
    if not all(isinstance(v,int) and 0 <= v <= 100 for v in (lt,rt,left,right)) or not (0 <= units <= 6):
        raise ValueError('Invalid motor report')
    return bytes([3,15,lt,rt,left,right,units,0,0])


class Pulse:
    def __init__(self):
        self.active = None
        self.start = 0.0
        self.until = 0.0
        self.next_write = 0.0
        self.last_segment = -1

    def offer(self, name, received, now):
        profile = PROFILES[name]
        duration = sum(seg[0] for seg in profile[2]) / 1000
        if now - received > MAX_QUEUE_AGE or now >= received + duration:
            return 'stale'
        if self.active and now < self.until and self.active[1] > profile[1]:
            return 'lower_priority'
        # Repeated ready notifications must not endlessly restart the cue.
        if self.active and now < self.until and self.active[0] == profile[0] and profile[0] in ('counter_ready','limb_ready'):
            return 'duplicate_cue'
        self.active, self.start, self.until = profile, now, now + duration
        self.next_write, self.last_segment = 0.0, -1
        return 'start'

    def tick(self, now, write):
        if not self.active:
            return None
        if now >= self.until:
            label = self.active[0]
            self.active = None
            write(0,0,0,0,0)
            return label
        elapsed = (now-self.start)*1000
        edge = 0
        for idx, (ms,lt,rt,left,right) in enumerate(self.active[2]):
            edge += ms
            if elapsed < edge:
                if idx != self.last_segment or now >= self.next_write:
                    # Short self-expiring packets, refreshed only while active.
                    units = max(1,min(4,int((edge-elapsed)/10+.999))) if any((lt,rt,left,right)) else 0
                    write(lt,rt,left,right,units)
                    self.next_write = now + REFRESH
                    self.last_segment = idx
                break
        return None


class Telegraph:
    # A countdown refresh is not a new cue. No extrapolation of game progress.
    TTL=.100
    FINAL=.30
    ATTACK=.055
    FINAL_RISE=.065
    def __init__(self):
        self.last=-math.inf;self.red_last=-math.inf;self.block_until=-math.inf
        self.remaining=None;self.phase='idle';self.changed=0.;self.from_value=0.;self.target=0.;self.rise=self.ATTACK
        self.decision='idle'
    def active(self,now):
        return self.phase in ('initial','final') and 0<=now-self.last<self.TTL and now>=self.block_until
    def _sample(self,now):
        x=clamp((now-self.changed)/self.rise,0,1);x=x*x*(3-2*x)
        return self.from_value+(self.target-self.from_value)*x
    def expire(self,now):
        if self.phase in ('initial','final') and now-self.last>=self.TTL:
            self.phase='ended';self.target=0.;self.decision='parry_end_timeout';return True
        return False
    def update(self,remaining,received,now):
        if not 0<=remaining<=1 or now-received>=self.TTL or received<self.last:
            self.decision='stale';return False
        gap=received-self.last>=self.TTL
        reset=self.remaining is not None and remaining>=.85 and remaining-self.remaining>=.35
        self.last=received;self.remaining=remaining
        if received<self.block_until:
            self.decision='parry_blocked';return False
        if remaining==0:
            self.decision='parry_end_zero' if self.phase in ('initial','final') else 'parry_zero_refresh'
            self.phase='ended';self.target=0.;return True
        if gap or reset or self.phase=='idle':
            self.phase='initial';self.changed=now;self.from_value=0.;self.target=40.;self.rise=self.ATTACK
            self.decision='parry_restart_proxy' if reset and not gap else 'parry_start'
        elif self.phase=='ended':
            self.decision='parry_ended_refresh';return True
        else:self.decision='parry_refresh'
        if remaining<=self.FINAL and self.phase=='initial':
            self.from_value=self._sample(now);self.target=80.;self.changed=now;self.rise=self.FINAL_RISE
            self.phase='final';self.decision='parry_final'
        return True
    def update_red(self,received,now):
        if now-received>=self.TTL or received<self.red_last:return False
        self.red_last=received;return True
    def red_active(self,now):return 0<=now-self.red_last<self.TTL
    def cancel(self,now):
        self.phase='ended';self.target=0.;self.block_until=now+.200
    def value(self,now):return round(self._sample(now)) if self.active(now) else 0

def combat_frame(raw,label,peak,cue,red,combat_intensity,telegraph_intensity):
    lt,rt,left,right=scale_combat(raw,combat_intensity,label,peak)
    cue=scale_telegraph(cue,telegraph_intensity)
    if label in ('counter_ready','limb_ready','counter_hit','critical'):cue=0
    if cue:lt=max(lt,cue);rt=max(rt,cue)
    if red:
        level=scale_telegraph(100,telegraph_intensity)
        lt,rt=max(lt,level),max(rt,level)
    return (lt,rt,left,right)

class Mixer:
    def __init__(self):
        self.base = (0,0,0,0,0)
        self.last = (0,0,0,0,0)
        self.next_write = 0.0
        self.last_base = self.base
        self.replay=(self.base[:4],None,0,0,False)
    def set_base(self,*args): self.base = args
    def tick(self,now,telegraph,pulse,write,combat_intensity="default",telegraph_intensity="high"):
        label=pulse.active[0] if pulse.active else None
        peak=max((max(seg[1:]) for seg in pulse.active[2]),default=0) if pulse.active else 0
        inputs=(self.base[:4],label,peak,telegraph.value(now),telegraph.red_active(now))
        levels=combat_frame(*inputs,combat_intensity,telegraph_intensity)
        output=(*levels,5 if any(levels) else 0)
        active=any(levels)
        settings=(combat_intensity,telegraph_intensity)
        urgent=self.base!=self.last_base or active!=any(self.last[:4]) or getattr(self,'last_settings',None)!=settings
        self.last_settings=settings
        if (urgent and output!=self.last) or (active and now>=self.next_write):
            write(*output);self.last=output;self.next_write=now+REFRESH;self.replay=inputs
        elif output==self.last:
            # Preserve inputs even when the current setting masks a cue (e.g. Off).
            self.replay=inputs
        self.last_base=self.base


def combat_self_test():
    p=Pulse(); out=[]
    def write(*args): out.append(combat_packet(*args))
    for name,(label,priority,segments) in PROFILES.items():
        assert all(ms>0 for ms,*_ in segments)
        for ms,lt,rt,left,right in segments: combat_packet(lt,rt,left,right,4)
        if label in ('light','medium','heavy','counter_hit'):
            assert all(seg[1]==seg[2]==0 for seg in segments)
            assert any(seg[3] or seg[4] for seg in segments)
        elif label in ('counter_ready','limb_ready'):
            assert all(seg[3]==seg[4]==0 for seg in segments)
            assert any(seg[1] or seg[2] for seg in segments)
        elif label=='critical':
            assert all(any(seg[i]>0 for seg in segments) for i in range(1,5))
    assert not set(LOG_ONLY).intersection(PROFILES)
    assert '0x20bce30' in JS and 'icon_sample' not in JS
    assert PROFILES['ply.camera.shake.light'][2] == [(45,0,0,12,68),(95,0,0,54,10),(40,0,0,16,0)]
    assert max(seg[4] for seg in PROFILES['ply.camera.shake.medium'][2]) > max(seg[4] for seg in PROFILES['ply.camera.shake.light'][2])
    assert sum(seg[0] for seg in PROFILES['ply.camera.shake.critical'][2]) == 580
    assert p.offer('ply.camera.shake.light',1,1)=='start'
    p.tick(1,write); assert out[-1][2:6]==bytes([0,0,12,68])
    assert p.offer('ply.camera.shake.heavy',1.02,1.02)=='start'
    p.tick(1.02,write); assert out[-1][2:6]==bytes([0,0,95,25])
    assert p.offer('ply.counter.executed',1.16,1.16)=='start'
    assert p.offer('ply.camera.shake.light',1.163,1.163)=='lower_priority'
    p.tick(1.164,write); assert out[-1][2:6]==bytes([0,0,20,90])
    assert p.tick(1.42,write)=='counter_hit'
    assert out[-1]==combat_packet(0,0,0,0,0)
    assert p.offer('ply.camera.shake.light',3,3.2)=='stale'
    assert p.offer('ply.counter.ready',4,4)=='start'
    p.tick(4,write); assert out[-1][2:6]==bytes([100,100,0,0])
    assert p.offer('ply.counter.ready',4.02,4.02)=='duplicate_cue'
    assert p.offer('ply.camera.shake.heavy',4.03,4.03)=='lower_priority'
    assert p.offer('ply.counter.executed',4.1,4.1)=='lower_priority'
    p.tick(4.1,write); assert out[-1][2:6]==bytes([100,100,0,0])
    p.tick(4.5,write); assert out[-1]==combat_packet(0,0,0,0,0)
    assert p.offer('ply.camera.shake.critical',5,5)=='start'
    p.tick(5,write); assert out[-1][2:6]==bytes([100,100,100,100])
    t=Telegraph();m=Mixer();p=Pulse();out.clear()
    assert t.update(1,10,10) and t.value(10)==0
    assert t.update(.9,10.025,10.025) and t.decision=='parry_refresh'
    assert t.value(10.055)==40
    assert t.update(.3,10.07,10.07) and t.decision=='parry_final'
    assert t.update(.2,10.10,10.10) and t.decision=='parry_refresh'
    assert t.value(10.135)==80
    m.tick(10.135,t,p,write);assert out[-1]==combat_packet(80,80,0,0,5)
    assert t.update(0,10.15,10.15) and t.value(10.15)==0
    m.tick(10.15,t,p,write);assert out[-1]==combat_packet(0,0,0,0,0)
    assert t.update(0,10.18,10.18) and t.value(10.18)==0
    assert t.update(.98,11,11) and t.value(11)==0
    assert t.update(.8,11.03,11.03);assert t.value(11.06)==40
    assert t.value(11.14)==0
    t.cancel(11.15);assert not t.update(.1,11.16,11.16)
    assert not t.update(.2,12,12.2)
    assert [sum(seg[0] for seg in PROFILES['ply.camera.shake.'+name][2]) for name in ('light','medium','heavy','critical')] == [180,320,500,580]
    # Red icon: flat intensity, independent of normal countdown and impact pulses.
    t=Telegraph();m=Mixer();p=Pulse();out.clear()
    assert t.update_red(30,30)
    m.tick(30,t,p,write);assert out[-1]==combat_packet(100,100,0,0,5)
    assert t.update(.5,30.025,30.025)
    assert t.update_red(30.05,30.05)
    p.offer('ply.camera.shake.light',30.05,30.05)
    p.tick(30.05,m.set_base);m.tick(30.05,t,p,write)
    assert out[-1]==combat_packet(100,100,12,68,5)
    p.offer('ply.counter.ready',30.06,30.06);t.cancel(30.06)
    p.tick(30.06,m.set_base);m.tick(30.065,t,p,write)
    assert out[-1]==combat_packet(100,100,0,0,5)
    assert not t.red_active(30.151)
    p.tick(30.37,m.set_base);m.tick(30.37,t,p,write)
    assert out[-1]==combat_packet(0,0,0,0,0)
    assert not t.update_red(30,31)
    assert MOVE_MAP[1][1]=='ply.camera.shake.heavy'
    assert MOVE_MAP[8][1]=='ply.camera.shake.medium'
    assert all(MOVE_MAP[k][1] in CAMERA_EVENTS for k in MOVE_MAP)
    assert 19 not in MOVE_MAP and 21 not in MOVE_MAP
    assert '0x217bda0' in JS and "0x2fb7596" in JS
    p=Pulse(); out.clear()
    assert p.offer(MOVE_MAP[1][1],40,40)=='start'
    p.tick(40,write); assert out[-1]==combat_packet(0,0,95,25,4)
    print('Self-test passed: original envelopes, direct move mapping, staged counter cue, priority and expiry.')



# (duration milliseconds, LT, RT, left main, right main)
SMALL_LANDING=[(65,0,0,55,95),(185,0,0,95,45),(120,0,0,62,22),(110,0,0,24,5)] # 480ms, extended decay
MIN_AIR_TIME=.22 # confirmed airborne time, excludes most brief wheel unloads
GEAR=[(85,0,0,32,24),(135,0,0,19,11)]
WAKE=[(110,0,0,16,28),(150,0,10,38,18),(220,0,14,32,8),(220,0,7,16,3),(120,0,0,6,0)]
# Automatic entry rev: additional main-motor layer, not a second ignition cue.
ENTRY_ROAR=[(100,0,0,18,12),(250,0,0,48,32),(300,0,0,62,45),(350,0,0,48,28),(350,0,0,30,12),(300,0,0,12,3),(100,0,0,7,2),(100,0,0,3,1),(75,0,0,1,0)]
VISUAL_IMPACT=[(100,0,0,72,60),(175,0,0,57,44),(225,0,0,39,26),(225,0,0,22,12),(175,0,0,8,3)]
ENTRY_ROAR_WINDOW=6.5
ENTRY_ROAR_FALLBACK=2.85 # timer proxy only, +350 ms
DAMAGE_MIN=.001
BRAKE=[(100,0,0,35,18),(150,0,0,24,8),(100,0,0,10,0)]
BOOST=[(800,0,0,100,100),(600,0,0,0,0)]
BODY_CONTACT=[(95,0,0,48,40),(150,0,0,29,16),(120,0,0,12,4)]
ROLL_CONTACT=[(125,0,0,42,24),(150,0,0,20,10)]
LOW_GEAR_RPM_GRACE=1.45
BURNOUT_MAIN_PERIOD=.40
BURNOUT_MAIN_PEAK=.31
HARPOON={
 'launch':[(75,0,0,28,8),(160,0,0,24,4),(260,0,0,15,0),(260,0,0,6,0)], # provisional native-inspired, not identified original
 'attach':[(25,100,65,100,100),(25,0,0,100,100),(50,100,100,100,100),(25,0,0,65,65),(25,100,100,35,65),(25,0,0,100,100)],
 'retract':[(25,65,65,0,0),(50,35,35,0,0),(25,0,0,0,0),(25,35,35,0,0),(25,0,0,0,0),(25,35,35,0,0),(25,0,0,0,0),(25,35,0,0,0),(25,0,35,0,0),(25,35,0,0,0),(25,0,35,0,0),(25,35,0,0,0),(50,0,0,0,0),(25,0,35,0,0),(25,35,0,0,0),(25,0,0,0,0),(25,35,0,0,0),(25,0,35,0,0),(25,0,0,0,0),(25,35,0,0,0),(100,0,0,0,0)],
 'detach':[(75,30,30,40,12),(75,10,10,12,0)]}

def packet(levels):
    assert len(levels)==4 and all(type(v)==int and 0<=v<=100 for v in levels)
    return bytes([3,15,*levels,6 if any(levels) else 0,0,0])

def clamp(x,a=0,b=100):return max(a,min(b,x))

def segment(seq,age):
    for ms,*levels in seq:
        if age<ms/1000:return levels
        age-=ms/1000
    return None

def combine(*values):return tuple(round(clamp(max(v))) for v in zip(*values))

def overlay(base,*layers):
    # Bounded additive mixing: each layer consumes remaining headroom.
    out=tuple(base)
    for layer in layers:
        out=tuple(round(clamp(b+(100-b)*a/100)) for b,a in zip(out,layer))
    return out

def landing_profile(loss):
    # Keep 1.8s overall duration and the original trigger envelope; extend the main-motor plateau.
    tail=clamp(.75+loss*1.5,.75,1)
    triggers=((0,.70),(50,1.),(350,1.),(550,.82*tail),(900,.52*tail),(1350,.22*tail),(1800,0.))
    mains=((0,1.),(625,1.),(825,.82*tail),(1100,.52*tail),(1450,.22*tail),(1800,0.))
    def gain(knots,t):
        for (a,x),(b,y) in zip(knots,knots[1:]):
            if a<=t<b:return round(clamp(100*(x+(y-x)*(t-a)/(b-a))))
        return 0
    return [(25,gain(triggers,t),gain(triggers,t),gain(mains,t),gain(mains,t)) for t in range(0,1800,25)]

def damage_profile(loss):
    # Health values are normalized. Small losses produce short cues; major loss sustains both mains.
    strength=clamp((loss-.001)/.249,0,1)**.55
    peak=round(24+76*strength); right=round(peak*(.72+.28*strength))
    hold=round((75+575*strength)/25)*25
    duration=round((450+1750*strength)/25)*25
    seq=[]
    for t in range(0,duration,25):
        g=1 if t<hold else max(0,1-(t-hold)/(duration-hold))**1.35
        seq.append((25,0,0,round(peak*g),round(right*g)))
    return seq

class Vehicle:
    def __init__(self,experimental=False,speed_feedback=False,drift_feedback=False):
        self.strong_ramming=False
        self.boost_haptics=True
        self.ram_levels=(0,0,0,0)
        self.live_mode=False;self.calculated=False;self.new_driving=False;self.drive_strength="default";self.drive_cruise=False;self.drive_turbulence=True;self.drive_strong_climb=False;self.fifth_gear_intensity="default";self.experimental=experimental; self.speed_feedback=speed_feedback;self.drift_feedback=drift_feedback; self.driving=False;self.traversal=True;self.last_wake=-math.inf;self.reset()
    def reset(self):
        self.live=LiveRoad();self.last_confirmed_forward_gear=None;self.protected_impacts=(0,0,0,0);self.entry_release_at=None;self.drive_texture=DriveTexture();self.fifth_texture=FifthGearTexture();self.fourth_texture=FifthGearTexture(4);self.burnout_release=BurnoutRelease();self.values={};self.pulses={};self.last={};self.rpm=0.;self.rpm_at=None;self.terrain_until=0.;self.terrain_start=0.;self.gear=None;self.gear_pending=None;self.gear_since=0.;self.speed_band=0.;self.speed_level=0.;self.rpm_level=0.;self.pickup_level=0.;self.reverse_level=0.;self.last_landing=-math.inf;self.air_confirmed_at=None;self.small_landing_due=None;self.input=None;self.rev_since=None;self.rev_active=None;self.last_underside=None;self.health=None;self.last_drop=None;self.pending_collision=None;self.airborne=False;self.air_since=None;self.ground_since=None;self.wake_pending=True;self.entry_at=None;self.entry_manual=False;self.entry_roar_started=False;self.engine_start_at=None;self.brake_latch=False;self.high_gear_at=-math.inf;self.high_rpm=0.;self.conflict=False;self.last_rpm_sample=None;self.rpm_gear=None;self.rpm_hold=0.;self.steering=0.;self.drift_level=0.;self.drift_since=None;self.visual_pending=None;self.braking=False;self.brake_start_speed=0.;self.brake_strength=0.;self.brake_last_speed=None;self.brake_settle_at=None;self.brake_last_sample=None
        self.ram_speed=[]
        self.last_throttle=self.last_boost=-math.inf
        self.ram_approach=0
    def mode(self,value):self.reset();self.driving=value
    def ram(self,t):
        # ID 1 establishes damage to another vehicle. Reject passive collisions.
        boosted=0<=t-self.last_boost<=.35
        if (not self.driving or self.airborne or self.gear==-1 or
            t-self.last_landing<.45 or t-self.last.get('ram',-math.inf)<.65 or
            not (boosted or 0<=t-self.last_throttle<=.32)):return
        speeds=[v for at,v in self.ram_speed if 0<=t-at<=.30]
        if not speeds or max(speeds)<8:return
        speed=max(speeds)
        ratio=1 if speed>=28 or (boosted and speed>=18) else .60 if speed>=16 else .25
        self.ram_approach=speed
        self.ram_ratio=ratio
        self.pulse('ram',self.ram_sequence(ratio),t,0)
        self.ram_loss(t,speeds[-1])
    def ram_sequence(self,ratio):
        if not self.strong_ramming:
            main=100 if ratio>=1 else 80 if ratio>=.60 else 50
            levels=(40*ratio,40*ratio,main,main)
            return [(25,*(round(x*min(1,(48-i)/32)) for x in levels)) for i in range(48)]
        return [(ms,*(round(ratio*x) for x in levels)) for ms,*levels in landing_profile(.20)]
    def ram_loss(self,t,v):
        if 'ram' not in self.pulses:return
        start,_=self.pulses['ram']
        if not 0<=t-start<=.23:return
        loss=self.ram_approach-v
        ratio=1 if loss>=12 else .60 if loss>=6 else .25
        if ratio>self.ram_ratio:
            self.ram_ratio=ratio
            self.pulses['ram']=(start,self.ram_sequence(ratio))

    def pulse(self,name,seq,now,cooldown=.2,confirmed=False,distinct_boost=False):
        # Share the last accepted start across telemetry, state and audio/native.
        # Rejected duplicates cannot extend the lock or touch the playing envelope.
        if name=='boost' and not getattr(self,'boost_haptics',True):return False
        if self.live_mode and name=='boost' and not confirmed:return False
        if now-self.last.get(name,-math.inf)<cooldown:return False
        if name=="boost":
            contacts=self.readings('contact_candidate',now,.20)
            airborne=bool(self.airborne or (contacts and statistics.median(contacts)<=.001))
            if not self.drive_texture.boost(now,confirmed,main_only=airborne):return False
        if self.new_driving and name=='boost':
            gain=.97 if self.live_mode else .9
            seq=[(ms,l,r,round(lm*gain),round(rm*gain)) for ms,l,r,lm,rm in seq]
        if self.new_driving and name in ('wake','entry_roar'):
            seq=[(ms,*(round(v*.5) for v in values)) for ms,*values in seq]
        if self.new_driving and name=="gear":
            scale=shift_peak(self.gear)/34 if self.live_mode and self.gear else 1
            seq=[(ms,l,r,round(lm*scale*GEAR_MAIN_GAIN*EVENT_MAIN_GAIN[self.drive_strength]),round(rm*scale*GEAR_MAIN_GAIN*EVENT_MAIN_GAIN[self.drive_strength])) for ms,l,r,lm,rm in seq]+[(100,0,0,0,0)]
        self.last[name]=now;self.pulses[name]=(now,seq)
        return True
    def damage(self,loss,now,landing=False):
        seq=landing_profile(loss) if landing and loss>=.03 else damage_profile(loss)
        # Don't let a later small hit erase a still-decaying large hit.
        old=self.pulses.get('collision')
        if old:
            age=max(0,now-old[0]);duration=max(sum(x[0] for x in seq),math.ceil(max(0,sum(x[0] for x in old[1])-age*1000)/25)*25)
            seq=[(25,*combine(segment(seq,t/1000) or (0,0,0,0),segment(old[1],age+t/1000) or (0,0,0,0))) for t in range(0,duration,25)]
        return self.pulse('collision',seq,now,0)
    def fresh(self,now):return bool(self.readings('gear',now,.6) or self.readings('contact_candidate',now,.6))
    def update(self,o,now):
        k=o['type']
        if k=='mode':
            if self.driving!=o['driving'] or o.get('reset'):
                self.mode(o['driving'])
                if o.get('bootstrap'):self.wake_pending=False
                elif self.driving:self.entry_at=now
            return 'mode'
        if k=='identity' and o['value']==0:
            for key in list(self.values):
                if key[1]==o['context']:self.values.pop(key,None)
            return 'identity_cleared'
        if not self.driving:return 'off_vehicle'
        if k=='engine_start_candidate':
            self.engine_start_at=now;return 'engine_start_observed'
        if k=='input':
            if o['rt']>=45:self.last_throttle=now
            self.input=(o['lt'],o['rt'],now);self.steering=clamp(o.get('steer',0),-1,1)
            if self.entry_at is not None and max(o['lt'],o['rt'])>20:self.entry_manual=True
            return 'state'
        if k=='handbrake_candidate' and self.drift_feedback:
            self.values[('handbrake',o['context'])]=(o['value'],now);return 'handbrake_sample'
        if k=='motion_speed_candidate' and (self.speed_feedback or self.drift_feedback):
            x=o.get('value');ctx=o.get('context')
            if isinstance(x,(int,float)) and math.isfinite(x) and 0<=x<300 and ctx:
                self.ram_speed=[(at,v) for at,v in self.ram_speed if now-at<=.30]+[(now,x)]
                self.ram_loss(now,x)
                self.values[('speed',ctx)]=(x,now);return 'speed_sample'
            return 'invalid'
        if k=='state':
            name=o['name'];v=o['value'];key=(name,o['context']);old=self.values.get(key)
            if not isinstance(v,(int,float)) or not math.isfinite(v):return 'invalid'
            valid=(name=='rpm' and 0<=v<=1.25 or name=='gear' and v==round(v) and -1<=v<=8 or name=='health' and -.05<=v<=1.05 or name=='boost' and v in (0,1) or name in ('load','contact_candidate','accelerator','reverse_input','handbrake','engine_running') and 0<=v<=1.25)
            if not valid:return 'invalid'
            if len(self.values)>256:self.values.clear()
            self.values[key]=(v,now)
            if name=='boost' and v==1:self.last_boost=now
            if self.live_mode and name=='boost':
                # Boost haptics are triggered only by the validated vehicle telemetry ID 0 path.
                return 'state'
            if self.live_mode and name=='engine_running':self.live.engine(now,v,self.entry_at)
            if name=='rpm':self.last_rpm_sample=(v,now)
            # Health is often polled only on damage: persist the last value across temporary VM contexts.
            if name=='health':
                previous=self.health;self.health=v
                if previous is not None and previous-v>=DAMAGE_MIN:
                    loss=previous-v;self.last_drop=(now,loss)
                    if self.pending_collision:
                        self.pending_collision=(self.pending_collision[0],min(1,self.pending_collision[1]+loss))
                    else:self.pending_collision=(now,loss)
                    return 'health_drop_queued'
            if not old or now-old[1]>.6:return 'baseline'
            return 'state'
        if k=='vehicle_telemetry' and o['eligible'] and self.fresh(now):
            if o['id']==10 and self.pulse('harpoon_launch',HARPOON['launch'],now,.4):return 'harpoon_launch_candidate'
            if o['id']==2:return 'player_collision_observed' # health loss is now the trigger
            if o['id']==1:return 'outgoing_collision_observed'
            if o['id']==0:return 'boost_telemetry_observed' # Integration.Engine validates player-driver identity.
        if k=='harpoon' and self.fresh(now) and o['phase'] in HARPOON:
            if self.pulse('harpoon_'+o['phase'],HARPOON[o['phase']],now,.3):return 'harpoon_'+o['phase']
        # Native collision-effect graph is a candidate for the cracked-screen visual, not a verified renderer event.
        if k=='graph' and o['name']=='PlayCollisionEffect' and o['eligible'] and o['player_context']:
            if now-self.last.get('visual_impact',-math.inf)>.65 and self.visual_pending is None:
                self.visual_pending=now
            return 'visual_impact_candidate'
        if k=='graph' and o['eligible'] and self.fresh(now) and (o['player_context'] or self.experimental):
            if self.traversal and o['name']=='OnCollisionSlide':
                if now>=self.terrain_until:self.terrain_start=now
                self.terrain_until=now+.26;return 'terrain_candidate'
            if o['name']=='OnCollisionImpactUnderside':
                self.last_underside=now;return 'underside_observed'
            if o['name']=='OnCollisionImpact':
                # Graph already distinguishes meaningful non-underside impacts. Still provisional attribution.
                if o['player_context'] and not self.airborne and not self.pending_collision and now-self.last.get('collision',-math.inf)>.60:
                    if self.pulse('body_contact',BODY_CONTACT,now,.5):return 'body_contact_candidate'
                return 'collision_graph_observed'
            if o['name']=='OnCollisionRoll' and o['player_context'] and not self.airborne:
                if self.pulse('body_contact',ROLL_CONTACT,now,.5):return 'roll_contact_candidate'
        return 'observe_only'
    def toggle(self):
        self.traversal=not self.traversal
        self.drive_texture.suspend()
        for n in ('gear','boost','wake','brake','entry_roar'):self.pulses.pop(n,None)
        self.braking=False;self.brake_strength=0.;self.brake_settle_at=None;self.wake_pending=False;self.entry_at=None;self.pickup_level=self.rpm_level=self.reverse_level=0.
        self.terrain_until=0.;self.rev_since=self.rev_active=None;self.conflict=False;self.drift_level=0.;self.rpm_hold=0.;self.rpm_gear=None;self.speed_level=0.;self.fifth_texture.suspend();self.fourth_texture.suspend();self.burnout_release.clear()
        return self.traversal
    def readings(self,name,now,age=.25):
        return [v for (n,k),(v,t) in self.values.items() if n==name and now-t<age]
    def update_gear(self,now):
        vals=self.readings('gear',now,.55)
        if not vals:
            self.gear=self.gear_pending=None;return
        counts=collections.Counter(vals);candidate,n=counts.most_common(1)[0]
        if n*2<=len(vals):
            self.gear_pending=None;return
        if candidate!=self.gear_pending:
            self.gear_pending=candidate;self.gear_since=now;return
        if now-self.gear_since<.12:return
        if self.gear!=candidate:
            old=self.last_confirmed_forward_gear if self.new_driving else self.gear;self.gear=candidate
            if candidate>=1:self.last_confirmed_forward_gear=candidate
            elif candidate<0:self.last_confirmed_forward_gear=None
            if self.traversal and old is not None and old>=1 and candidate>=1 and old!=candidate:
                self.pulse('gear',GEAR,now,0 if self.new_driving else .65)
    def motor(self,now):
        self.replay_vehicle=None
        self.protected_impacts=(0,0,0,0)
        self.ram_levels=(0,0,0,0)
        result=self._motor(now)
        # Confirmed boost is an independent trigger envelope: ordinary gear,
        # wake and coast branches cannot swallow it. Keep
        # burnout/braking and airborne protection. Sparse RPM/gear is not a veto.
        if self.driving and self.traversal and self.drive_texture.boost_at is not None:
            d=self.drive_texture
            if now-d.boost_at>=BOOST_HOLD+BOOST_FADE:
                d.boost_at=None;d.boost_status='idle';d.boost_main_only=False
            else:
                contacts=self.readings('contact_candidate',now,.20)
                airborne=bool(self.airborne or (contacts and statistics.median(contacts)<=.001))
                if airborne or d.boost_main_only:
                    # Keep the separately scheduled BOOST main-motor pulse, but do
                    # not add impulse-trigger pressure for an airborne-started boost.
                    d.boost_status='airborne_main_only'
                else:
                    gain=2 if self.live_mode and getattr(self,'dev_mix',False) else 1
                    result=d.boost_levels(now,result,self.drive_strength,gain)
                    result=combine(result,self.protected_impacts)
        if self.replay_vehicle is None:self.replay_vehicle=dict.fromkeys(FIFTH_OPTIONS,result)
        return result
    # What does this code do exactly?
    # Code - I drive
    def _motor(self,now):
        if not self.driving:return (0,0,0,0)
        candidates=self.readings('rpm',now,.25)
        self.update_gear(now)
        inputs=self.input if self.input and now-self.input[2]<.18 else None
        contacts=self.readings('contact_candidate',now,.20)
        live_gear=self.readings('gear',now,.55)
        # Recorded low-gear RPM polling gaps can last 1.34s. Hold the most recent actual value only
        # while live gear, grounded contact and deliberate drive input corroborate low-gear activity.
        rpm_grace=bool(not candidates and self.last_rpm_sample and now-self.last_rpm_sample[1]<=LOW_GEAR_RPM_GRACE
                       and self.gear in (-1,0,1,2) and live_gear and contacts and statistics.median(contacts)>0
                       and inputs and (inputs[0]>=45 if self.gear==-1 else inputs[1]>=45) and not self.airborne)
        if rpm_grace:candidates=[self.last_rpm_sample[0]]
        # Engine load is a different quantity, never presented as measured RPM.
        # Use only as a bounded activity proxy when true RPM is unavailable.
        self.activity_source='rpm' if candidates else 'none'
        load=self.readings('load',now,.45)
        running=self.readings('engine_running',now,.45)
        if not candidates and live_gear and contacts and inputs and load and (not running or max(running)>0):
            if (self.gear==-1 and inputs[0]>=45) or (self.gear is not None and self.gear>=0 and inputs[1]>=45):
                candidates=[max(.12,min(.8,statistics.median(load)))];self.activity_source='engine_load_proxy'
        target=clamp(statistics.median(candidates),0,1) if candidates else 0
        dt=.016 if self.rpm_at is None else clamp(now-self.rpm_at,0,.12);self.rpm_at=now
        self.rpm+=(target-self.rpm)*(1-math.exp(-dt/.16))
        band=1 if self.gear is not None and self.gear>=4 else 0
        self.speed_band+=(band-self.speed_band)*(1-math.exp(-dt/.28))
        if not candidates:self.rpm=0;self.rev_since=self.rev_active=None
        # Same wheel-contact ratio used by is_vehicle_in_air.xvm. Debounce short samples.
        contacts=self.readings('contact_candidate',now,.20)
        if contacts:
            zero=statistics.median(contacts)<=.001
            if zero:
                self.ground_since=None
                if self.air_since is None:self.air_since=now
                if now-self.air_since>=.06 and not self.airborne:
                    self.airborne=True;self.air_confirmed_at=now;self.small_landing_due=None;self.pulses={k:v for k,v in self.pulses.items() if k=='boost'};self.terrain_until=0.;self.rev_since=self.rev_active=None
            else:
                self.air_since=None
                if self.ground_since is None:self.ground_since=now
                if now-self.ground_since>=.04 and self.airborne:
                    self.airborne=False;self.last_landing=now
                    if self.air_confirmed_at is not None and now-self.air_confirmed_at>=MIN_AIR_TIME:
                        self.small_landing_due=now+.10
                    self.air_confirmed_at=None
        # Actual health loss, independent of collision telemetry. Preserve airborne mute;
        # defer until contact returns, rather than losing a hit when RPM reads are sparse.
        if self.pending_collision:
            when,loss=self.pending_collision
            if now-when>3:self.pending_collision=None
            elif now-when>=.065 and not self.airborne and contacts and statistics.median(contacts)>0:
                landing=(now-self.last_landing<=.50 and when>=self.last_landing-3 and loss>=.03)
                self.damage(loss,now,landing);self.pending_collision=None;self.pulses.pop('body_contact',None)
                self.small_landing_due=None;self.pulses.pop('landing_small',None)
        # Give an actual health-loss event time to arrive; don't double count the same hit.
        if self.visual_pending is not None:
            age=now-self.visual_pending
            if age>3:self.visual_pending=None
            elif age>=.14 and contacts and statistics.median(contacts)>0 and not self.airborne:
                if not self.pending_collision and (self.last_drop is None or abs(self.last_drop[0]-self.visual_pending)>.35):
                    self.pulse('visual_impact',VISUAL_IMPACT,now,.65);self.small_landing_due=None;self.pulses.pop('landing_small',None)
                self.visual_pending=None
        # Harmless but genuine airtime receives the medium combat envelope.
        # Give damage telemetry a short opportunity to supersede it; a later
        # confirmed crash still interrupts the smaller landing.
        if self.small_landing_due is not None and now>=self.small_landing_due and not self.airborne:
            if contacts and statistics.median(contacts)>0 and not self.pending_collision and 'collision' not in self.pulses:
                if now-self.last_landing<=.50:self.pulse('landing_small',SMALL_LANDING,now,.35)
                self.small_landing_due=None
            elif now-self.last_landing>.50:self.small_landing_due=None
        if self.airborne or (contacts and statistics.median(contacts)<=.001):
            self.pulses.pop('gear',None);self.rev_since=self.rev_active=None;self.conflict=False;self.rpm_level=0.;self.pickup_level=0.;self.reverse_level=0.;self.speed_level=0.;self.rpm_hold=0.;self.rpm_gear=None;self.drift_level=0.;self.drift_since=None
            self.braking=False;self.brake_strength=0.;self.brake_settle_at=None;self.brake_last_sample=None
            if self.gear in (5,None):self.fifth_texture.interrupt()
            else:self.fifth_texture.suspend()
            if self.gear in (4,None):self.fourth_texture.interrupt()
            else:self.fourth_texture.suspend()
            self.burnout_release.clear()
            tx=self.drive_texture
            # Let a held forward climb advance silently. Never revive a kick
            # after braking, releasing the pedal or losing gear telemetry.
            if (self.new_driving and self.live_mode and self.calculated and self.traversal
                    and live_gear and self.gear and self.gear>0 and inputs
                    and inputs[0]<45 and inputs[1]>=45):
                speeds=self.readings('speed',now,.25)
                speed=statistics.median(speeds) if speeds else None
                tx.response_speed=speed
                tx.sample(now,self.gear,inputs,speed,True,tx.gear!=min(5,self.gear),
                          False,self.drive_strength)
            else:
                tx.suspend(clear_boost=False)
            return (0,0,0,0)
        if not self.live_mode and self.wake_pending and candidates and target>.08 and contacts and statistics.median(contacts)>0:
            self.wake_pending=False
            if self.traversal and now-self.last_wake>4:
                self.pulse('wake',WAKE,now);self.last_wake=now
        # Native filtered RPM can stay zero during the scripted entry roar.
        # Prefer observed RPM/engine start; otherwise a calibrated entry-delay proxy,
        # once per real entry, neutral input only, stationary/grounded.
        entry_age=now-self.entry_at if self.entry_at is not None else -1
        actual_rev=bool(self.activity_source=='rpm' and candidates and not rpm_grace and target>=.12)
        observed_start=self.engine_start_at is not None and self.entry_at is not None and self.engine_start_at>=self.entry_at
        timed_roar=entry_age>=ENTRY_ROAR_FALLBACK and self.gear in (0,1) and (not candidates or target<.12)
        if self.live_mode and self.traversal and self.entry_at is not None and not self.live.started:
            # A timer can expire an observation but cannot initiate ignition.
            firing=self.live.ignition is not None and 0<=now-self.live.ignition<.48
            # A first sample of 1 may be an already-running motor. Confirm it.
            firing=firing and (self.live.rising or abs(self.live.audio-self.live.ignition)<.30 or
                               observed_start and abs(self.engine_start_at-self.live.ignition)<.35)
            observed=observed_start and now-self.engine_start_at<.35 and self.live.running is None
            stationary=not any(v>1.5 for v in self.readings('speed',now))
            if (firing or observed) and contacts and statistics.median(contacts)>0 and inputs:
                self.live.started=True
                self.wake_pending=False
                if stationary:
                    self.pulse('entry_roar',ENTRY_ROAR,now,0)
                    self.entry_roar_started=True
                    self.roar_source='engine_running' if firing else 'engine_start'
                    self.last_wake=now
        if (not self.live_mode and self.traversal and self.entry_at is not None and not self.entry_manual
                and not self.entry_roar_started and 0<=entry_age<=ENTRY_ROAR_WINDOW
                and (actual_rev or observed_start or timed_roar)
                and contacts and statistics.median(contacts)>0 and inputs and max(inputs[:2])<=20):
            if self.pulse('entry_roar',ENTRY_ROAR,now,4):
                self.entry_roar_started=True;self.roar_source='rpm' if actual_rev else 'engine_start' if observed_start else 'entry_timer'
                if self.wake_pending:
                    self.wake_pending=False
                    if now-self.last_wake>4:self.pulse('wake',WAKE,now);self.last_wake=now
        # Smoothed per-gear RPM bands for 1/4/5; legacy higher gears unchanged.
        inputs=self.input if self.input and now-self.input[2]<.18 else None
        speeds=self.readings('speed',now,.65) if (self.speed_feedback or self.drift_feedback) else []
        speed=statistics.median(speeds) if speeds else None
        pickup=bool(self.traversal and self.gear==1 and inputs and inputs[1]>=45 and inputs[0]<95 and ((candidates and target>.08) or (live_gear and contacts and statistics.median(contacts)>0 and self.activity_source=='none')))
        # Re-arm the full conservative climb only on measured first-gear acceleration.
        first_valid=bool(pickup and live_gear and self.gear_pending==1
            and self.activity_source=='rpm' and not rpm_grace and contacts and statistics.median(contacts)>0
            and self.last_rpm_sample and now-self.last_rpm_sample[1]<.10)
        for texture in (self.fourth_texture,self.fifth_texture):texture.observe_first(now,target,first_valid)
        active=bool(self.traversal and (pickup or (band and ((candidates and target>.04) or (speed is not None and speed>=12)))))
        if self.gear!=self.rpm_gear:
            self.rpm_gear=self.gear;self.rpm_hold=0.;self.rpm_level=0.;self.speed_level=0.
        if 'gear' in self.pulses and segment(self.pulses['gear'][1],now-self.pulses['gear'][0]) is not None:
            self.rpm_hold=0.;self.rpm_level=0.
        elif active:
            self.rpm_hold+=dt
            if self.gear in (1,4,5):
                lo,hi={1:(30,40),4:(35,45),5:(40,80)}[self.gear]
                if candidates:desired=lo+(hi-lo)*clamp(self.rpm,0,1)
                else:
                    # Preserve existing speed corroboration during missing RPM, not a measured RPM value.
                    desired=clamp(self.rpm_level,lo,hi)
            
            else:
                # Slow 50->80 rise at higher speed, holding steady at the top.
                # Median filter + limited slew avoids rapid boost-related speed fluctuations.
                goal=clamp((speed-34)/8,0,1) if self.speed_feedback and speed is not None else self.speed_level if self.speed_feedback and self.readings('speed',now,1.0) else 0.
                self.speed_level+=clamp(goal-self.speed_level,-dt*.65,dt*.20)
                desired=50+30*self.speed_level
            self.rpm_level+=clamp(desired-self.rpm_level,-dt*35,dt*(120 if self.gear in (1,4,5) else 24))
        else:
            self.rpm_hold=0.;self.rpm_level=max(0,self.rpm_level-dt*100);self.speed_level=0.
        if not self.traversal or self.gear not in (1,4,5,6,7,8):self.rpm_level=0.
        pickup_target=(5+9*self.rpm) if pickup else 0.
        self.pickup_level+=(pickup_target-self.pickup_level)*(1-math.exp(-dt/(.14 if pickup else .32)))
        if not self.traversal or self.gear not in (1,2):self.pickup_level=0.
        level=round(clamp(self.rpm_level,0,80));pick=round(self.pickup_level)
        # Only texture the fifth-gear traversal layer, not discrete effects or other gears.
        level=self.fifth_texture.apply(now,dt,level,self.rpm_level,
            eligible=bool(self.gear==5 and active and self.traversal and self.rpm_hold>0 and (candidates or speed is not None)),setting=self.fifth_gear_intensity,speed=speed,
            in_fifth=self.gear in (5,None) and self.traversal,observed_rpm=self.activity_source=='rpm' and not rpm_grace,climb_level=40+40*target)
        level=self.fourth_texture.apply(now,dt,level,self.rpm_level,
            eligible=bool(self.gear==4 and active and self.traversal and self.rpm_hold>0 and (candidates or speed is not None)),
            in_fifth=self.gear in (4,None) and self.traversal)
        base=(0,level,pick,round(pick*.20)) if self.traversal else (0,0,0,0)
        # Optional drift approximation: meaningful speed + steering + brake/handbrake;
        # NOT a decoded tire-slip state. Never infer drift from turning alone.
        hb=self.readings('handbrake',now,.25)
        drift=bool(self.drift_feedback and self.traversal and speed is not None and speed>=12 and self.gear is not None and self.gear>=2 and contacts and statistics.median(contacts)>=.5 and inputs and abs(self.steering)>=.45 and (inputs[0]>=50 or (hb and statistics.median(hb)>.5)))
        if drift:
            if self.drift_since is None:self.drift_since=now
        else:self.drift_since=None
        drift_target=clamp((speed-12)/24,.15,1) if drift and now-self.drift_since>=.16 else 0.
        self.drift_level+=(drift_target-self.drift_level)*(1-math.exp(-dt/(.18 if drift else .28)))
        # Actual reverse gear (-1) is confirmed in vpdrivetrain.xvm. Left trigger
        # is the normal reverse control; never infer reverse solely from braking.
        reversing=bool(self.traversal and self.gear==-1 and contacts and statistics.median(contacts)>0 and inputs and inputs[0]>=45 and inputs[1]<95 and ((candidates and target>.08) or (live_gear and self.activity_source=='none')))
        reverse_target=(5+11*self.rpm)*clamp(inputs[0]/180,0,1) if reversing else 0.
        self.reverse_level+=(reverse_target-self.reverse_level)*(1-math.exp(-dt/(.18 if reversing else .30)))
        if not self.traversal or self.gear!=-1 or not contacts:self.reverse_level=0.
        back=round(self.reverse_level)
        if self.gear==-1:base=(round(back*.72),0,back,round(back*.35))
        if self.new_driving:
            tx=self.drive_texture
            # Retain the shift clock without scheduling a delayed gear pulse.
            if tx.boost_at is not None and now-tx.boost_at<BOOST_HOLD+BOOST_FADE:
                gear_pulse=self.pulses.pop('gear',None)
                if gear_pulse and self.live_mode and self.calculated:
                    tx.masked_shift=gear_pulse
            elif 'gear' in self.pulses:
                tx.masked_shift=None
            pulse=self.pulses.get('gear') or tx.masked_shift
            shifting=bool(pulse and segment(pulse[1],now-pulse[0]) is not None)
            if not shifting:tx.masked_shift=None
            fresh_ground=bool(self.traversal and live_gear and contacts and statistics.median(contacts)>0 and inputs)
            # A recent measured stop followed by reverse gear and movement is required.
            # A provisional reverse indication during forward braking is treated as the last forward gear.
            direction_speeds=self.readings('speed',now,.25) if (self.speed_feedback or self.drift_feedback) else []
            direction_speed=statistics.median(direction_speeds) if direction_speeds else None
            self.drive_texture.direction(now,self.gear,inputs,direction_speed,fresh_ground)
            self.drive_texture.turbulence_enabled=self.drive_turbulence
            self.drive_texture.strong_climb=self.drive_strong_climb
            self.drive_texture.live_mode=self.live_mode
            self.drive_texture.dev_mix=self.live_mode and getattr(self,'dev_mix',False)
            self.drive_texture.calculated=self.live_mode and self.calculated
            self.drive_texture.strong_rpm=getattr(self,'strong_rpm',False) and self.drive_texture.calculated
            self.drive_texture.response_speed=direction_speed
            base=self.drive_texture.sample(now,self.gear,inputs,speed,fresh_ground,shifting,self.drive_cruise and not self.live_mode,self.drive_strength,direction_checked=True)
            if self.live_mode:
                base=self.live.mix(now,self,base,direction_speed,fresh_ground,shifting,inputs)
        # Continuous braking: observed speed magnitude + forward gear and brake-only input.
        # No claim of decoded signed velocity or suspension telemetry. Never play against reverse/burnout.
        braking_layer=(0,0,0,0)
        brake_only=bool(inputs and inputs[0]>=45 and inputs[1]<30)
        grounded=bool(contacts and statistics.median(contacts)>0)
        effective_gear=self.drive_texture.effective_gear if self.new_driving else self.gear
        forward=bool(effective_gear is not None and effective_gear>=1)
        # If raw reverse appears before the stop, keep braking eligible on measured motion.
        if self.new_driving and self.gear==-1 and not self.drive_texture.reverse_confirmed and speed is not None and speed>1.3:forward=True
        if speed is not None:self.brake_last_sample=now
        valid_brake=bool(self.traversal and grounded and brake_only and forward and speed is not None)
        if valid_brake and speed>=3 and not self.braking:
            self.braking=True;self.brake_start_speed=speed;self.brake_settle_at=None;self.brake_last_speed=speed
        if self.braking:
            if valid_brake and speed>1.3:
                self.brake_start_speed=max(self.brake_start_speed,speed)
                # Stronger at high speed and heavy brake pressure; fades as speed falls.
                pressure=clamp(inputs[0]/255,0,1)
                intensity=(18+42*clamp(self.brake_start_speed/40,0,1))*pressure*(.28+.72*clamp(speed/max(self.brake_start_speed,3),0,1)**.65)
                self.brake_strength+=(intensity-self.brake_strength)*(1-math.exp(-dt/.14))
                self.brake_last_speed=speed
            else:
                # Only observed near-stop while holding brake creates a settling tail.
                if valid_brake and speed<=1.3:self.brake_settle_at=now
                self.braking=False
        if not self.braking:self.brake_strength*=math.exp(-dt/.16)
        if not self.traversal or not grounded or not inputs or inputs[1]>=30 or (self.drive_texture.reverse_confirmed if self.new_driving else self.gear==-1) or (speed is None and (self.brake_last_sample is None or now-self.brake_last_sample>.20)):
            self.braking=False;self.brake_strength=0.;self.brake_settle_at=None
        b=self.brake_strength
        braking_layer=(round(b*.68),round(b*.32),round(b),round(b*.74))
        if self.brake_settle_at is not None:
            age=now-self.brake_settle_at
            if age<.42 and brake_only and not (self.drive_texture.reverse_confirmed if self.new_driving else self.gear==-1):
                g=(age/.09 if age<.09 else max(0,1-(age-.09)/.33))
                braking_layer=overlay(braking_layer,(round(6*g),round(4*g),round(22*g),round(12*g)))
            else:self.brake_settle_at=None
        if self.new_driving:braking_layer=tuple(round(v*BRAKE_GAIN*(EVENT_GAIN[self.drive_strength] if i<2 else 1)) for i,v in enumerate(braking_layer))
        # Existing sudden-braking pulse retained as a fallback if no speed samples are available.
        inputs=self.input if self.input and now-self.input[2]<.18 else None
        if self.gear is not None and self.gear>=4:
            self.high_gear_at=now;self.high_rpm=max(target,self.high_rpm*.95)
        if not inputs or inputs[0]<95:self.brake_latch=False
        if speed is None and self.traversal and inputs and inputs[0]>=145 and not self.brake_latch and now-self.high_gear_at<1.1 and (target<self.high_rpm-.20 or self.gear is not None and self.gear<=2):
            self.pulse('brake',[(ms,*(round(v*BRAKE_GAIN*(EVENT_GAIN[self.drive_strength] if i<2 else 1)) for i,v in enumerate(values))) for ms,*values in BRAKE] if self.new_driving else BRAKE,now,.8);self.brake_latch=True
        parts={}
        for n,(t,seq) in list(self.pulses.items()):
            v=segment(seq,now-t)
            if v is None:self.pulses.pop(n,None)
            else:parts[n]=v
        # Entry roar and wake previously stacked. In new mode use one idle owner,
        # and fade road feedback back in if the player accelerates before it ends.
        if self.new_driving:
            entry=max(parts.pop('wake',(0,0,0,0)),parts.pop('entry_roar',(0,0,0,0)),key=lambda v:sum(v))
            idle=bool(inputs and max(inputs[:2])<=20 and (speed is None or speed<=.6))
            if self.live_mode and any(entry):
                if not idle and self.entry_release_at is None:self.entry_release_at=now
                u=drive_smooth((now-self.entry_release_at)/.35) if self.entry_release_at is not None else 0.
                base=tuple(round(a*(1-u)+b*u) for a,b in zip(entry,base))
                if u>=1:
                    self.pulses.pop('entry_roar',None)
                    self.entry_release_at=None
            elif any(entry) and idle:
                self.entry_release_at=now;base=entry
            elif any(entry):
                self.pulses.pop('wake',None);self.pulses.pop('entry_roar',None)
                self.entry_release_at=now
            if not self.live_mode and not (any(entry) and idle) and getattr(self,'entry_release_at',None) is not None:
                u=drive_smooth((now-self.entry_release_at)/.35);base=tuple(round(v*u) for v in base)
                if u>=1:self.entry_release_at=None
        # Impact overlays survive traversal state changes. Airborne and mode reset still silence all.
        # Fixed hit levels are mixed after driving gains in Engine.mix.
        if 'ram' in parts and not self.strong_ramming:
            self.ram_levels=parts.pop('ram')
        if 'ram' in parts:
            # A ram, landing and health loss can describe the very same hit.
            parts['collision']=combine(parts.pop('ram'),*(parts.pop(k) for k in
                ('collision','landing_small','body_contact','visual_impact') if k in parts))
        self.protected_impacts=combine((0,0,0,0),*(parts[n] for n in ('collision','landing_small','body_contact','visual_impact') if n in parts))
        impacts=[parts.pop(n) for n in ('collision','landing_small','body_contact','boost','entry_roar','visual_impact') if n in parts]
        # Keep the existing wake pattern, but layer it during the automatic roar
        # so subsequent acceleration can immediately produce first-gear feedback.
        if self.entry_roar_started and 'wake' in parts:impacts.append(parts.pop('wake'))
        if self.drift_level>.015:
            d=self.drift_level
            impacts.append((round(22*d),0,round(32*d),round(18*d)))
        if any(braking_layer):impacts.append(braking_layer)
        def mixed(v):return overlay(combine(v,self.burnout_release.value(now)),*impacts) if self.new_driving else overlay(v,*impacts,self.burnout_release.value(now))
        # Full-speed rev is NOT required. Both controls + actual RPM/gear, not a stationary-speed check.
        rev=bool(self.traversal and candidates and (self.activity_source=='rpm' or (speed is not None and speed<6)) and self.gear in (0,1,2) and target>=(.30 if self.rev_active is not None else .38) and inputs and min(inputs[:2])>=135)
        self.conflict=bool(self.traversal and candidates and (self.activity_source=='rpm' or (speed is not None and speed<6)) and inputs and min(inputs[:2])>=135 and target>=.22)

        if self.new_driving and 'gear' in parts:
            self.burnout_release.clear()
            return overlay(tuple(parts['gear']),self.protected_impacts)
        if rev:
            if self.new_driving:self.drive_texture.suspend()
            if self.rev_since is None:self.rev_since=now;self.burnout_release.clear()
            if now-self.rev_since>=.10:
                if self.rev_active is None:self.rev_active=now
                age=now-self.rev_active
                # Equal trigger levels, repeated smooth 50–100% wave, stepped main motors.
                levels=burnout_levels(age)
                if self.new_driving:
                    power=round(47+53*drive_smooth(age/2)) if age<=2 else round(75+25*math.cos(2*math.pi*(age-2)/.18))
                    levels=(round(power*EVENT_GAIN[self.drive_strength]),round(power*EVENT_GAIN[self.drive_strength]),*(round(x*BURNOUT_MAIN_GAIN*EVENT_MAIN_GAIN[self.drive_strength]) for x in levels[2:]))
                if self.live_mode and getattr(self,'dev_mix',False):
                    # Keep headroom for the release curve. combine() caps the output at 100.
                    levels=(2*levels[0],2*levels[1],*levels[2:])
                self.burnout_release.active(levels,now if self.new_driving else None,"burnout" if self.new_driving else None)
                return mixed(levels)
        else:
            if self.new_driving:
                self.rev_since=self.rev_active=None
                if not inputs or not grounded or not self.traversal or self.drive_texture.reverse_confirmed or brake_only:
                    # Brake-only release while stationary should decay; moving braking owns output.
                    if inputs and grounded and self.traversal and not self.drive_texture.reverse_confirmed and speed is not None and speed<=.6:
                        self.burnout_release.release(now)
                    else:self.burnout_release.clear()
                elif not (self.conflict and not band):
                    stationary=bool(speed is not None and speed<=.6 and inputs[1]>=45 and inputs[0]<135 and any(base))
                    if stationary:self.burnout_release.active(base,now,"stationary")
                    else:self.burnout_release.release(now)
            else:
                # Only a fresh deliberate control release creates a tail; stale data or airborne does not.
                if inputs and min(inputs[:2])<135 and grounded and self.traversal:
                    self.burnout_release.release(now)
                elif not inputs or not grounded or not self.traversal or self.burnout_release.last is not None:
                    self.burnout_release.clear()
                self.rev_since=self.rev_active=None
        if 'brake' in parts:return mixed(tuple(parts['brake']))
        if 'wake' in parts:return mixed(tuple(parts['wake']))
        if 'gear' in parts:return mixed(tuple(parts['gear']))
        if self.conflict and not band:
            # A quieter brake/throttle conflict cue outside full burnout.
            power=round(22+12*math.sin(now*2*math.pi/.24)**2)
            levels=(power,power,round(power*.65*(BURNOUT_MAIN_GAIN*EVENT_MAIN_GAIN[self.drive_strength] if self.new_driving else 1)),round(power*.40*(BURNOUT_MAIN_GAIN*EVENT_MAIN_GAIN[self.drive_strength] if self.new_driving else 1)))
            if self.new_driving:self.burnout_release.active(levels,now,"burnout")
            return mixed(levels)
        terrain=None
        if self.traversal and now<self.terrain_until and candidates:
            pattern=[(38,5,24,12),(8,4,15,7),(5,45,31,15),(3,9,17,9),(22,6,26,12),(4,32,18,14),(9,5,14,6),(46,4,34,17)]
            terrain=pattern[int((now-self.terrain_start)/.045)%len(pattern)];base=combine(base,terrain)
        # Low gears mute traversal impulses; discrete harpoon effects are a separate category.
        if not band and not self.new_driving:
            base=(base[0] if self.gear==-1 else 0,base[1] if self.gear==1 else 0,*base[2:]);parts={n:(0,0,*p[2:]) if not n.startswith('harpoon_') else p for n,p in parts.items()}
        def finish(b):return mixed(combine(b,*parts.values()) if parts else b)
        if self.gear==5 and self.traversal and not self.new_driving:
            self.replay_vehicle={}
            for preset,alt in self.fifth_texture.values.items():
                b=(0,alt,pick,round(pick*.20))
                if terrain is not None:b=combine(b,terrain)
                self.replay_vehicle[preset]=finish(b)
        return finish(base)

def self_test():
    v=Vehicle();assert v.motor(0)==(0,0,0,0);v.mode(True)
    def state(n,x,t,k='a'):return v.update({'type':'state','name':n,'value':x,'context':k},t)
    def step(t,rpm=.8,gear=1,contact=1):
        for n,x in [('rpm',rpm),('gear',gear),('contact_candidate',contact)]:state(n,x,t)
        return v.motor(t)
    for i in range(30):out=step(1+i*.05)
    assert v.gear==1 and out==(0,0,0,0) and v.last_wake==1
    for i in range(40):out=step(3+i*.05,gear=4)
    assert 35<=out[1]<=45 and out[0]==0
    # Grounded road bump alone is silent; a real telemetry-confirmed loss works even after sparse health polling.
    state('health',1,5);v.update({'type':'graph','name':'OnCollisionImpactUnderside','eligible':True,'player_context':True},5)
    assert 'collision' not in v.pulses
    step(46);state('health',.75,46,'other');v.update({'type':'vehicle_telemetry','id':2,'eligible':True},46)
    out=step(46.09);assert out[0]==0 and out[2]>=90
    # Zero wheel contact mutes all playback, then collision waits for landing.
    for i in range(6):out=step(46.2+i*.04,contact=0)
    assert v.airborne and out==(0,0,0,0)
    state('health',.6,46.43);v.update({'type':'vehicle_telemetry','id':2,'eligible':True},46.43)
    assert step(46.5,contact=0)==(0,0,0,0)
    for i in range(5):out=step(46.55+i*.04)
    assert not v.airborne and all(x>0 for x in out),out
    seq=v.pulses['collision'][1]
    assert sum(p[0] for p in seq)==1800
    assert all(all(0<=m<=100 for m in p[1:]) for p in seq)
    assert seq[4][3]==seq[0][3]==100 and seq[-1][3]<seq[4][3]
    # Landing is layered with an active boost pulse and high gear.
    v.pulse('boost',BOOST,46.8,0)
    out=step(46.82,gear=5);impact=segment(seq,46.82-v.pulses['collision'][0]);assert all(x>=y for x,y in zip(out,impact)),(out,impact)
    assert max(out)<=100 and overlay((10,40,0,0),(0,50,80,100))==(10,70,80,100)
    assert seq[4][1:]==(100,100,100,100)
    # New airborne period cancels a lingering landing.
    for i in range(4):out=step(47+i*.04,contact=0)
    assert v.airborne and out==(0,0,0,0) and 'collision' not in v.pulses
    # Delayed damage reading within the landing correlation window.
    v.mode(False);v.mode(True)
    state('health',1,48)
    for i in range(5):step(48+i*.04,contact=0)
    v.update({'type':'vehicle_telemetry','id':2,'eligible':True},48.2)
    for i in range(5):step(48.22+i*.04)
    assert 'collision' not in v.pulses
    state('health',.9,48.51)
    out=step(48.60)
    assert 'collision' in v.pulses and all(x>0 for x in out)
    v.mode(False);assert v.motor(50)==(0,0,0,0);v.mode(True)
    for i in range(20):
        t=51+i*.05;v.update({'type':'input','lt':200,'rt':200},t);out=step(t,rpm=.5,gear=2)
    assert v.rev_active is not None and out[0]==out[1] and all(50<=x<=100 for x in out)
    v.mode(False);v.mode(True)
    for i in range(50):
        t=55+i*.05;v.update({'type':'input','lt':0,'rt':180},t);out=step(t,rpm=.7,gear=1)
    assert 20<=out[1]<=40 and 0<out[2]<=14 and out[0]==0, out
    for i in range(40):out=step(58+i*.05,gear=2)
    assert out==(0,0,0,0),out
    for g,low,high in [(4,35,45),(5,30,80),(6,45,50)]:
        for i in range(50):out=step(61+g*3+i*.05,gear=g)
        assert low<=out[1]<=high and out[0]==0 and out[2:]==(0,0),(g,out)
    # Distinguish a sustained no-damage jump from a short contact loss.
    v.mode(False);v.mode(True)
    for i in range(25):step(90+i*.05,gear=2)
    for i in range(3):step(92+i*.04,gear=2,contact=0)
    for i in range(7):step(92.12+i*.04,gear=2)
    assert 'landing_small' not in v.pulses
    for i in range(12):step(94+i*.04,gear=2,contact=0)
    assert v.airborne
    for i in range(6):out=step(94.48+i*.04,gear=2)
    assert 'landing_small' in v.pulses and out[:2]==(0,0) and out[2]>0,out
    assert sum(p[0] for p in v.pulses['landing_small'][1])==480
    v.mode(False);v.mode(True);v.speed_feedback=True
    for i in range(160):
        t=97+i*.05;v.update({'type':'motion_speed_candidate','value':47,'context':'a'},t);out=step(t,gear=5)
    assert 10<=out[1]<=30 and out[0]==0,out
    for i in range(30):out=step(106+i*.05,gear=5)
    assert 10<=out[1]<=30,out
    # Boost cannot overwrite speed feedback on RT; both main motors reach maximum.
    v.pulse('boost',BOOST,108,0)
    baseline=v.rpm_level
    out=step(108.05,gear=5)
    assert out[2:]==(100,100) and out[0]==0 and out[1]>0,(out,baseline)
    # Low gear RPM sample gap with live contact/gear/input: no restart of rev phase.
    v.mode(False);v.mode(True)
    for i in range(25):
        t=110+i*.05;v.update({'type':'input','lt':255,'rt':255},t);out=step(t,rpm=.9,gear=1)
    started=v.rev_active;assert started is not None
    for i in range(25):
        t=111.25+i*.05;v.update({'type':'input','lt':255,'rt':255},t);state('gear',1,t);state('contact_candidate',1,t);out=v.motor(t)
        assert v.rev_active==started and min(out)>=50,(t,out)
    v.update({'type':'input','lt':0,'rt':0},112.51);state('gear',1,112.51);state('contact_candidate',1,112.51);v.motor(112.51);assert v.rev_active is None
    # No new pulse for underside bumps, but attributed body contacts get a provisional main-only layer.
    step(114,gear=1);assert v.update({'type':'graph','name':'OnCollisionImpact','eligible':True,'player_context':True},114)=='body_contact_candidate'
    out=v.motor(114.01);assert out[0]==0 and out[2]>=48 and out[3]>=40
    assert sum(x[0] for x in landing_profile(.06) if x[3:]==(100,100))==650
    assert sum(x[0] for x in BOOST if x[3:]==(100,100))==425
    # Startup mode skips false engine awakening; reverse is left-trigger gated.
    v.mode(False);v.update({'type':'mode','driving':True,'bootstrap':True},120)
    for i in range(30):
        t=120+i*.05;v.update({'type':'input','lt':220,'rt':0},t);out=step(t,gear=-1)
    assert v.gear==-1 and 0<out[0]<=12 and out[1]==0 and 0<out[2]<=16 and 'wake' not in v.pulses,out
    for i in range(35):
        t=122+i*.05;v.update({'type':'input','lt':0,'rt':0},t);out=step(t,gear=-1)
    assert out==(0,0,0,0),out
    for i in range(25):
        t=124+i*.05;v.update({'type':'input','lt':200,'rt':0},t);out=step(t,gear=-1,contact=0)
    assert out==(0,0,0,0),out
    v.update({'type':'mode','driving':False},126);assert not v.driving
    # Real entry, neutral triggers and rising native RPM -> one automatic roar.
    v.update({'type':'mode','driving':True},130)
    for i in range(52):
        t=130+i*.05;v.update({'type':'input','lt':0,'rt':0},t);step(t,rpm=0,gear=1)
    for i in range(8):
        t=132.6+i*.05;v.update({'type':'input','lt':0,'rt':0},t);out=step(t,rpm=.46,gear=1)
    assert v.entry_roar_started and 'entry_roar' in v.pulses and out[2]>50,out
    # Driver takes over: roar stays a layer, pickup becomes active immediately.
    for i in range(8):
        t=133+i*.05;v.update({'type':'input','lt':0,'rt':200},t);out=step(t,rpm=.7,gear=1)
    assert v.pickup_level>0 and out[1]>0 and out[2]>40,out
    for i in range(50):
        t=133.4+i*.05;v.update({'type':'input','lt':0,'rt':0},t);out=step(t,rpm=.46,gear=1)
    assert 'entry_roar' not in v.pulses and v.entry_roar_started
    # Manual acceleration, missing fresh input, late revs and bootstrap cannot trigger roar.
    for start,bootstrap,manual,stale,delay in [(140,False,True,False,2.6),(150,False,False,True,2.6),(160,False,False,False,7),(175,True,False,False,2.6)]:
        v.mode(False);v.update({'type':'mode','driving':True,'bootstrap':bootstrap},start)
        if manual:v.update({'type':'input','lt':0,'rt':200},start+.2)
        for i in range(8):
            t=start+delay+i*.05
            if not stale:v.update({'type':'input','lt':0,'rt':0},t)
            step(t,rpm=.5,gear=1)
        assert not v.entry_roar_started and 'entry_roar' not in v.pulses,(start,v.pulses)
    # Actual damage without collision telemetry, repair and small repeated hits.
    v.mode(False);v.mode(True);v.wake_pending=False
    state('health',.8,185);step(185,gear=2)
    state('health',.6,185.01);out=step(185.10,gear=2)
    assert out[2]>=90 and out[0:2]==(0,0),out
    state('health',.599,185.12);out=step(185.20,gear=2)
    assert out[2]>=90,out
    state('health',.9,185.25);assert v.pending_collision is None
    assert sum(x[0] for x in damage_profile(.2))>sum(x[0] for x in damage_profile(.01))
    # Zero RPM while entering: timer proxy fires once, never after manual input.
    v.mode(False);v.update({'type':'mode','driving':True},186)
    for i in range(65):
        t=186+i*.05;v.update({'type':'input','lt':0,'rt':0},t);out=step(t,rpm=0,gear=0)
    assert v.entry_roar_started and v.roar_source=='entry_timer',out
    # Visual-only native effect cue; no health change required, and no duplicate with a real loss.
    v.mode(False);v.mode(True);v.wake_pending=False
    state('health',.9,200);step(200,gear=2)
    graph={'type':'graph','name':'PlayCollisionEffect','eligible':True,'player_context':True}
    assert v.update(graph,200.01)=='visual_impact_candidate'
    out=step(200.18,gear=2);assert 'visual_impact' in v.pulses and out[2]>=72
    step(202,gear=2);state('health',.8,202.01);v.update(graph,202.02)
    step(202.1,gear=2);step(202.2,gear=2);assert 'visual_impact' not in v.pulses
    # Stable fifth gear remains in its RPM band with noisy RPM and short dropout.
    v.mode(False);v.mode(True);v.wake_pending=False;v.speed_feedback=True
    for i in range(180):
        t=210+i*.05;v.update({'type':'motion_speed_candidate','value':43,'context':'a'},t);out=step(t,rpm=.2 if i%2 else .9,gear=5)
    assert 10<=out[1]<=30 and out[0]==0 and out[2:]==(0,0),out
    for i in range(12):
        t=219+i*.05;v.update({'type':'motion_speed_candidate','value':43,'context':'a'},t);state('gear',5,t);state('contact_candidate',1,t);out=v.motor(t);assert 10<=out[1]<=30 and out[0]==0 and out[2:]==(0,0),out
    # Gear shift is a distinct motor-only pause before sustained RPM resumes.
    for i in range(4):out=step(220+i*.05,gear=4)
    assert out[1]==0 and out[2]>0,out
    # Drift proxy requires steering and brake, not just normal steering.
    v.mode(False);v.mode(True);v.wake_pending=False;v.drift_feedback=True
    for i in range(30):
        t=225+i*.05;v.update({'type':'motion_speed_candidate','value':30,'context':'a'},t);v.update({'type':'input','lt':0,'rt':150,'steer':.8},t);out=step(t,gear=3)
    assert v.drift_level==0,out
    for i in range(30):
        t=227+i*.05;v.update({'type':'motion_speed_candidate','value':30,'context':'a'},t);v.update({'type':'input','lt':80,'rt':150,'steer':.8},t);out=step(t,gear=3)
    assert v.drift_level>.5 and out[2]>0,out
    assert step(229,gear=3,contact=0)==(0,0,0,0)
    # Sustained forward braking, actual measured stop, reverse and mode reset.
    v.mode(False);v.mode(True);v.wake_pending=False;v.drift_feedback=False
    for i in range(20):
        t=231+i*.05;v.update({'type':'motion_speed_candidate','value':30,'context':'a'},t);v.update({'type':'input','lt':0,'rt':100},t);step(t,gear=3)
    for i in range(30):
        t=232+i*.05;v.update({'type':'motion_speed_candidate','value':30-i*.75,'context':'a'},t);v.update({'type':'input','lt':210,'rt':0},t);out=step(t,gear=3)
        if i>5:assert v.braking and all(x>0 for x in out),(t,out)
    for i in range(16):
        t=233.5+i*.05;v.update({'type':'motion_speed_candidate','value':0,'context':'a'},t);v.update({'type':'input','lt':210,'rt':0},t);out=step(t,gear=1)
    assert not v.braking and v.brake_settle_at is None,(out,v.braking)
    for i in range(20):
        t=235+i*.05;v.update({'type':'motion_speed_candidate','value':7,'context':'a'},t);v.update({'type':'input','lt':210,'rt':0},t);out=step(t,gear=-1)
    assert v.gear==-1 and not v.braking and v.brake_strength==0 and out[1]==0,out
    v.mode(False);assert not v.braking and v.health is None and not v.pulses
    v.mode(False);assert packet(v.motor(240))==bytes([3,15,0,0,0,0,0,0,0]);print('Self-tests passed: wake, first-gear pickup, graded RPM, sparse damage, air mute/landing, rev gap, boost layering, body contact, automatic entry roar and shutdown.')

class GameplayMixer:
    """Single output owner. Combat is active on foot, vehicle effects while driving."""
    kinds=frozenset(('combat_event','combat_move','parry_progress','unblockable_icon'))
    def __init__(self):
        self.driving=False;self.enabled=True;self.telegraph_intensity="high";self.clear()
    def clear(self):
        self.pulse=Pulse();self.telegraph=Telegraph();self.mixer=Mixer()
    def mode(self,driving):
        if self.driving!=driving:
            self.driving=driving;self.clear()
    def toggle(self):
        self.enabled=not self.enabled;self.clear();return self.enabled
    def update(self,o,received,now):
        if self.driving or not self.enabled:return 'combat_inactive'
        k=o['type']
        if k=='combat_event':
            name=o['name']
            if name in LOG_ONLY or name in CAMERA_EVENTS or name not in PROFILES:return 'observe_only'
            result=self.pulse.offer(name,received,now)
            if result=='start' and name in ('ply.counter.ready','ply.limb_breaking_counter.ready','ply.counter.executed'):
                self.telegraph.cancel(now)
            return result
        if k=='combat_move':
            m=MOVE_MAP.get(o['move_id']);return self.pulse.offer(m[1],received,now) if m else 'observe_only'
        if k=='parry_progress':
            if self.ready_active(now):
                if now-received<self.telegraph.TTL and received>=self.telegraph.last:
                    self.telegraph.last=received;self.telegraph.remaining=o['remaining']
                return 'parry_blocked_ready'
            self.telegraph.update(o['remaining'],received,now);return self.telegraph.decision
        if k=='unblockable_icon':return 'unblockable_update' if self.telegraph.update_red(received,now) else 'stale'
        return 'observe_only'
    def ready_active(self,now):
        return bool(not self.driving and self.enabled and self.pulse.active and self.pulse.active[0]=='counter_ready' and now<self.pulse.until)
    def normal_icon_overlay(self,now):
        # Normal warning is a trigger-only overlay; leave red and priority pulses alone.
        return bool(self.telegraph_intensity!="off" and not self.driving and self.enabled and self.telegraph.active(now)
                    and not self.telegraph.red_active(now)
                    and not (self.pulse.active and now<self.pulse.until and
                             self.pulse.active[0] in ('counter_ready','limb_ready','counter_hit','critical')))
    def motor(self,now,vehicle_levels,combat_intensity="default"):
        if self.driving:return vehicle_levels
        if not self.enabled:return (0,0,0,0)
        self.pulse.tick(now,self.mixer.set_base)
        self.mixer.tick(now,self.telegraph,self.pulse,lambda *a:None,combat_intensity,self.telegraph_intensity)
        return self.mixer.last[:4]

def merged_self_test():
    g=GameplayMixer()
    assert g.update({'type':'combat_move','move_id':0},10,10)=='start'
    assert g.motor(10,(0,0,0,0))==(0,0,12,68)
    g.mode(True)
    assert g.update({'type':'combat_move','move_id':1},10.01,10.01)=='combat_inactive'
    assert g.motor(10.02,(12,20,30,40))==(12,20,30,40)
    g.mode(False)
    assert g.motor(10.03,(12,20,30,40))==(0,0,0,0)
    assert g.update({'type':'parry_progress','remaining':1},11,11)=='parry_start'
    assert g.motor(11.06,(0,0,0,0))==(40,40,0,0)
    g.mode(True);g.mode(False)
    assert g.motor(11.01,(0,0,0,0))==(0,0,0,0)
    assert g.update({'type':'unblockable_icon'},12,12)=='unblockable_update'
    assert g.motor(12,(0,0,0,0))==(100,100,0,0)
    assert g.toggle() is False and g.motor(12.01,(0,0,0,0))==(0,0,0,0)
    assert g.toggle() is True and g.motor(12.02,(0,0,0,0))==(0,0,0,0)
    print('Combined tests passed: mode transitions, no stale combat on entry/exit, telegraphs, manual combat toggle.')

class HapticArbiter:
    """Combat keeps origin arbitration; vehicles mix current native/custom with bounded headroom."""
    NATIVE_TTL=.50
    STATUS_TTL=.45
    def __init__(self,native_only=False,origin_proxy=False,native_intensity="default",custom_intensity="default",combat_intensity="default",telegraph_intensity="high",fifth_gear_intensity="default",vehicle_intensity="default"):
        self.vehicle_intensity=vehicle_intensity;self.telegraph_intensity=telegraph_intensity;self.fifth_gear_intensity=fifth_gear_intensity;self.native_intensity=native_intensity;self.custom_intensity=custom_intensity;self.combat_intensity=combat_intensity;self.driving=False
        self.origin_proxy=origin_proxy;self.origin=NativeOrigin();self.proxy_scope=True
        self.raw_native=(0,0);self.native=(0,0,0,0);self.native_at=-math.inf;self.status_at=-math.inf
        self.count=0;self.live=False;self.fault=None;self.native_only=native_only
        self.owner='waiting';self.suppressed=0;self.ready_body_passthrough=False;self.icon_body_claim=None;self.telegraph_reserved=False
    def update(self,o,received,claim=False,driving=False):
        if o['type'] not in ('native_request','arbiter_status'):return []
        self.live=bool(o['live']);self.fault=o.get('fault');self.status_at=received
        count=int(o['count'])
        if count<self.count:return []
        if o['type']=='native_request' and self.owner=='custom' and not driving:self.suppressed+=1
        self.count=count;self.raw_native=(int(o['left']),int(o['right']))
        self.native=(0,0,round(clamp(o['left'],0,65535)*100/65535),round(clamp(o['right'],0,65535)*100/65535))
        self.native_at=received-o['age_ms']/1000 if o['age_ms'] is not None else -math.inf
        if self.origin_proxy and count and math.isfinite(self.native_at):
            return self.origin.observe(int(o['left']),int(o['right']),count,self.native_at,claim,driving,o['type'])
        return []
    def native_levels(self,now):
        return scale_native(self.native,self.native_intensity,self.driving) if now-self.native_at<=self.NATIVE_TTL else (0,0,0,0)
    def peak_accent(self,output,native,allowed,protect_triggers=False):
        # Only a delivered, doubled native body peak earns trigger accompaniment.
        # Never let the new layer override a custom warning or protected silence.
        if protect_triggers or not mad_active(self.native_intensity,self.driving):return output
        if not any(allowed[i] and native[i+2]==100 and output[i+2]==100 for i in range(2)):return output
        return (max(output[0],30),max(output[1],30),output[2],output[3])
    def custom_levels(self,custom):
        custom=scale_custom(custom,self.custom_intensity)
        return scale_vehicle(custom,self.vehicle_intensity) if self.driving else custom
    def hybrid(self,now,custom,claim):
        native=self.native_levels(now)
        custom=self.custom_levels(custom)
        if self.driving:
            return self.peak_accent(overlay(custom,native),native,(True,True)),"vehicle_mix"
        if self.ready_body_passthrough and self.proxy_scope:
            return (custom[0],custom[1],native[2],native[3]),'ready_native_body'
        if self.icon_body_claim is not None and self.proxy_scope:
            # Arbitrate body motors as if no normal icon existed. In particular,
            # the overlay must not defeat a custom pulse's protected silent segment.
            body=(0,0,custom[2],custom[3])
            if self.origin_proxy:out,owner=self.origin.mix(native,body,self.icon_body_claim)
            else:out,owner=(body,'custom') if self.icon_body_claim else (native,'native')
            return (custom[0],custom[1],out[2],out[3]),'icon+'+owner
        if self.origin_proxy and self.proxy_scope:
            out,owner=self.origin.mix(native,custom,claim)
            admitted=self.origin.state=='admitted'
            allowed=tuple(admitted and (not claim or (any(custom) and not custom[i])) for i in (2,3))
        else:
            out,owner=(tuple(custom),'custom') if claim else (native,'native')
            allowed=(not claim,not claim)
        protect=self.telegraph_reserved or bool(custom[0] or custom[1])
        return self.peak_accent(out,native,allowed,protect),owner
    def decide(self,now,custom,claim):
        if self.fault or not self.live or now-self.status_at>self.STATUS_TTL or not self.count:
            self.owner='waiting';return (0,0,0,0)
        if self.native_only:
            self.owner='native';native=self.native_levels(now);return self.peak_accent(native,native,(True,True))
        output,self.owner=self.hybrid(now,custom,claim);return output

def combat_origin_claim(now,g):
    if g.driving or not g.enabled:return False
    if g.ready_active(now):return False # only triggers claimed; new native body origins admitted
    return bool((g.pulse.active and now<g.pulse.until) or g.telegraph.red_active(now))

def custom_claim(now,levels,g,v):
    if any(levels):return True
    # Explicitly protect quiet segments, not only nonzero samples.
    if not g.driving and g.enabled:
        return bool(g.pulse.active and now<g.pulse.until)
    if g.driving:
        contacts=v.readings('contact_candidate',now,.20)
        if v.traversal and contacts and (v.airborne or statistics.median(contacts)<=.001):return True
        if v.traversal and v.brake_settle_at is not None and now-v.brake_settle_at<.42:return True
        return any(segment(seq,now-t) is not None for t,seq in v.pulses.values())
    return False

def arbiter_self_test():
    a=HapticArbiter(origin_proxy=False)
    def native(l,r,t,count,age=0,kind='native_request',live=True,fault=None):
        a.update(dict(type=kind,left=l,right=r,count=count,age_ms=age,live=live,fault=fault),t)
    assert a.decide(0,(50,50,50,50),True)==(0,0,0,0)
    native(65535,32768,1,1)
    assert a.decide(1,(0,0,0,0),False)==(0,0,100,50)
    assert a.decide(1.01,(17,23,31,42),True)==(17,23,31,42)
    native(65535,65535,1.02,2)
    assert a.decide(1.03,(0,0,0,0),True)==(0,0,0,0)
    native(0,0,1.04,3)
    assert a.decide(1.05,(0,0,0,0),False)==(0,0,0,0)
    native(13107,65535,1.06,4)
    assert a.decide(1.07,(0,0,0,0),False)==(0,0,20,100)
    a.native_only=True
    assert a.decide(1.08,(90,90,90,90),True)==(0,0,20,100)
    native(13107,65535,1.7,4,640,'arbiter_status')
    assert a.decide(1.71,(0,0,0,0),False)==(0,0,0,0)
    a.native_only=False
    assert a.decide(2.2,(90,90,90,90),True)==(0,0,0,0)
    native(0,0,2.3,5,0,'arbiter_status',False,'timeout')
    assert a.decide(2.3,(100,100,100,100),True)==(0,0,0,0)
    g=GameplayMixer();v=Vehicle()
    g.pulse.offer('ply.counter.executed',3,3)
    g.motor(3.07,(0,0,0,0));assert custom_claim(3.07,(0,0,0,0),g,v)
    g.motor(4,(0,0,0,0));assert not custom_claim(4,(0,0,0,0),g,v)
    print('Arbiter tests passed: exclusive priority, zero gaps, latest-state resume, bypass, stale/failed hook mute.')


# Capture-only telemetry: never calls HID or changes the Arbiter's ownership.
# Internal motor order is LT, RT, left body, right body, all in percent.
def capture_tracks(arb,now,custom,claim):
    ready=bool(arb.live and not arb.fault and arb.count and now-arb.status_at<=arb.STATUS_TTL)
    native=arb.native_levels(now) if ready else (0,0,0,0)
    hybrid=arb.hybrid(now,custom,claim)[0] if ready else (0,0,0,0)
    return ready,tuple(native),arb.custom_levels(custom),tuple(hybrid)

class CaptureTake:
    def __init__(self,base,t0):
        self.base=base;self.t0=t0;self.f=None;self.take=0;self.input=None
        self.last=None;self.last_sample=-math.inf;self.start=0.;self.path=None;self.native_policy='legacy'
    def __enter__(self):return self
    def __exit__(self,*exc):self.stop(time.monotonic(),'exit' if exc[0] is None else 'exception')
    def emit(self,record):
        self.f.write(json.dumps(record,separators=(',',':'))+'\n')
    def clock(self,now):return {'t_us':max(0,round((now-self.start)*1000000)),'host_ms':round((now-self.t0)*1000)}
    def begin(self,now):
        self.take+=1;self.start=now;self.last=None;self.last_sample=-math.inf
        self.path=self.base.with_name(self.base.stem+f'_take{self.take:02d}.haptics.jsonl')
        self.f=self.path.open('x',encoding='utf-8',buffering=65536)
        self.emit({'type':'capture_start','schema':2,**self.clock(now),'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'motor_order':['lt','rt','left_body','right_body'],'motor_units':'percent','pressure_units':'raw_0_255','sync':'continuous_host_clock_obs_sidecar','tracks':['native','custom','hybrid','commanded'],'source_log':self.base.name,'native_policy':self.native_policy})
        self.f.flush();print('CAPTURE START:',self.path,flush=True)
    def stop(self,now,reason='hotkey'):
        if self.f is None:return
        try:
            self.emit({'type':'capture_end',**self.clock(now),'reason':reason});self.f.flush()
        finally:self.f.close();self.f=None
        print('CAPTURE END:',self.path,flush=True)
    def input_update(self,o,received):
        self.input=(received,int(o['lt']),int(o['rt']))
    def sample(self,now,arb,custom,claim,commanded,driving):
        if self.f is None:return
        ready,native,custom,hybrid=capture_tracks(arb,now,custom,claim)
        pressure=self.input[1:] if self.input and now-self.input[0]<.18 else (None,None)
        state=(ready,native,custom,hybrid,tuple(commanded),pressure,arb.owner,arb.native_only,bool(driving),bool(claim))
        # Log changes immediately at loop resolution; unchanged samples at >=8ms.
        if state==self.last and now-self.last_sample<.008:return
        self.emit({'type':'frame',**self.clock(now),'ready':ready,'native':native,'custom':custom,'hybrid':hybrid,'commanded':commanded,'pressure':pressure,'owner':arb.owner,'native_only':arb.native_only,'driving':bool(driving),'claim':bool(claim)})
        self.last=state;self.last_sample=now


def capture_self_test():
    a=HapticArbiter(True,origin_proxy=False);a.update(dict(type='native_request',left=65535,right=32768,count=1,age_ms=0,live=True,fault=None),1.)
    before=(a.owner,a.native_only,a.suppressed)
    assert capture_tracks(a,1.01,(10,20,30,40),True)==(True,(0,0,100,50),(10,20,30,40),(10,20,30,40))
    assert capture_tracks(a,1.02,(0,0,0,0),True)[3]==(0,0,0,0)
    assert capture_tracks(a,1.03,(0,0,0,0),False)[3]==(0,0,100,50)
    assert capture_tracks(a,2.,(10,20,30,40),True)[3]==(0,0,0,0)
    assert before==(a.owner,a.native_only,a.suppressed)
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        base=pathlib.Path(d)/'test.jsonl'
        with CaptureTake(base,1.) as c:
            c.begin(1.01);c.input_update({'lt':90,'rt':210},1.01);c.sample(1.02,a,(10,20,30,40),True,(0,0,100,50),False);c.stop(1.03);path=c.path
        rows=[json.loads(line) for line in path.read_text().splitlines()]
        assert [r['type'] for r in rows]==['capture_start','frame','capture_end']
        assert rows[1]['pressure']==[90,210] and rows[1]['t_us']==10000
        assert rows[1]['commanded']==[0,0,100,50] and rows[1]['hybrid']==[10,20,30,40]
    print('Capture tests passed: independent tracks, quiet claims, stale route, no ownership mutations, file round-trip.')


def main(status_callback=None, stop_event=None, settings_override=None, diagnostics=False, settings_queue=None,backend_override=None, trigger_fallback=False):
    import contextlib, sys
    from observation import Publisher, snapshot
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--self-test',action='store_true');ap.add_argument('--backend',choices=('auto','hid','x1nput','x1nput-usb','x1nput-bluetooth','minput','minput-xinput','minput-sdl'),default='x1nput',help='X1nput-style direct USB/Bluetooth; hid forces legacy Bluetooth');ap.add_argument('--obs-port',type=int,default=4455);ap.add_argument('--vehicle-audit',action='store_true',help='Log observed vehicle object candidates for attribution testing');ap.add_argument('--effect-probe',action=argparse.BooleanOptionalAction,default=False,help='Observe candidate effect spawner lifecycle; no playback');ap.add_argument('--motion-probe',action='store_true',help='Observe candidate speed/drift values, may add overhead');ap.add_argument('--speed-feedback',action=argparse.BooleanOptionalAction,default=True,help='Experimental gear 5+ speed intensity; adds velocity hooks');ap.add_argument('--drift-feedback',action='store_true',help='Experimental speed/steering/braking drift proxy; not verified slip');ap.add_argument('--experimental-terrain',action='store_true');ap.add_argument('--observe-native',action='store_true');ap.add_argument('--native-only',action='store_true',help='Route native only; F12 toggles custom priority');ap.add_argument('--legacy-native',action='store_true',help='Compare with Developer 04 native handovers');ap.add_argument("--native-intensity",choices=NATIVE_OPTIONS);ap.add_argument("--new-haptics-intensity",choices=tuple(CUSTOM_GAINS));ap.add_argument("--combat-intensity",choices=COMBAT_OPTIONS);ap.add_argument("--telegraph-intensity",choices=TELEGRAPH_OPTIONS);ap.add_argument("--fifth-gear-intensity",choices=FIFTH_OPTIONS);ap.add_argument("--vehicle-intensity",choices=OPTIONS["vehicle_intensity"]);ap.add_argument("--diagnostics",action="store_true");args=ap.parse_args([] if status_callback else None)
    if args.self_test:self_test();combat_self_test();merged_self_test();arbiter_self_test();capture_self_test();return
    if backend_override is not None:args.backend=backend_override
    config_path=settings_path();settings=load_settings(config_path) if settings_override is None else dict(settings_override)
    diagnostics=diagnostics or args.diagnostics
    if diagnostics:args.effect_probe=True
    if args.telegraph_intensity is not None:settings["telegraph_intensity"]=args.telegraph_intensity
    if args.fifth_gear_intensity is not None:settings["fifth_gear_intensity"]=args.fifth_gear_intensity
    if args.vehicle_intensity is not None:settings["vehicle_intensity"]=args.vehicle_intensity
    if args.native_intensity is not None:settings["native_intensity"]=args.native_intensity
    if args.new_haptics_intensity is not None:settings["custom_intensity"]=args.new_haptics_intensity
    if args.combat_intensity is not None:settings["combat_intensity"]=args.combat_intensity
    import frida,ctypes,os
    if args.observe_native:ap.error("Testing requires the normal Arbiter")
    from output_route import choose, GuardedOutput
    from minput import project as project_hardware
    key=ctypes.windll.user32.GetAsyncKeyState;key.argtypes=[ctypes.c_int];key.restype=ctypes.c_short;was_down=False
    p=None;route=None;last_input_stamp=None;last_input_error=None;q=queue.Queue(256);detached=threading.Event();overflow=threading.Event();v=Vehicle(args.experimental_terrain,args.speed_feedback,args.drift_feedback);session=script=None;opened=False;g=GameplayMixer();last_write=0;last_levels=(0,0,0,0);warn=False;arb=HapticArbiter(args.native_only,not args.legacy_native,**settings);last_beat=0.;installed=False;last_owner='waiting';ready_at=None
    path=config_path.with_name('Arbiter_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.jsonl')
    t0=time.monotonic();last_flush=t0;last_tuning_log=-math.inf
    g.telegraph_intensity=arb.telegraph_intensity;v.fifth_gear_intensity=arb.fifth_gear_intensity
    pressure=None;capture_active=False
    from diagnostics import DiagnosticLog
    with DiagnosticLog(path,diagnostics) as f, Publisher() as publisher:
        def log(o):f.record(o,t0)
        def status(text):
            if status_callback:status_callback(text)
            print(text,flush=True)
        log({'type':'developer_config','build':'1.0.1-hotfix','native_policy':'legacy' if args.legacy_native else 'combat_origin_proxy','speed_feedback':args.speed_feedback,'effect_probe':args.effect_probe,'motion_probe':args.motion_probe,'vehicle_audit':args.vehicle_audit,'backend_preference':args.backend,'intensity':settings,'vehicle_mix':'headroom'})
        print('ARBITER 1.0 | Native policy:', 'LEGACY' if args.legacy_native else 'COMBAT ORIGIN PROXY',flush=True)
        print('Intensity: native',arb.native_intensity,'| new haptics',arb.custom_intensity,'| combat',arb.combat_intensity,'| Ctrl+F9 / Ctrl+F10 / Ctrl+F11 cycle live.',flush=True)
        def recv(m,data):
            try:q.put_nowait((time.monotonic(),m.get('payload') if m.get('type')=='send' else [{'type':'frida_error','message':m}]))
            except queue.Full:overflow.set()
        def write(levels):
            started=time.monotonic()
            with p.lock:
                actual=p.write(project_hardware(levels,route.channels,trigger_fallback));name=route.name
            log({'type':'controller_write','backend':name,'motors':actual,'requested':levels,'write_ms':round((time.monotonic()-started)*1000,3)})
            return actual
        try:
            route,failures=choose(args.backend)
            opened=True
            from minput import label, identities, enumerate_hid
            try:devices=enumerate_hid();identity=getattr(route,'minput_identity',label(devices));profiles=identities(devices)
            except Exception:identity='HID identity unavailable';profiles=[]
            if status_callback:status_callback('DEVICE:'+identity)
            log({'type':'minput_recognition','identity':identity,'profiles':profiles,'backend':route.name,'api_channels':route.channels})
            p=GuardedOutput(route)
            seen_generation=0
            log({'type':'controller_backend','backend':route.name,'preference':args.backend,'startup_route_failures':failures,'route_details':getattr(route,'details',None)})
            status('Controller: '+route.name+' | Connecting to Mad Max')
            print('NATIVE ORIGIN PROXY:', 'ON (combat only)' if arb.origin_proxy else 'OFF (legacy)', '| Developer probes:', args.effect_probe,args.speed_feedback,flush=True)
            log({'type':'developer_configuration','origin_proxy':arb.origin_proxy,'speed_feedback':args.speed_feedback,'effect_probe':args.effect_probe})
            if failures:print('Direct Bluetooth route unavailable; fallback selected:',route.name,flush=True)
            session=frida.attach('MadMax.exe');session.on('detached',lambda *a:detached.set());script=session.create_script(JS.replace('__COMBAT_EVENTS__',json.dumps(list(PROFILES)+list(LOG_ONLY))).replace('__MOTION_PROBE__','true' if args.motion_probe or args.speed_feedback or args.drift_feedback else 'false').replace('__DRIFT_PROBE__','true' if args.motion_probe else 'false').replace('__DRIFT_FEEDBACK__','true' if args.drift_feedback else 'false').replace('__VEHICLE_AUDIT__','true' if args.vehicle_audit else 'false').replace('__EFFECT_PROBE__','true' if args.effect_probe else 'false').replace('__ARBITER__','false' if args.observe_native else 'true'));script.on('message',recv);script.load()
            print(('Native observation ONLY. Native rumble ON.' if args.observe_native else 'HAPTIC ARBITER ALPHA. Native rumble ON. F12 native-only/custom-priority toggle.')+' Object identity detection experimental; F7 reports occupancy status (no bypass). F5 marks manual checkpoint reload (does not reload); F1 toggles combat; F8 toggles traversal; Ctrl+C stops.',flush=True)
            marker_keys={0x71:'npc_nearby',0x72:'other_vehicle',0x73:'drift',0x75:'screen_crack',0x74:'checkpoint_manual_reload',0x78:'harpoon',0x79:'terrain',0x7A:'collision'};marker_down={};capture_down=False
            status('Waiting for game identity | Diagnostics '+('ON' if diagnostics else 'OFF'))
            while not detached.is_set() and not (stop_event and stop_event.is_set()):
                if overflow.is_set():raise RuntimeError('Queue overflow; stopping.')
                try:
                    received,batch=q.get(timeout=.004)
                    for o in batch:
                        now=time.monotonic();kind=o.get('type');decision='observe_only'
                        if kind=='frida_error':log(o);raise RuntimeError('Frida hook error')
                        if kind=='arbiter_installed':installed=True;ready_at=now;print('ARBITER INSTALLED:',o['module'],flush=True)
                        if kind in ('native_request','arbiter_status'):
                            arb.ready_body_passthrough=g.ready_active(now)
                            first=arb.count==0
                            for event in arb.update(o,received,combat_origin_claim(now,g),g.driving):
                                log({**event,'native_count':arb.count,'game_ms':o.get('ms'),'observed_host_ms':round((received-t0)*1000,3),'custom_event':g.pulse.active[0] if g.pulse.active and now<g.pulse.until else None})
                            if first and arb.count:status('Game connected | Native route confirmed | '+route.name)
                            if arb.fault:log(o);raise RuntimeError('Arbiter failed open: '+str(arb.fault))
                        if publisher.attached and kind in ('input','capture_input'):pressure=(received,int(o['lt']),int(o['rt']))
                        if kind=='capture_input':decision='capture_only'
                        elif kind in ('native_request','arbiter_status','arbiter_installed'):decision='arbiter'
                        elif kind in g.kinds:decision=g.update(o,received,now)
                        elif kind=='mode' or now-received<.16:
                            decision=v.update(o,now)
                            if kind=='mode':g.mode(v.driving);arb.driving=g.driving
                        log({**o,'decision':decision})
                        if decision in ('mode','boost_start','harpoon_launch_candidate','harpoon_launch','harpoon_attach','harpoon_retract','harpoon_detach'):print(decision,o.get('name',o.get('phase','')),flush=True)
                        if kind=='hook_error':print(o,flush=True)
                        if kind=='ready':print('READY: binding records verified; waiting for player identity.',flush=True)
                except queue.Empty:pass
                now=time.monotonic()
                if capture_active!=publisher.attached:
                    capture_active=publisher.attached;pressure=None
                    script.post({'type':'capture-state','enabled':capture_active})
                if not args.observe_native:
                    if now-last_beat>=.10:script.post({'type':'arbiter-heartbeat'});last_beat=now
                    if installed and now-ready_at>8 and not arb.count:raise RuntimeError('No native XInput requests observed: verify native vibration ON and controller index 0.')
                    if arb.count and now-arb.status_at>arb.STATUS_TTL:raise RuntimeError('Arbiter status lost; stopping controller output.')
                if p.fault:raise RuntimeError(p.fault)
                if hasattr(route,'generation'):
                    with p.lock:
                        events=route.events[:];route.events.clear();generation=route.generation
                        if generation!=seen_generation:last_levels=p.last;seen_generation=generation
                    for event in events:
                        log({'type':'controller_transport',**event});status('Controller: '+str(event['backend'])+' | '+str(event['reason']))
                        if status_callback:
                            try:status_callback('DEVICE:'+label(enumerate_hid()))
                            except Exception:pass
                # Independent controller inputs are diagnostic only; game input still drives traversal.
                if p.input_error!=last_input_error:
                    last_input_error=p.input_error
                    log({"type":"controller_input_status","error":last_input_error})
                reading=p.input
                if reading and reading[0]!=last_input_stamp:
                    last_input_stamp=reading[0]
                    log({'type':'controller_input','backend':route.name,'sample_host_ms':round((reading[0]-t0)*1000), 'state':reading[1]})
                bypass=bool(key(0x7B)&0x8000)
                if bypass and not marker_down.get(0x7B,False):
                    arb.native_only=not arb.native_only;log({'type':'arbiter_bypass','native_only':arb.native_only});print('Arbiter:', 'NATIVE ONLY' if arb.native_only else 'CUSTOM PRIORITY',flush=True)
                marker_down[0x7B]=bypass
                if now-last_flush>=1:
                    f.flush();last_flush=now
                down=bool(key(0x77)&0x8000)
                if down and not was_down:
                    on=v.toggle();print('Traversal feedback:', 'ON' if on else 'OFF',flush=True);log({'type':'traversal_toggle','enabled':on})
                was_down=down
                combat_down=bool(key(0x70)&0x8000)
                if combat_down and not marker_down.get(0x70,False):
                    on=g.toggle();log({'type':'combat_toggle','enabled':on});print('Combat feedback:', 'ON' if on else 'OFF',flush=True)
                marker_down[0x70]=combat_down
                arm=bool(key(0x76)&0x8000)
                if arm and not marker_down.get(0x76,False):
                    accepted=script.exports_sync.armoccupied();log({'type':'occupancy_query','detected':accepted});print('Occupancy detected:',accepted,flush=True)
                marker_down[0x76]=arm
                def apply_setting(attr,value):
                    if attr not in OPTIONS or value not in OPTIONS[attr]:return
                    setattr(arb,attr,value);setattr(g,'telegraph_intensity',arb.telegraph_intensity);setattr(v,'fifth_gear_intensity',arb.fifth_gear_intensity)
                    log({'type':'intensity_change','setting':attr,'value':value})
                    print('Intensity:',attr,value,flush=True)
                    if status_callback:status_callback('SETTING:'+attr+':'+value)
                if settings_queue is not None:
                    for _ in range(16):
                        try:attr,value=settings_queue.get_nowait()
                        except queue.Empty:break
                        apply_setting(attr,value)
                ctrl=bool(key(0x11)&0x8000)
                for vk,attr,choices in ((0x78,"native_intensity",NATIVE_OPTIONS),(0x79,"custom_intensity",CUSTOM_GAINS),(0x7A,"combat_intensity",COMBAT_OPTIONS)):
                    pressed=ctrl and bool(key(vk)&0x8000)
                    token=("intensity",vk)
                    if pressed and not marker_down.get(token,False):
                        value=cycle_setting(getattr(arb,attr),choices);apply_setting(attr,value)
                    marker_down[token]=pressed
                for vk,label in marker_keys.items():
                    pressed=bool(key(vk)&0x8000) and not (ctrl and vk in (0x78,0x79,0x7A))
                    if pressed and not marker_down.get(vk,False):log({'type':'marker','label':label});print('Marked:',label,flush=True)
                    marker_down[vk]=pressed
                if g.telegraph.expire(now):log({'type':'parry_phase','phase':'ended','reason':'refresh_timeout'})
                prior_source=getattr(v,'activity_source','none');prior_gear=v.gear;prior_rev=v.rev_active is not None;prior_air=v.airborne;prior_collision=v.last.get('collision');prior_wake=v.last_wake;prior_small=v.last.get('landing_small');prior_roar=v.last.get('entry_roar');prior_visual=v.last.get('visual_impact');prior_drift=v.drift_level>.05;prior_braking=v.braking;prior_settle=v.brake_settle_at;levels=g.motor(now,v.motor(now),arb.combat_intensity)
                if prior_source!=getattr(v,'activity_source','none'):log({'type':'activity_source','source':v.activity_source})
                if prior_braking!=v.braking:log({'type':'braking_state','active':v.braking,'gear':v.gear,'speed':v.brake_last_speed,'strength':v.brake_strength})
                if prior_settle!=v.brake_settle_at and v.brake_settle_at is not None:log({'type':'brake_settle'})
                if prior_visual!=v.last.get('visual_impact'):log({'type':'visual_impact_play'})
                if prior_drift!=(v.drift_level>.05):log({'type':'drift_proxy','active':v.drift_level>.05})
                if prior_air!=v.airborne:log({'type':'airborne','active':v.airborne})
                if prior_collision!=v.last.get('collision'):log({'type':'collision_play','profile':v.pulses.get('collision')})
                if prior_wake!=v.last_wake:log({'type':'wake_play'})
                if prior_small!=v.last.get('landing_small'):log({'type':'small_landing_play'})
                if prior_roar!=v.last.get('entry_roar'):log({'type':'entry_roar_play','source':v.roar_source})
                if v.gear!=prior_gear:log({'type':'stable_gear','value':v.gear})
                if prior_rev!=(v.rev_active is not None):log({'type':'rev_state','active':v.rev_active is not None})
                if not args.observe_native:
                    custom=levels;claim=custom_claim(now,custom,g,v);arb.driving=g.driving;arb.ready_body_passthrough=g.ready_active(now);arb.telegraph_reserved=bool(not g.driving and g.enabled and ((g.telegraph_intensity!="off" and g.telegraph.active(now)) or g.telegraph.red_active(now) or g.ready_active(now)));arb.proxy_scope=not g.driving and g.enabled;arb.icon_body_claim=combat_origin_claim(now,g) if g.normal_icon_overlay(now) else None;levels=arb.decide(now,custom,claim)
                    if diagnostics and now-last_tuning_log>=.05 and (g.driving or g.telegraph.active(now) or g.ready_active(now) or g.pulse.active or any(arb.native)):
                        log({'type':'tuning_state','gear':v.gear,'rpm_filtered':round(v.rpm,4),'activity_source':getattr(v,'activity_source','none'),'rpm_trigger':round(v.rpm_level,2),'fifth_peak':v.fifth_texture.active,'fifth_texture_output':v.fifth_texture.last,'fifth_conservative_kind':v.fifth_texture.conservative_kind,'fifth_full_available':v.fifth_texture.high_available,'fifth_elapsed':round(now-v.fifth_texture.conservative_start,3) if v.fifth_texture.conservative_start is not None else None,'native_intensity':arb.native_intensity,'custom_intensity':arb.custom_intensity,'combat_intensity':arb.combat_intensity,'combat_profile':g.pulse.active[0] if g.pulse.active else None,'mad_active':mad_active(arb.native_intensity,g.driving),'parry_phase':g.telegraph.phase,'remaining':g.telegraph.remaining,'parry_intensity':g.telegraph.value(now),'ready_active':g.ready_active(now),'custom':custom,'native':arb.native,'custom_scaled':arb.custom_levels(custom),'native_scaled':arb.native_levels(now),'output':levels});last_tuning_log=now
                    changed_owner=arb.owner!=last_owner
                    if changed_owner:
                        log({'type':'arbiter_owner','from':last_owner,'owner':arb.owner,'custom':custom,'native':arb.native,'output':levels,'native_count':arb.count,'suppressed_changes':arb.suppressed,'native_age_ms':round((now-arb.native_at)*1000,2) if math.isfinite(arb.native_at) else None,'claim':claim,'native_episode':arb.origin.episode,'native_episode_state':arb.origin.state});last_owner=arb.owner
                    # Only this writer talks to the device. Immediate handovers and zero edges;
                    # cap intermediate updates at 8ms and refresh the short HID lease every 25ms.
                    comparable=project_hardware(levels,route.channels,trigger_fallback)
                    if (arb.owner!='waiting' or any(last_levels)) and (changed_owner or (comparable!=last_levels and (not any(comparable) or now-last_write>=.008)) or (any(comparable) and now-last_write>=.025)):
                        last_levels=write(levels);last_write=now
                    p.refresh()
                    if publisher.attached:
                        with p.lock:commanded=tuple(p.last)
                        try:publisher.publish(snapshot(now,arb,g,v,custom,claim,commanded,pressure))
                        except Exception as e:publisher.attached=False;log({"type":"capture_fault","error":str(e)})
        except KeyboardInterrupt:pass
        except Exception as e:
            log({'type':'runtime_fault','error':str(e),'backend':route.name if route else None});raise
        finally:
            # Release output before the hook restores direct native writes.
            if opened and p is not None:
                try:p.close();log({'type':'controller_closed','backend':route.name,'fault':p.fault})
                except Exception as e:log({'type':'stop_error','error':str(e)})
            elif opened and route is not None:
                try:route.close()
                except Exception:pass
            if script:
                try:script.exports_sync.finish();script.unload()
                except Exception:pass
            if session:
                try:session.detach()
                except Exception:pass
            status('Arbiter stopped')
def universal_self_test():
    v=Vehicle(True,True);v.update({'type':'mode','driving':True,'reset':True,'bootstrap':True},0)
    def state(n,x,t):v.update({'type':'state','name':n,'value':x,'context':'carA'},t)
    for i in range(60):
        t=1+i*.04
        for n,x in [('gear',1),('load',.6),('contact_candidate',1)]:state(n,x,t)
        v.update({'type':'input','lt':0,'rt':180},t);out=v.motor(t)
    assert v.activity_source=='engine_load_proxy' and out[1]>=20 and out[2]>0,out
    state('health',1,4);state('health',.8,4.1)
    state('contact_candidate',1,4.2);assert v.motor(4.2)[2]>0
    v.update({'type':'mode','driving':True,'reset':True,'bootstrap':False},4.3)
    assert v.health is None and not v.values and not v.pulses and v.motor(4.3)==(0,0,0,0)
    print('Universal tests passed: no-RPM load fallback, damage, same-mode vehicle switch resets.')
if __name__=='__main__':
    import sys
    if '--self-test' in sys.argv:universal_self_test()
    main()
