"""Test 20: experimental game-event haptics, layered over the preserved 19b baseline.
All identifiers refer to fictional gameplay and motor feedback only.
"""
import math,re
from combat_design import Engine as Baseline, PAIR
from full_design import AUTHORED, identity
from design import cl, ZERO, kind

WRESTLE=('fury_suplex','fury_piledriver','fury_fireman','fury_throw')
CREATURES={'snd_rat_foley_stomped','snd_lizard_foley_stomped','snd_rat_stomped','snd_lizard_stomped','snd_rat_stomp01','snd_rat_stomp02','snd_lizard_stomp01','snd_lizard_stomp02'}

def retired(p):return any(x in p for x in WRESTLE)
def leaf(n):return str(n or '').lower().replace('\\','/').rsplit('/',1)[-1].removesuffix('.wav')
def incompatible(p):
    k=kind(p);n=leaf(p)
    return not retired(p) and (k in AUTHORED or any(x in n for x in ('necksnap','armbreak','armbar','disarm','shiv','silent_kill','shotgun_execute')))

class Engine(Baseline):
    def __init__(self,log):
        super().__init__(log)
        self.disable_drink_movement_veto=True
        self.animation_wrestling=True
        self.wrestle=None;self.wrestle_end=-1e9;self.grab_shadow_until=-1e9;self.grab_block_at=-1e9
        self.native_on=False;self.drink_down=None;self.drink_edge=-1e9;self.drink_positive=-1e9;self.drink_blocked=-1e9;self.drink_wait_press=False
        self.water=None;self.water_at=-1e9;self.weapon_pending=None;self.weapon_identity=None;self.weapon_identity_at=-1e9;self.stomp_at=-1e9;self.stomp_sound=None
    def _clear_wrestle(self,t,reason):
        if self.wrestle:
            self.say('Dynamic wrestling ended',reason=reason,age=round(t-self.wrestle['start'],3),legacy_seen=self.wrestle['legacy'])
            self.wrestle=None;self.wrestle_end=t
            self.effects=[e for e in self.effects if not e[4].startswith('Dynamic wrestling · opening')]
    def _wrestle_close(self,t,reason):
        if not self.wrestle or self.authored_claim(t):return
        self._clear_wrestle(t,reason);self.last['long_impact']=t
        self.effects=[e for e in self.effects if not e[4].startswith(('Independent finisher event','Procedural · free movement accent'))]
        self.pulse(t,'Dynamic wrestling · closing '+reason,self.td((50,50,100,100)),.13,.73,100)
    def anim(self,row,t):
        names=[str(p).lower().replace('\\','/') for p in row.get('clip_paths',[])]
        w=row.get('weight',0);clock=row.get('clock_s');dur=row.get('duration_s')
        valid=all(isinstance(x,(int,float)) and math.isfinite(x) for x in (w,clock,dur)) and w>=.025
        if valid:
            for p in names:
                primary=PAIR.get(p,{}).get('primary',p)
                if retired(primary):
                    if self.debounce('legacy20:'+p+':'+str(row.get('control')),t,.3):
                        self.say('Animation wrestling observer',path=p,primary=primary,clock=clock,duration=dur,source=row.get('source'),owner=row.get('owner'),weight=w,control=row.get('control'),layer=row.get('rig_slot'),npc=p in PAIR,legacy_early=clock<=.30)
                    if self.wrestle:self.wrestle['legacy']=True
                if '/mmax/' in p and incompatible(p) and (clock<=.35 or self.authored_claim(t)):
                    self.grab_block_at=t;self._clear_wrestle(t,'incompatible player animation')
                elif p in PAIR and incompatible(primary) and clock<=.30:
                    self.grab_block_at=t;self._clear_wrestle(t,'incompatible paired animation')
                if '/mmax/' in p and 'special_critical_floored_stomp' in p:self.stomp_at=t
                if '/mmax/' in p and re.search(r'_throw_thunderstick_(?:fwd|bwd)(?:_|\.)',p) and not any(x in p for x in ('aim','into','add_exist')) and clock<=.45:
                    self._throw(t,'player animation',clock)
                if '/mmax/' in p and any(x in p for x in ('necksnap','heal_')) and self.debounce('detail20:'+p,t,.25):
                    self.say('Interaction/neck diagnostic',path=p,clock=clock,duration=dur,weight=w,source=row.get('source'),owner=row.get('owner'),authored=self.authored_claim(t),sequence=(self.seq or {}).get('kind'))
        # Restore the inherited animation and paired-clip route.
        super().anim(dict(row,clip_paths=names),t)
        if self.wrestle and self.authored_claim(t):self._clear_wrestle(t,'handmade owner')
        if self.stomp_sound and t-self.stomp_sound[0]<.25 and t-self.stomp_at<.25:self._creature(t,self.stomp_sound[1])
    def start(self,key,k,p,t,clock,dur):
        if k in ('low_object_stomp','creature_watch'):return # audio replaces camera anchor
        if k in AUTHORED and k not in ('neck_end','wall_end'):
            self.grab_block_at=t;self._clear_wrestle(t,'handmade entry')
        super().start(key,k,p,t,clock,dur)
        if k=='neck' and not self.seq and not self.clock_limb:self.say('Neck start not admitted · diagnostic',path=p,clock=clock,melee=bool(self.melee),disarm=bool(self.disarm),long_move=bool(self.long_move),last_takedown=self.last.get('takedown'))
    def _throw(self,t,reason,clock=0):
        if not self.debounce('onfoot_thunderstick',t,.9):return
        # Same delayed sweep as the approved vehicle version, separate admission.
        self.effect(t,'On-foot Thunderstick · delayed trigger sweep',.16,lambda age:(cl(35*(1-age/.08)),0,0,0) if age<.08 else (0,cl(35*(1-(age-.08)/.08)),0,0),90,delay=max(0,.40-clock))
        self.say('On-foot Thunderstick cue',source=reason)
    def _creature(self,t,n):
        if not (0<=t-self.stomp_at<=1.7) or self.authored_claim(t):return
        self.stomp_sound=None
        if self.debounce('creature_audio20',t,.55):self.pulse(t,'Creature audio · '+n,(0,0,24,24),.045,.12,72)
    def _drink_stop(self,t,reason):
        if self.interaction and self.interaction['fam']=='drink':
            self.interaction=None;self.combat_drink_path=None;self.say('Experimental drink stopped immediately',reason=reason)
        self.drink_blocked=t;self.drink_positive=-1e9
    def drink_input(self,down,t):
        if down==self.drink_down:return
        old=self.drink_down;self.drink_down=down
        self.say('Drink input candidate',held=down,water=self.water)
        if down:self.drink_edge=t;self.drink_wait_press=False
        elif old is True and self.interaction and self.interaction['fam']=='drink' and self.interaction.get('held_confirmed'):
            self.drink_wait_press=True;self._drink_stop(t,'button released or input lost')
    def _drink_confirm(self,t,reason):
        if self.water==0 or self.drink_wait_press or t-self.drink_blocked<.18 or t-self.drink_tap_at<.8:return
        self.drink_positive=t
        q=self.interaction
        if q and q['fam']!='drink':return
        if not q or q['stage']=='decay':
            self.interaction={'fam':'drink','stage':'loop','start':t,'loop':t,'deadline':t+2,'last_seen':t,'audio_recovered':True};self.say('Experimental drinking recovered',source=reason)
        else:
            if q['stage']=='armed' or q['loop'] is None or q['loop']>t:q.update(stage='loop',loop=t)
            q.update(last_seen=t,deadline=min(q['start']+60,t+2),combat_fallback=False)
        if self.drink_down is True:self.interaction['held_confirmed']=True
    def interaction_phase(self,fam,phase,t,dur,combat=False,clock=0):
        if fam=='drink':
            if phase=='end':self._drink_stop(t,'explicit end animation');return
            if phase=='start' and self.drink_wait_press and t-self.drink_blocked>.5:self.drink_wait_press=False
            if self.water==0 or self.drink_wait_press:return
        super().interaction_phase(fam,phase,t,dur,combat,clock)
        if fam=='drink' and self.interaction and self.interaction['fam']=='drink' and phase in ('start','loop'):
            self.drink_positive=t
            if self.drink_down is True:self.interaction['held_confirmed']=True
    def _water_value(self,t,v):
        # Only explicitly validated quantity samples may become authoritative.
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<0:return
        old=self.water;self.water=v;self.water_at=t
        if v==0:self._drink_stop(t,'validated empty canteen')
        elif old is not None and v<old and self.drink_down:self._drink_confirm(t,'validated water consumption')
    def audio(self,row,t):
        if row.get('result')!=0 or row.get('paused') or row.get('identity_route') not in ('event_getInfo','sound_getName'):return
        n=leaf(row.get('name'));name=str(row.get('name') or '').lower().replace('\\','/')
        if n=='plr_attack_grab' and row.get('identity_route')=='event_getInfo':
            # Test21: grab remains evidence only; no admission or motor output.
            self.say('Grab cue · diagnostic only',name=n)
        if n in CREATURES:
            self.stomp_sound=(t,n);self._creature(t,n)
        if re.fullmatch(r'excl_ogc_max_thunderstick_throw_0[1-6]',n):
            if not self.inside(t):self._throw(t,'named player audio')
        # Class hints are not independent triggers. Only confirmed player hit IDs may use them.
        weapon=None
        if re.fullmatch(r'snd_spear_givehit_(light|heavy)',n) or '/weapon/spear/weapon_givehit_' in name:weapon='spear'
        elif re.fullmatch(r'snd_mace(?:metal|wood)_givehit_(light|heavy)',n) or re.fullmatch(r'snd_bat_wood_hit_light_0[0-5]',n) or '/weapon/metal/weapon_hit_addon_' in name or re.fullmatch(r'snd_scav_pipe_light_swing_hitreact_0[1-3]|snd_givehit_pipe_hit_heavy',n):weapon='blunt'
        if weapon:
            self.weapon_identity=weapon;self.weapon_identity_at=t;self.say('Melee weapon identity candidate',family=weapon,name=n)
            if self.weapon_pending and t-self.weapon_pending[0]<=.12:self._weapon_emit(t,weapon)
        # Preserve earlier audio behavior except the explicit drink experiment.
        a,player,_=identity(row.get('name'))
        if ('cantine' in n or 'canteen' in n or 'health_drink' in n or 'drink_health' in n) and any(x in n for x in ('interrupt','stop','end')) and (n.startswith(('plr_','snd_plr_','snd_max_'))):
            self._drink_stop(t,'named drinking stop '+n);return
        if ('watertap' in n or 'water_tap' in n):self.drink_tap_at=t
        if (n.startswith(('plr_cantine_drink','snd_plr_cantine_drink','plr_drink_health','snd_max_health_drink')) and ('loop' in n or 'start' in n)):
            if 'loop' in n or self.drink_down is True:self._drink_confirm(t,n)
            else:self.drink_positive=t
            return
        if n=='snd_hit_impact_fury_throw_01':
            if self.wrestle and self.wrestle['active'] and t-self.wrestle['start']>=.45:self._wrestle_close(t,'specific audio');return
            if t-self.wrestle_end<.30:return
        if (self.wrestle and self.wrestle['active'] or t-self.wrestle_end<.30) and re.fullmatch(r'npc_takehit_fury_finisher_\d+',n):return
        super().audio(row,t)
        if self.water==0 and self.interaction and self.interaction['fam']=='drink':self._drink_stop(t,'empty canteen veto')
    def event(self,row,t):
        n=str(row.get('name','')).lower();d=row.get('details') or {};i=str(row.get('id',''))
        if row.get('type')=='canteen_quantity_verified':self._water_value(t,row.get('value'));return
        if n=='update_canteen' or re.search(r'heal|canteen|cantine|drink',n):
            self.say('Canteen/heal runtime candidate · raw only',event=row)
        if n=='ply.on.damage' or (row.get('type')=='combat_move' and i=='28'):
            self._clear_wrestle(t,'damage/combat end')
            if n=='ply.on.damage':self._drink_stop(t,'damage')
        if self.wrestle and self.wrestle['active'] and re.fullmatch(r'fury_gain_[1-5]',n) and t-self.wrestle['start']>=.35:self._wrestle_close(t,'Fury gain')
        if n=='gui_weapon_changed':self.weapon_identity=None;self.weapon_identity_at=-1e9;self.weapon_pending=None
        super().event(row,t)
    def native(self,l,r,t):
        onset=bool(l or r) and not self.native_on;self.native_on=bool(l or r)
        if onset and self.wrestle and self.wrestle['active'] and t-self.wrestle['start']>=.55:
            self.wrestle['native_candidate']=t+.065;self.say('Dynamic wrestling native closing candidate',left=l,right=r,age=t-self.wrestle['start'])
        super().native(l,r,t)
    def effect(self,t,name,duration,fn,priority,delay=0):
        if name.startswith('Independent finisher event') and self.wrestle and self.wrestle['active']:return
        super().effect(t,name,duration,fn,priority,delay)
    def reset_weapon_chain(self):
        super().reset_weapon_chain();self.weapon_pending=None
        self.effects=[e for e in self.effects if not e[4].startswith('Weapon 20 ·')]
    def weapon_chain_hit(self,i,t,hit_count=None):
        if self.inside(t) or self.authored_claim(t) or self.procedural or self.wrestle:self.reset_weapon_chain();return
        if t-self.weapon_chain_at<.035 and (hit_count is None or hit_count==self.weapon_chain_count):return
        if t-self.weapon_chain_at>=1 or (isinstance(hit_count,int) and isinstance(self.weapon_chain_count,int) and hit_count<=self.weapon_chain_count):self.reset_weapon_chain()
        if self.weapon_pending:self._weapon_emit(t,None)
        self.weapon_chain=min(5,self.weapon_chain+1);self.weapon_chain_at=t;self.weapon_chain_count=hit_count
        self.weapon_pending=(t,i,self.weapon_chain)
        if t-self.weapon_identity_at<=.13:self._weapon_emit(t,self.weapon_identity)
    def _weapon_emit(self,t,weapon):
        if not self.weapon_pending:return
        stamp,i,step=self.weapon_pending;self.weapon_pending=None
        if self.authored_claim(t) or self.procedural or self.wrestle:return
        gain=1+.16*(step-1);heavy=i==18
        self.effects=[e for e in self.effects if not e[4].startswith('Weapon 20 ·')]
        if weapon=='spear':
            jolt=.09 if heavy else .065;peak=cl((65 if heavy else 52)*gain);tail=.24 if heavy else .18
            def shape(a):
                main=cl(peak*max(0,1-a/jolt)**.45);x=a-jolt*.9
                v=cl(min(50,(26 if heavy else 20)*gain)*max(0,1-x/tail)**1.5) if 0<=x<tail else 0
                return (v,cl(v*.8),main,cl(main*.8))
            self.effect(t,'Weapon 20 · spear jolt and trigger tail',jolt*.9+tail,shape,60)
        else:
            levels=(0,0,cl((58 if heavy else 43)*gain),cl((72 if heavy else 55)*gain))
            self.pulse(t,'Weapon 20 · '+('blunt' if weapon else 'unclassified')+' jolt and decay',levels,.065 if heavy else .045,(.32 if heavy else .23)*(1+.07*(step-1)),60)
        self.say('Weapon 20 chain step',family=weapon or 'unknown',step=step,multiplier=gain,combat_id=i,identity_delay=t-stamp)
    def tick(self,t):
        q=self.wrestle
        if q:
            if t>q['until'] or not self._combat_context(t) or self.authored_claim(t) or self.procedural:self._clear_wrestle(t,'watchdog or incompatible scope')
            elif not q['active'] and t>=q['due']:
                q['active']=True;self.reset_weapon_chain();self.effect(t,'Dynamic wrestling · opening click',.14,lambda a:(0,0,18,0) if a<.07 else (0,0,0,18),95);self.say('Dynamic wrestling admitted',legacy_seen=q['legacy'])
            elif q['native_candidate'] is not None and t>=q['native_candidate']:self._wrestle_close(t,'native onset fallback')
        if self.weapon_pending and t-self.weapon_pending[0]>=.085:self._weapon_emit(t,None)
        q=self.interaction
        if q and q['fam']=='drink':
            if self.water==0 or (q.get('held_confirmed') and self.drink_down is not True):self._drink_stop(t,'empty or released')
            elif q.get('held_confirmed') and self.drink_down is True and t-self.drink_positive<2:
                q['deadline']=min(q['start']+60,t+.35);q['last_seen']=t
        super().tick(t)
    def reservation(self,t):return super().reservation(t)+(['dynamic wrestling'] if self.wrestle and self.wrestle['active'] else [])
    def sample(self,t):
        q=self.wrestle
        if q and q['active'] and not self.authored_claim(t):
            v=cl(5+45*min(1,max(0,(t-q['due'])/.95)),50)
            e=(t,.001,lambda age:(v,v,0,0),92,'Dynamic wrestling · rise sample');self.effects.append(e)
            out=super().sample(t);self.effects=[x for x in self.effects if x[4]!=e[4]];return out
        return super().sample(t)
