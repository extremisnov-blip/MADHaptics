"""Player-only traversal and confirmed Thunderstick stab states. Times in seconds."""
class Actions:
    def __init__(self,settings):
        self.ladders=settings.get('ladders',True)
        self.stabs=settings.get('thunder_execution',True)
        self.top_hit=self.entry=self.slide=self.seen=self.stop=self.stab=self.kick=-1e9

        self.camera=self.step=self.owned=self.slide_cue=self.pending_entry=self.pending_slide=-1e9

    def audio(self,e,name,t):
        if not self.ladders:return
        if name=='plr_ladder_footsteps':
            self.step=self.owned=t
            if 0<=t-self.pending_entry<=.75:self.enter(e,t)
        elif name=='plr_slide_down_ladder':
            self.slide_cue=self.owned=t
            if 0<=t-self.pending_slide<=.18 and self.stop<self.pending_slide:
                self.begin_slide(t)

    def enter(self,e,t):
        self.pending_entry=-1e9
        self.owned=t
        if t-self.entry>.65:self.jolt(e,t,'entry')
        self.entry=t

    def begin_slide(self,t):
        if t-self.seen>.24:self.slide=t
        self.seen=t
        self.owned=t

    def interrupt(self):
        self.camera=self.step=self.owned=self.slide_cue=self.pending_entry=self.pending_slide=-1e9
        self.seen=self.stab=self.kick=-1e9

    def anim(self,e,n,t,row):
        if self.ladders and '_wi_ladder_' in n:
            phase=n.split('_wi_ladder_')[1].removesuffix('.ban').removesuffix('_weapon').removesuffix('_jerrycan')
            if phase.startswith('start_slide_down_'):
                duration=row.get('duration_s') or 0
                if duration<=0 or (row.get('clock_s') or 0)<.9*duration:return
            sliding=phase in ('slide_down','start_slide_down_lf','start_slide_down_rf',
                              'stop_slide_down_lf','stop_slide_down_rf')
            if sliding:
                if t-self.stop<=.10:return
                self.pending_slide=t
                if (self.slide_cue>self.stop and
                    (0<=t-self.slide_cue<=1.15 or 0<=t-self.seen<=.24)):
                    self.begin_slide(t)
            elif phase.startswith('enter_'):
                self.pending_entry=t
                if 0<=t-self.camera<=.40 or 0<=t-self.step<=.45:self.enter(e,t)
            elif phase.startswith(('up_','down_')):
                # Carry a confirmed entry through long climbs even without step audio.
                if 0<=t-self.owned<2.5:self.owned=t
            elif phase.startswith(('exit','hit_react')):
                # An unrelated ladder exit cannot establish ownership.
                if t-self.owned>2.5:return
                self.seen=self.slide_cue=self.pending_slide=self.pending_entry=-1e9
                self.stop=t
                clock=row.get('clock_s')
                if (phase=='exit_top_lf' and isinstance(clock,(int,float))
                        and .5<=clock<.8 and t-self.top_hit>1.):
                    self.jolt(e,t,'top exit')
                    self.top_hit=t
                    self.owned=-1e9
            elif phase.startswith('idle_'):
                self.seen=-1e9
        if not self.stabs:return
        prefix='sk012_mmax_fby_ca_attack_thunderstick_heavy_stab_'
        if not n.startswith(prefix):return
        phase=n[len(prefix):].removesuffix('.ban')
        if 'miss' in phase or 'wall' in phase:self.stab=-1e9
        if phase=='lf_start' and (row.get('clock_s') or 0)<.40 and t-self.stab>2.1:
            self.stab=t
            self.kick=-1e9
            e.say('Thunderstick stab')

    @staticmethod
    def jolt(e,t,label):
        e.pulse(t,'Ladder '+label,(0,0,12,9),.075,.175,62)

    def native(self,e,t):
        if .45<=t-self.stab<=2.1 and self.kick<self.stab:
            self.kick=t
            e.say('Thunderstick kick')

    def combat(self,t):
        # Match the Clothesline hold and decay, scaled to 70%.
        if self.kick>=self.stab and self.kick>-1e9:
            age=t-self.kick
            if 0<=age<.57:return (round(70*(1 if age<.07 else max(0,1-(age-.07)/.50)**1.15)),)*4
        elif 0<=t-self.stab<=2.1:
            age=t-self.stab
            # A 70 ms hold and 320 ms decay leave space before the earliest kick.
            strength=round(90*max(0,1-max(0,age-.07)/.32)**1.15)
            return (strength,)*4
        return None
