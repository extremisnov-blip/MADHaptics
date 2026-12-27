"""Action detectors and four-channel effect candidates. Times are in seconds."""
from __future__ import annotations
import math, re, time
from collections import deque

ZERO = (0.0, 0.0, 0.0, 0.0)

def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, float(v)))

def leaf(path):
    return str(path or "").replace("\\", "/").lower().rsplit("/", 1)[-1].removesuffix(".ban")

def smooth01(x):
    x = clamp(x, 0, 1)
    return x*x*(3-2*x)

class Effect:
    def __init__(self, start, name, levels=None, hold=0.0, decay=0.0,
                 priority=50, exponent=1.15, tail=1.0, shape=None, delay=0.0):
        self.start = start + max(0.0, delay)
        self.name = name
        self.levels = tuple(levels or ZERO)
        self.hold = max(0.0, hold)
        self.decay = max(0.0, decay)
        self.priority = int(priority)
        self.exponent = exponent
        self.tail = tail
        self.shape = shape
        self.end = self.start + self.hold + self.decay

    def sample(self, now):
        age = now - self.start
        if age < 0 or age >= self.hold + self.decay:
            return ZERO
        if self.shape:
            return tuple(clamp(v) for v in self.shape(age))
        if age < self.hold:
            gain = 1.0
        elif self.decay <= 0:
            gain = 0.0
        else:
            gain = self.tail * max(0.0, 1.0-(age-self.hold)/self.decay) ** self.exponent
        return tuple(clamp(v*gain) for v in self.levels)

class JimmyBar:
    """Three-family Jimmy Bar system: progression-timed insertion and contextual FMOD break completion."""
    FAMILIES = {
        "loot_jimmy_door_rf": ("door", "rf"),
        "loot_jimmy_door": ("door", "main"),
        "loot_jimmy_door_exit": ("door", "exit"),
        "jimmy_bunker_rf": ("bunker", "rf"),
        "jimmy_bunker": ("bunker", "main"),
        "jimmy_bunker_exit": ("bunker", "exit"),
        "jimmy_bunker_low_rf": ("low_object", "rf"),
        "jimmy_bunker_low": ("low_object", "main"),
        "jimmy_bunker_low_exit": ("low_object", "exit"),
    }
    INSERT_PROGRESS = {"door": 0.45, "bunker": 0.45, "low_object": 0.45}
    INSERT_CUE_MAX_AGE = 2.5
    BREAK_GRACE_S = 2.0
    MAIN_LEASE_S = 0.30
    RELEASE_S = 2.0
    MASH_INCREMENT = 8.0
    TRIGGER_CEILING = 40.0

    def __init__(self, note, threshold_ms=100, insert_strength=70,
                 exit_strength=85, exit_decay_ms=300):
        self.note = note
        self.threshold_ms = threshold_ms
        self.insert_strength = insert_strength
        self.exit_strength = exit_strength
        self.exit_decay_ms = exit_decay_ms
        self.reset()

    def reset(self):
        self.family = None
        self.phase = "idle"
        self.interaction_started = -1e9
        self.last_any = -1e9
        self.rf_last = -1e9
        self.main_last = -1e9
        self.exit_last = -1e9
        self.main_active = False
        self.break_arm_until = -1e9
        self.break_arm_reason = None
        self.main_duration = 0.0
        self.current_progress = 0.0
        self.current_animation = None
        self.current_control = None
        self.last_direction = None  # Break confirmation is independent of direction.
        self.main_clock_by_control = {}
        self.main_clock_at_by_control = {}
        self.insert_cue_pending_at = None
        self.insert_fired = False
        self.completion_fired = False
        self.completion_pending = False
        self.failed = False
        self.failure_evidence = []
        self.last_break_at = -1e9
        self.last_break_identity = None
        self.cancel_previous_effects = False
        self.levels = {"lt": 0.0, "rt": 0.0, "right_motor": 0.0}
        self.decay_from = dict(self.levels)
        self.decay_start = {k: -1e9 for k in self.levels}
        self.decay_duration = {k: self.RELEASE_S for k in self.levels}
        self.next_trigger = "rt"
        self.mash_count = 0
        self.last_mash = -1e9
        self.output_events = []

    def _current(self, key, now):
        # Pressure is consumed by observed reverse travel only, never by idle wall time.
        return self.levels[key]

    def _set_envelope(self,key,value,now):
        value=clamp(value,0,self.TRIGGER_CEILING)
        self.levels[key]=self.decay_from[key]=value
        self.decay_duration[key]=self.RELEASE_S

    def _release_main_pressure(self,now,reason):
        for key in self.levels:
            self.levels[key]=self.decay_from[key]=0.
        self.note(now,'jimmybar_pressure_cleared',reason=reason)

    def _end_main(self, now, reason):
        if self.main_active:
            self.main_active = False
            self.break_arm_until = now + self.BREAK_GRACE_S
            self.break_arm_reason = reason
            self._release_main_pressure(now, reason)
            self.note(now, "jimmybar_break_window_extended",
                      family=self.family, grace_ms=round(self.BREAK_GRACE_S*1000),
                      expires_at=round(self.break_arm_until, 4), reason=reason)

    def _new_interaction(self, fam, now):
        pending_cue = self.insert_cue_pending_at
        self.reset()
        if pending_cue is not None and 0 <= now-pending_cue <= self.INSERT_CUE_MAX_AGE:
            self.insert_cue_pending_at = pending_cue
        self.family = fam
        self.interaction_started = now
        self.last_any = now
        self.note(now, "jimmybar_interaction_start", family=fam)

    def _schedule_insert_if_ready(self, now):
        if self.insert_cue_pending_at is None or self.insert_fired or self.family is None:
            return
        cue_age = now-self.insert_cue_pending_at
        if cue_age < 0:
            return
        if cue_age > self.INSERT_CUE_MAX_AGE:
            self.note(now, "jimmybar_insertion_cue_expired", family=self.family,
                      cue_age_ms=round(cue_age*1000))
            self.insert_cue_pending_at = None
            return
        target = self.INSERT_PROGRESS.get(self.family, 0.45)
        if self.current_progress + 1e-6 < target:
            return
        self.insert_fired = True
        self.output_events.append(("insert", now))
        self.note(now, "jimmybar_insert_jolt_scheduled",
                  family=self.family, cue="01.jimmybar_into",
                  output_delay_ms=0, progression_percent=round(self.current_progress*100, 2),
                  target_progression_percent=round(target*100, 2),
                  cue_age_ms=round(cue_age*1000),
                  strength=self.insert_strength,
                  timing="animation progression replaces fixed 100ms delay")

    def _clear_pressure(self):
        for key in self.levels:
            self.levels[key] = 0.0
            self.decay_from[key] = 0.0
            self.decay_start[key] = -1e9
            self.decay_duration[key] = self.RELEASE_S
        self.output_events = [e for e in self.output_events if e[0] not in ("insert", "exit")]

    def _schedule_completion(self, now, cue, row):
        if self.completion_fired or self.family is None:
            return
        self.completion_fired = True
        self.completion_pending = True
        self.main_active = False
        self.break_arm_until = -1e9
        self._clear_pressure()
        self.cancel_previous_effects = True
        self.phase = "completion_pending"
        self.output_events.append(("completion", now))
        details = {
            "family": self.family,
            "cue": cue,
            "sample": row.get("sample_name") or row.get("sample"),
            "route": row.get("identity_route"),
            "output_delay_ms": 0,
            "strength": self.exit_strength,
            "hold_ms": 200,
            "decay_ms": self.exit_decay_ms,
            "output_ownership": "exclusive Jimmy Bar completion; previous Jimmy Bar effects cancelled",
            "arming_reason": "Jimmy Bar main animation with 2s post-main grace",
        }
        self.note(now, "jimmybar_completion_cue_accepted", **details)
        self.note(now, "jimmybar_completion_jolt_scheduled",
                  family=self.family, cue=cue, due_at=round(now, 4),
                  output_delay_ms=0, strength=self.exit_strength,
                  hold_ms=200, decay_ms=self.exit_decay_ms)

    def mark_failure(self, now, evidence):
        if self.family is None or now-self.last_any > 2.5:
            return
        exit_already_seen=(self.phase == "exit")
        self.failed = True
        self.main_active = False
        self.break_arm_until = -1e9
        self.break_arm_reason = "failure outcome; completion listener closed"
        self.phase = "failed"
        self.failure_evidence.append(evidence)
        self.note(now, "jimmybar_failure_signal", family=self.family,
                  evidence=evidence, exit_already_seen=exit_already_seen)

    def process_event(self, row, now):
        raw = str(row).lower()
        typ = row.get("type") if isinstance(row, dict) else None
        name = row.get("name") if isinstance(row, dict) else None
        if "fail.jimmybar" in raw:
            if typ in ("binding_call", "binding_return") and name == "interaction.SetNamedFailEntry":
                self.note(now, "jimmybar_failure_entry_configured", evidence=row, outcome=False)
                return
            if typ == "event_registration":
                self.note(now, "jimmybar_failure_event_registration_candidate", evidence=row, outcome=False)
                return
            if typ in ("game_event", "graph_output", "animation_playback", "event"):
                self.mark_failure(now, "runtime named fail.jimmybar signal")
                return
            self.note(now, "jimmybar_failure_signal_candidate", evidence=row, outcome_unconfirmed=True)
        elif any(token in raw for token in ("jimmybar_lockbreak", "door_jimmybar", "lockbreak")):
            self.note(now, "jimmybar_effect_event_candidate", evidence=row,
                      interpretation="diagnostic only; completion authority is FMOD break substring")
        elif "jimmy" in raw and re.search(r"fail|abort|cancel|give.?up", raw):
            self.note(now, "jimmybar_failure_candidate", evidence=row)

    def _observe_main_clock(self, control, clock, duration, now):
        prev = self.main_clock_by_control.get(control)
        prev_at = self.main_clock_at_by_control.get(control)
        if prev is not None and prev_at is not None:
            dt = now-prev_at
            if 0 < dt <= 0.25:
                delta = clock-prev
                if delta > 0.001:
                    self.last_direction = "forward"
                elif delta < -0.001:
                    self.last_direction = "reverse"
                    # Count brief reversals, ignoring loop resets and stale controls.
                    if -delta<=max(.25,2*dt) and self.main_active:
                        for k in self.levels:
                            self.levels[k]=max(0.,self.levels[k]+delta*self.decay_from[k]/self.decay_duration[k])
            elif dt > 0.25:
                self.note(now, "jimmybar_playback_gap", gap_ms=round(dt*1000),
                          interpretation="direction diagnostic only")
        self.main_clock_by_control[control] = clock
        self.main_clock_at_by_control[control] = now
        if duration > 0:
            self.main_duration = duration

    def animation(self, row, now):
        paths = row.get("clip_paths") or []
        if isinstance(paths, str):
            paths = [paths]
        control = str(row.get("control") or "unknown")
        weight = float(row.get("weight", 1.0) or 0.0)
        clock = float(row.get("clock_s", 0.0) or 0.0)
        duration = float(row.get("duration_s", 0.0) or 0.0)
        for path in paths:
            n = leaf(path)
            family_key = n.removeprefix("sk012_mmax_fby_wi_")
            match = self.FAMILIES.get(family_key)
            if not match or weight < 0.025:
                continue
            fam, phase = match
            new_episode = (
                self.family != fam or now-self.last_any > 2.5 or
                (phase == "rf" and self.phase in ("exit", "main_ended", "completion_pending", "complete", "failed")) or
                (phase == "main" and self.phase == "complete")
            )
            if new_episode:
                self._new_interaction(fam, now)
            if phase == "rf" and self.phase in ("main", "exit", "main_ended", "completion_pending"):
                self.note(now, "jimmybar_stale_phase_ignored", family=fam,
                          incoming_phase="rf", current_phase=self.phase)
                continue
            if phase == "main" and self.phase in ("exit", "completion_pending"):
                self.note(now, "jimmybar_stale_phase_ignored", family=fam,
                          incoming_phase="main", current_phase=self.phase)
                continue

            self.last_any = now
            self.current_animation = n
            self.current_control = control
            self.current_progress = clamp(clock/duration, 0.0, 1.0) if duration > 0 else 0.0

            if phase != "main":
                self._end_main(now, "main animation ended/handed off to "+phase)

            if phase == "rf":
                self.phase = "rf"
                self.rf_last = now
                self._schedule_insert_if_ready(now)
            elif phase == "main":
                self.phase = "main"
                self.main_active = True
                self.main_last = now
                self.break_arm_until = now + self.BREAK_GRACE_S
                self.break_arm_reason = "main animation active"
                self._observe_main_clock(control, clock, duration, now)
                self._schedule_insert_if_ready(now)
                self.note(now, "jimmybar_main_progress_observed",
                          family=fam, animation=n, control=control,
                          clock_s=round(clock, 4), duration_s=round(duration, 4),
                          progression_percent=round(self.current_progress*100, 2),
                          insertion_target_percent=round(self.INSERT_PROGRESS.get(fam, 0.45)*100, 2))
            elif phase == "exit":
                # Exit does not arm or extend the FMOD listener. Only a preceding
                # main animation can open the two-second completion window.
                self.main_active = False
                self.phase = "exit"
                self.exit_last = now
                self.note(now, "jimmybar_exit_animation_observed",
                          family=fam, clock=clock, duration=duration,
                          last_direction=self.last_direction or "undetermined",
                          completion_cue_already_seen=self.completion_fired,
                          break_window_remaining_ms=max(0, round((self.break_arm_until-now)*1000)))
            self._schedule_insert_if_ready(now)

    def audio(self, name, now, row=None):
        row = row or {}
        n = leaf(name).removeprefix("snd_")
        route = row.get("identity_route")

        if n == "01.jimmybar_into" and route == "event_getInfo":
            self.insert_cue_pending_at = now
            self.note(now, "jimmybar_insertion_cue_observed",
                      cue=n, route=route, phase=self.phase,
                      family=self.family, trigger_authority=True,
                      progression_target_percent=round(self.INSERT_PROGRESS.get(self.family, 0.45)*100, 2)
                      if self.family else 45.0)
            self._schedule_insert_if_ready(now)
            return

        # The break-substring listener exists only inside a live Jimmy Bar
        # main-animation window (including its approved two-second grace).
        # Unrelated break sounds are left entirely to their own handlers.
        if "break" in n:
            armed = (self.family is not None and not self.failed and
                     (self.main_active or now <= self.break_arm_until) and
                     not self.completion_fired)
            if not armed:
                return
            self.note(now, "jimmybar_break_audio_observed",
                      event_name=n, route=route,
                      sample_name=row.get("sample_name") or row.get("sample"),
                      family=self.family, main_active=self.main_active,
                      grace_remaining_ms=max(0, round((self.break_arm_until-now)*1000)),
                      armed=True, trigger_route=(route == "event_getInfo"))
            if route == "event_getInfo":
                identity_values = (row.get("agent_utc_ms") or row.get("host_utc_ms"),
                                   row.get("call"), row.get("handle"))
                identity = identity_values if any(v is not None for v in identity_values) else None
                if ((identity is not None and identity == self.last_break_identity) or
                        (n == getattr(self, "last_break_name", None) and
                         0 <= now-self.last_break_at <= 0.150)):
                    self.note(now, "jimmybar_break_duplicate_ignored",
                              event_name=n, duplicate_gap_ms=round((now-self.last_break_at)*1000))
                    return
                self.last_break_identity = identity
                self.last_break_name = n
                self.last_break_at = now
                self._schedule_completion(now, n, row)
            return

        if "mash_jimmybar_pressed" not in n:
            if any(token in n for token in ("jimmybar", "lockbreak", "door_jimmybar")):
                self.note(now, "jimmybar_audio_candidate", cue=n, route=route,
                          phase=self.phase, family=self.family, interpretation="diagnostic only")
            return
        if not self.main_active or self.phase != "main" or now-self.main_last > self.MAIN_LEASE_S:
            self.note(now, "jimmybar_mash_ignored", cue=n, phase=self.phase,
                      main_active=self.main_active,
                      main_age_ms=round((now-self.main_last)*1000))
            return
        if now-self.last_mash < 0.025:
            self.note(now, "jimmybar_mash_duplicate_ignored", cue=n,
                      duplicate_gap_ms=round((now-self.last_mash)*1000))
            return

        trigger_key = self.next_trigger
        self.next_trigger = "lt" if trigger_key == "rt" else "rt"
        self.mash_count += 1
        trigger_now = self._current(trigger_key, now)
        motor_now = self._current("right_motor", now)
        trigger_level = min(self.TRIGGER_CEILING, trigger_now+self.MASH_INCREMENT)
        motor_level = min(self.TRIGGER_CEILING, motor_now+self.MASH_INCREMENT)
        self._set_envelope(trigger_key, trigger_level, now)
        self._set_envelope("right_motor", motor_level, now)
        self.last_mash = now
        self.note(now, "jimmybar_mash_pressure",
                  family=self.family, cue=n, mash_index=self.mash_count,
                  trigger=trigger_key.upper(), trigger_intensity=round(trigger_level, 3),
                  trigger_decay_ms=int(self.decay_duration[trigger_key]*1000), right_motor_intensity=round(motor_level, 3),
                  right_motor_decay_ms=int(self.RELEASE_S*1000), left_motor_intensity=0,
                  increment_percent=8, trigger_ceiling_percent=40,
                  reverse_only=True)

    def consume_cancel_request(self):
        value = self.cancel_previous_effects
        self.cancel_previous_effects = False
        return value

    def tick(self, now):
        if self.main_active and now-self.main_last > self.MAIN_LEASE_S:
            self._end_main(now, "main animation observation lease expired")
            self.phase = "main_ended"
            self.note(now, "jimmybar_main_lease_expired", family=self.family,
                      release_ms=0, break_grace_ms=2000,
                      break_arm_until=round(self.break_arm_until, 4))
        if (self.family is not None and not self.main_active and
                self.break_arm_until > 0 and now > self.break_arm_until and
                not self.completion_fired):
            self.note(now, "jimmybar_break_window_expired", family=self.family,
                      last_phase=self.phase)
            self.break_arm_until = -1e9
        if self.phase == "exit" and now-self.exit_last > 0.8:
            self.note(now, "jimmybar_interaction_complete", family=self.family,
                      failure_observed=self.failed, completion_cue_seen=self.completion_fired)
            # Keep family/diagnostics until a new episode is positively detected.
            self.phase = "complete"

    def sample(self, now):
        lt = self._current("lt", now)
        rt = self._current("rt", now)
        right_motor = self._current("right_motor", now)
        if max(lt, rt, right_motor) > 0.01:
            return (round(lt, 3), round(rt, 3), 0.0, round(right_motor, 3)), 65, "Jimmy Bar mash pressure"
        return ZERO, -1, None

    def drain_output_events(self):
        rows = self.output_events[:]
        self.output_events.clear()
        return rows

class CrateStomp:
    PREFIX = "sk012_mmax_fby_gn_stomp_low_object_"
    WOOD = ("physics_wood_crash", "lave_impact_woodfence_big_")
    def __init__(self,note):
        self.note=note;self.phase=None;self.last=-1e9;self.clock=0.0
        self.cue=-1e9;self.cue_phase=None;self.last_trigger=-1e9
        self.aborted=False;self.into_fired=False;self.end_fired=False
        self.loop_cycle_fired=False;self.loop_last_clock=None
        self.output_events=[];self.cancel_effects=False;self.at=-1e9

    def finish(self,now,source):
        if self.end_fired or self.aborted:return
        self.end_fired=True;self.at=now
        self.output_events.append(("end",now))
        self.note(now,"crate_stomp_final",source=source,clock=self.clock,delay_ms=0)

    def pose(self,key,clock,now,duration=0):
        if not key.startswith(self.PREFIX):return
        stage=key[len(self.PREFIX):]
        if stage=="abort":
            self.abort(now,"abort animation");return
        if stage not in ("into","loop","end") or now<self.last:return
        if stage=="into":
            if self.phase=="end" and now-self.last<.45:return
            new_episode=(self.aborted or self.phase in (None,"abort","end") or now-self.last>0.45)
            if self.phase in ("loop","end") and not new_episode:return
            if new_episode:
                self.aborted=False;self.into_fired=False;self.end_fired=False
                self.loop_cycle_fired=False;self.loop_last_clock=None
                self.phase="into";self.last_trigger=-1e9
        elif self.aborted:
            self.note(now,"crate_stomp_stage_ignored",stage=stage,reason="interaction aborted; awaiting new into");return
        elif stage=="loop":
            if self.aborted or self.phase not in ("into","loop"):
                self.note(now,"crate_stomp_stage_ignored",stage=stage,reason="loop without active into/loop interaction");return
            if self.phase!="loop":
                self.loop_cycle_fired=False;self.loop_last_clock=None
            elif self.loop_last_clock is not None and self.clock>0.52 and float(clock or 0)<0.21:
                self.loop_cycle_fired=False
            self.phase="loop"
        elif stage=="end":
            if self.end_fired:return
            if self.phase!="end":self.exit_started=now
            self.phase="end";self.last=now;self.clock=float(clock or 0)
            if duration>0 and self.clock>=.18*duration:self.finish(now,"18% exit")
            return
        self.last=now
        previous_clock=self.loop_last_clock
        self.clock=float(clock or 0)
        if stage=="end":return
        marker=0.56
        if stage=="into":
            if not self.into_fired and marker<=self.clock<=marker+0.21:
                self.into_fired=True;self.strike(now,"into")
        elif stage=="loop":
            crossed=(previous_clock is None and self.clock>=marker) or (previous_clock is not None and previous_clock<marker<=self.clock)
            if crossed and not self.loop_cycle_fired:
                self.loop_cycle_fired=bool(self.strike(now,"loop"))
            self.loop_last_clock=self.clock

    def abort(self,now,reason):
        if self.end_fired and self.phase=="end":
            self.note(now,"crate_late_abort_ignored",reason=reason)
            return
        self.aborted=True;self.phase="abort";self.into_fired=False;self.end_fired=False
        self.loop_cycle_fired=False;self.loop_last_clock=None
        self.output_events.clear();self.cancel_effects=True
        self.note(now,"crate_stomp_aborted",reason=reason,terminal_until_new_into=True)

    def audio(self,name,now):
        n=leaf(name).removeprefix("snd_")
        if n.startswith("plr_kick_wooden_crate_") and n.endswith("_abort"):
            self.abort(now,"abort audio");return
        if (self.phase=="end" and not self.end_fired and n.startswith(self.WOOD)
                and 0<=now-self.exit_started<=1.2):
            self.finish(now,"exit wood crash")
            return
        if self.aborted or self.phase not in ("into","loop"):
            if n.startswith(self.WOOD):
                self.note(now,"crate_end_audio_ignored",cue=n,reason="end animation is authoritative")
            return
        if n.startswith(self.WOOD):
            self.note(now,"crate_end_audio_ignored",cue=n,reason="end animation is authoritative");return
        if n.startswith("unified_interactions_kick_wood_crate"):
            stage=self.phase
        elif n.startswith("plr_kick_wooden_crate_"):
            stage=n.rsplit("_",1)[-1]
        else:return
        if stage not in ("into","loop") or stage!=self.phase:return
        self.cue=now;self.cue_phase=stage
        if stage=="into" and not self.into_fired and 0<=now-self.last<0.22 and self.clock>=0.32:
            self.into_fired=True;self.strike(now,"into")
        elif stage=="loop" and not self.loop_cycle_fired and 0<=now-self.last<0.22 and self.clock>=0.32:
            self.loop_cycle_fired=self.strike(now,"loop")

    def strike(self,now,stage):
        if self.aborted or stage not in ("into","loop") or now-self.last_trigger<0.24:return False
        self.last_trigger=now;self.at=now
        power=20 if stage=="into" else 25
        self.output_events.append((stage,now,power))
        self.note(now,"crate_stomp_scheduled",phase=stage,power=power,output_delay_ms=100,cooldown_ms=240,trigger="animation marker or phase-matched audio")
        return True

    def drain_output_events(self):
        events=self.output_events;self.output_events=[];return events

    def consume_cancel_request(self):
        value=self.cancel_effects;self.cancel_effects=False;return value

    def sample(self,now):
        return ZERO,-1,None

class StealthStrangle:
    """Bonecrack primary (+100 ms); main-animation-relative fallback (+100 ms)."""
    PATTERN = re.compile(r"sk012_mmax_fby_cu_attack_stealth_strangle_(into|start|end)$")
    BONECRACK_DELAY = 0.100
    # Prior capture: main start 218.535s; bonecrack_03 219.364s (+0.829s).
    # The fallback waits another 100ms, hence 0.929s from the main start.
    FALLBACK_MAIN_CLOCK = 0.929

    def __init__(self,note):
        self.note=note
        self.interaction_start=-1e9
        self.main_start=None
        self.last=-1e9
        self.fallback=-1e9
        self.snap_at=-1e9
        self.closed=False
        self.phase=None
        self.main_control=None
        self.main_clock=0.0
        self.main_duration=0.0

    def animation(self,key,clock,duration,now,control=None):
        m=self.PATTERN.fullmatch(key)
        if not m:return
        phase=m.group(1)
        gap=now-self.last
        if phase=="into":
            new_episode=(self.phase is None or gap>0.52 or self.phase=="end")
            if new_episode:
                self.interaction_start=now-max(0.0,min(2.0,float(clock or 0.0)))
                self.main_start=None
                self.fallback=-1e9
                self.snap_at=-1e9
                self.closed=False
                self.note(now,"stealth_strangle_armed",phase=phase,
                          reference="into animation",fallback_pending=True)
        elif phase=="start":
            candidate_start=now-max(0.0,float(clock or 0.0))
            new_main=(self.main_start is None or
                      abs(candidate_start-self.main_start)>0.25 or gap>0.52)
            if new_main and not self.closed:
                self.main_start=candidate_start
                if self.interaction_start<-1e8:
                    self.interaction_start=candidate_start
                self.fallback=self.main_start+self.FALLBACK_MAIN_CLOCK
                self.main_control=str(control) if control is not None else None
                self.note(now,"stealth_strangle_main_clock_armed",
                          main_start_ms=round(self.main_start*1000),
                          fallback_offset_ms=round(self.FALLBACK_MAIN_CLOCK*1000),
                          fallback_at_ms=round(self.fallback*1000),
                          basis="main animation clock; bonecrack_03 observed at +829ms; +100ms fallback grace")
            if self.interaction_start<-1e8:
                self.interaction_start=candidate_start
        self.last=now
        self.phase=phase
        self.main_clock=float(clock or 0.0) if phase=="start" else self.main_clock
        self.main_duration=float(duration or 0.0) if phase=="start" else self.main_duration

    def audio(self,name,now,row=None):
        n=leaf(name).removeprefix("snd_")
        if self.phase not in ("into","start") or self.closed or now-self.last>0.24:
            return
        cue_match=("bonecrack" in n or
                   n=="foley_spec_att_strangle_back_end_neckbreak")
        if cue_match and self.main_start is not None and 0<=now-self.main_start<=2.2:
            self.closed=True
            self.snap_at=now+self.BONECRACK_DELAY
            self.note(now,"stealth_strangle_bonecrack",
                      cue=n,route=(row or {}).get("identity_route"),
                      output_delay_ms=100,
                      output_at_ms=round(self.snap_at*1000),
                      main_clock_age_ms=round((now-self.main_start)*1000))

    def tick(self,now):
        if (self.phase=="start" and not self.closed and
                self.main_clock>=self.FALLBACK_MAIN_CLOCK and
                0<=now-self.last<0.22):
            self.closed=True
            self.snap_at=now
            self.note(now,"stealth_strangle_fallback",
                      output_delay_ms=0,
                      output_at_ms=round(self.snap_at*1000),
                      main_clock_s=round(self.main_clock,5),
                      basis="main animation clock >= 929ms; includes 100ms fallback grace")

    def sample(self,now):
        if self.phase in ("into","start") and not self.closed and now-self.last<0.19:
            origin=self.interaction_start if self.interaction_start>-1e8 else now
            pressure=round(5+5*min(1.0,max(0.0,(now-origin)/1.5)))
            return (pressure,pressure,0,0),25,"Stealth strangle tension"
        age=now-self.snap_at
        if 0<=age<0.515:
            impulse=30 if age<0.040 else 10 if 0.070<=age<0.115 else 0
            main=round(100*max(0.0,1.0-max(0.0,age-0.085)/0.430)**1.15)
            return (impulse,impulse,main,main),100,"Stealth strangle final impact"
        return ZERO,-1,None

class StealthMeleeObserver:
    """Observation-only correlation window for non-strangle stealth takedowns."""
    def __init__(self, note):
        self.note = note
        self.active_until = -1e9
        self.last_candidate = -1e9
        self.audio_history = deque(maxlen=64)

    def animation(self, path, control, clock, duration, now):
        n = leaf(path)
        # Shiv executions can contain "stealth" in their clip names but are
        # also available outside stealth; keep that family explicitly separate.
        if "stealth" not in n or "strangle" in n or "shiv" in n:
            return
        self.last_candidate = now
        self.active_until = max(self.active_until, now + 5.0)
        self.note(now, "stealth_melee_animation_candidate",
                  animation=n, control=control, clock_s=clock,
                  duration_s=duration, observation_only=True,
                  correlation_window_ms=5000)
        recent = [x for x in self.audio_history if now-x["time"] <= 0.75]
        for item in recent:
            self.note(now, "stealth_melee_preceding_audio",
                      cue=item["name"], route=item["route"],
                      age_ms=round((now-item["time"])*1000),
                      observation_only=True)

    def audio(self, row, now):
        name = leaf(row.get("name"))
        route = row.get("identity_route")
        self.audio_history.append({"time": now, "name": name, "route": route})
        if now <= self.active_until:
            self.note(now, "stealth_melee_audio_candidate",
                      cue=name, route=route,
                      result=row.get("result"), paused=row.get("paused", False),
                      since_animation_ms=round((now-self.last_candidate)*1000),
                      observation_only=True)

    def event(self, row, now):
        if now <= self.active_until:
            self.note(now, "stealth_melee_event_candidate",
                      event_type=row.get("type"), name=row.get("name"),
                      details=row.get("details"), observation_only=True)


class ShotgunFire:
    """Test 04 shotgun arming/confirmation state machine."""
    def __init__(self,note):
        self.note=note
        self.selected=False
        self.context_until=-1e9
        self.draw_serial=0
        self.draw_arms=deque(maxlen=8)
        self.draw_anim_seen={}
        self.request_arms=deque(maxlen=8)
        self.fire_seen=deque(maxlen=64)
        self.last_fire_default_at=-1e9
        self.fire_count=0
        self.pulses=[]

    def _arm_draw(self,now,source,path=None):
        self.draw_serial+=1
        self.draw_arms.append({"at":now,"until":now+1.25,
                               "serial":self.draw_serial,
                               "source":source,"path":path})
        self.note(now,"shotgun_draw_armed",source=source,path=path,
                  window_ms=1250,draw_serial=self.draw_serial)

    def animation(self,path,control,clock,now):
        p=str(path).replace("\\","/").lower()
        n=p.rsplit("/",1)[-1]
        if "/mmax/" not in p:return
        if "attack_shotgun_execute_grab" in n:
            self.context_until=max(self.context_until,now+8.0)
            key=(control,"execution:"+n)
            old=self.draw_anim_seen.get(key)
            fresh=(old is None or now-old["seen"]>.65 or
                   (isinstance(clock,(int,float)) and isinstance(old.get("clock"),(int,float)) ) and clock<old["clock"]-.12)
            self.draw_anim_seen[key]={"seen":now,"clock":clock}
            if fresh:
                self._arm_draw(now,"shotgun execution animation",n)
        if "attack_shotgun_drawn_aim_timeblend" in n:
            self.context_until=max(self.context_until,now+8.0)
            self.note(now,"shotgun_context_observed",source="aim_timeblend",
                      path=n,window_ms=8000)
        if "attack_shotgun_drawn_shoot_fwd_draw" in n:
            self.context_until=max(self.context_until,now+8.0)
            key=(control,n)
            old=self.draw_anim_seen.get(key)
            fresh=(old is None or now-old["seen"]>.65 or
                   (isinstance(clock,(int,float)) and
                    isinstance(old.get("clock"),(int,float)) and
                    clock<old["clock"]-.12))
            self.draw_anim_seen[key]={"seen":now,"clock":clock}
            if fresh:
                self._arm_draw(now,"shotgun drawn animation",n)

    def event(self,row,now,inside):
        typ=row.get("type")
        name=str(row.get("name") or "")
        name_key=name.lower()
        details=row.get("details") or row
        if typ=="game_event" and name_key=="shotgun.fired":
            self.note(now,"shotgun_game_event_confirmation",
                      draw_arms=len(self.draw_arms),selected=self.selected,
                      context_active=now<=self.context_until,
                      interpretation="independent confirmation; not the haptic trigger")
        if typ=="weapon_selection_candidate":
            if name_key=="selectshotgun":
                self.selected=True
                self.context_until=max(self.context_until,now+30.0)
                self.note(now,"shotgun_selection_confirmed",source=name,
                          context_ms=30000)
            elif name_key in ("selectharpoon","selectthunderstick","selectsideburner","selectsniper"):
                self.selected=False
                self.note(now,"shotgun_selection_cleared",source=name)
        if typ=="weapon_signal_candidate" and name=="weapon_fire_request":
            phase=details.get("phase")
            if phase=="pressed" and not inside:
                context=self.selected or now<=self.context_until
                if context:
                    self.request_arms.append({
                        "at":now,"until":now+1.25,
                        "draw_serial":self.draw_serial,"phase":phase
                    })
                    self.note(now,"shotgun_request_armed",phase=phase,
                              window_ms=1250,selected=self.selected,
                              context_remaining_ms=max(0,round((self.context_until-now)*1000)),
                              draw_serial=self.draw_serial)
                else:
                    self.note(now,"shotgun_request_rejected",
                              reason="shotgun context not established")
            elif phase=="pressed" and inside:
                self.note(now,"shotgun_request_rejected",
                          reason="player occupancy indicates inside vehicle")

    def _fire_signature(self,row):
        return (row.get("call"),row.get("handle"),row.get("call_utc_ms"))

    def _fire(self,row,now):
        sig=self._fire_signature(row)
        if any(x is not None for x in sig) and sig in self.fire_seen:
            self.note(now,"shotgun_fire_ignored",reason="same FMOD event observation repeated",
                      signature=sig)
            return
        if all(x is None for x in sig) and now-self.last_fire_default_at<0.025:
            self.note(now,"shotgun_fire_ignored",reason="25ms duplicate observation guard")
            return
        self.fire_seen.append(sig)
        self.last_fire_default_at=now
        while self.draw_arms and self.draw_arms[0]["until"]<now:
            self.draw_arms.popleft()
        while self.request_arms and self.request_arms[0]["until"]<now:
            self.request_arms.popleft()
        arm=None;kind=None
        if self.draw_arms:
            arm=self.draw_arms.popleft();kind="draw"
        else:
            for i,candidate in enumerate(self.request_arms):
                if candidate["until"]>=now and candidate["draw_serial"]==self.draw_serial:
                    arm=candidate;kind="player_request_fallback"
                    del self.request_arms[i]
                    break
        if arm is None:
            self.note(now,"shotgun_fire_ignored",
                      reason="no valid draw arm or eligible player-request fallback",
                      selected=self.selected,
                      context_remaining_ms=max(0,round((self.context_until-now)*1000)))
            return
        self.fire_count+=1
        execution= "execution" in str(arm.get("source") or "").lower()
        self.pulses.append((now,execution))
        self.note(now,"shotgun_fire_confirmed",arm=kind,
                  arm_source=arm.get("source"),effect_family="execution" if execution else "standard",
                  arm_age_ms=round((now-arm["at"])*1000),
                  delay_ms=0,effect_number=self.fire_count,
                  waveform="100% four channels; 60ms hold; 850ms decay; 90% tail")
        self.request_arms=deque((q for q in self.request_arms if q["until"]>=now),maxlen=8)

    def audio(self,row,now):
        name=str(row.get("name") or "").replace("\\","/").lower().rsplit("/",1)[-1]
        route=row.get("identity_route")
        if row.get("result") not in (0,None) or row.get("paused"):return
        if name=="plr_shotgun_draw" and route=="event_getInfo":
            self.context_until=max(self.context_until,now+8.0)
            self._arm_draw(now,"plr_shotgun_draw / event_getInfo")
            return
        if name.startswith("shotgun_fire_") and route=="event_getInfo":
            self.note(now,"shotgun_fire_family_event",
                      cue=name,route=route,draw_arms=len(self.draw_arms),
                      interpretation="authoritative event-family firing candidate")
            self._fire(row,now)
            return
        if name.startswith("shotgun_fire_"):
            self.note(now,"shotgun_fire_non_event_route_observed",
                      cue=name,route=route,
                      interpretation="diagnostic only; event_getInfo route is authoritative")
            return
        if name=="plr_shotgun_redraw":
            self.note(now,"shotgun_redraw_observed_only",route=route)

    def sample(self,now):
        self.pulses=[(t,is_execution) for t,is_execution in self.pulses if now-t<0.91]
        values=[]
        for start,is_execution in self.pulses:
            age=now-start
            if age<0:continue
            gain=1.0 if age<0.06 else 0.90*max(0.0,1.0-(age-0.06)/0.85)**1.15
            values.append((round(100*gain),is_execution))
        if not values:return ZERO,-1,None
        v=max(x[0] for x in values)
        execution=any(is_execution for value,is_execution in values if value==v)
        if execution:return (v,v,v,v),100,"Shotgun execution"
        return (v,v,v,v),96,"Shotgun shot"

class Evade:
    """Use clip progress for turns and the sound-confirmed roll phase for forward evades."""
    NEW_EVADE = {
        "sk012_mmax_fby_cu_evade_into_120l.ban",
        "sk012_mmax_fby_cu_evade_into_120r.ban",
        "sk012_mmax_fby_cu_evade_into_180l.ban",
        "sk012_mmax_fby_cu_evade_into_180r.ban",
    }
    PROGRESS_TRIGGER = 0.89

    def __init__(self, note):
        self.note = note
        self.last_output = -1e9
        self.new_suppress_until = -1e9
        self.track=None
        self.audio_at=-1e9
        self.forward=None
        self.pending = []

    def input_sample(self, state, now):
        if not state:
            return
        buttons = state.get("buttons", {})
        b = bool(buttons.get("b"))
        lx = float(state.get("lx", 0) or 0)
        ly = float(state.get("ly", 0) or 0)
        old = getattr(self, "_last_input_b", False)
        self._last_input_b = b
        if b and not old:
            direction = "backward" if ly < -0.35 else (
                "left" if lx < -0.35 else ("right" if lx > 0.35 else None))
            if direction:
                self.note(now, "evade_input_candidate", direction=direction,
                          lx=round(lx, 3), ly=round(ly, 3), button="B",
                          interpretation="correlation marker only; not a haptic trigger")

    def animation(self,path,control,clock,duration,now):
        path=path.lower().replace(chr(92),'/')
        n=path.rsplit('/',1)[-1]
        if '/mmax/' not in path or duration<=0:return
        clock=float(clock or 0)
        directional=n in self.NEW_EVADE
        if not directional:
            # Recovery clips include long idle/run tails. Only their first roll
            # segment is relevant, and only after a player roll sound.
            if not n.startswith('sk012_mmax_fby_cu_evade_to_'):return
            if clock<.22:self.forward=(path,control,clock,duration,now)
            if not 0<=now-self.audio_at<.8 or now<self.new_suppress_until:return
            # A late tail of the preceding roll can overlap a fresh sound.
            # Require a matching early sample before trusting its clock.
            if clock>=.22 and (not self.forward or self.forward[:2]!=(path,control)
                    or self.forward[-1]<self.audio_at-.10):return
            duration=min(duration,.30/self.PROGRESS_TRIGGER)
        elif now-self.last_output>.45:
            self.new_suppress_until=now+.55
            self.audio_at=-1e9
        if now-self.last_output<=.45:return
        q=self.track
        key=(n,control)
        if q and q['key']!=key and now-q['seen']<.20:
            if q['directional'] or not directional:return
        if not q or key!=q['key'] or now-q['seen']>.28 or clock<q['clock']-.12:
            if clock>duration*1.10 and directional:return
            q=self.track=dict(key=key,clock=clock,seen=now,due=None,directional=directional)
        dt=now-q['seen'];dc=clock-q['clock']
        remain=duration*self.PROGRESS_TRIGGER-clock
        if remain<=0:
            self.fire(now,'observed')
            return
        if dt>.004 and dc>0:
            rate=min(1.5,dc/dt)
            eta=remain/rate
            q['due']=now+eta if eta<=.085 else None
        elif dc<0 or dt>.004:q['due']=None
        q.update(seen=now,clock=clock)

    def fire(self,now,source):
        self.track=None;self.audio_at=-1e9
        if now-self.last_output<=.45:return
        self.last_output=now
        self.new_suppress_until=now+.45
        self.pending.append((now,source))
        self.note(now,'evade_triggered',source=source,target_percent=89)

    def audio(self,row,now):
        name=leaf(row.get('name') or '')
        route=row.get('identity_route')
        if not ((name=='plr_foley_evade' and route=='event_getInfo') or
                (name.startswith('snd_max_evade_roll_') and route=='sound_getName')):return
        if now<=self.new_suppress_until or now-self.audio_at<.45:return
        self.audio_at=now
        if self.forward and 0<=now-self.forward[-1]<.10:
            self.animation(*self.forward[:-1],now)

    def cancel(self):
        self.track=None;self.audio_at=-1e9;self.forward=None

    def sample(self, now):
        q=self.track
        if q and now-q['seen']>.20:
            self.track=None
            if not q['directional'] and .30<=now-self.audio_at<.55:self.fire(now,'lost clock fallback')
        elif q and q['due'] is not None and now>=q['due']:self.fire(now,'predicted')
        elif not q and .30<=now-self.audio_at<.55:self.fire(now,'audio fallback')
        self.pending = [p for p in self.pending if now-p[0] < 0.23]
        for start, source in self.pending:
            age = now-start
            if 0 <= age < 0.23:
                gain = 1.0 if age < 0.05 else max(0.0, 1.0-(age-0.05)/0.18)**1.15
                v = round(12*gain)
                return (0, 0, v, v), 52, "Evade movement"
        return ZERO, -1, None

class BailoutRoll:
    """Test 03 vehicle-occupancy-confirmed bailout body-roll state machine."""
    FOOT_RE=re.compile(r"^sk012_mmax_fb[yp]_(?:gn_(?:idle_relax_add_(?:exist|breathe)|walk_|jog_|run_|sprint|fall_)|tr_jump_)")
    EXIT_TOKENS=("_vg_exit_","_vg_abandon_","_pulled_out_exit","_pulled_out_land","_pulled_out_flight")
    def __init__(self,note):
        self.note=note
        self.position="unknown"
        self.evidence_at=-1e9
        self.transition_until=-1e9
        self.sniper_until=-1e9
        self.camera_inside=False
        self.vehicle=None
        self.vehicle_at=-1e9
        self.last_conflict=-1e9
        self.cycle="idle"
        self.arm=None
        self.used=False
        self.exit_serial=0
        self.start=-1e9
        self.abandon_seen={}

    def inside(self,now):
        if self.position!="unknown":
            return self.position in ("driver","sniper")
        return self.camera_inside and self.vehicle is True and now-self.vehicle_at<1.0

    def _position(self,state,now,source):
        if now<self.evidence_at:return
        self.evidence_at=now
        if state==self.position:return
        old=self.position
        self.position=state
        self.note(now,"vehicle_occupancy",previous=old,state=state,source=source)

    @staticmethod
    def _combat_family(name):
        return any(x in name for x in (
            "attack","evade","counter","parry","fury","block","stun",
            "combo","finisher","takedown","disarm","shield","shiv",
            "limb","wrestle","strike","hit","roll_to_run"
        ))

    def animation_row(self,row,now):
        paths=row.get("clip_paths") or []
        if isinstance(paths,str):paths=[paths]
        paths=[str(p).replace("\\","/").lower() for p in paths]
        names=[p.rsplit("/",1)[-1] for p in paths]
        weight=float(row.get("weight",1) or 0)
        if weight<0.15:return
        control=str(row.get("control") or "unknown")
        clock=float(row.get("clock_s",0.0) or 0.0)
        abandon_names=[n for n in names if "abandon_driverside" in n]
        has_abandon=bool(abandon_names)
        abandon_fresh=False
        for n in abandon_names:
            key=(control,n)
            old=self.abandon_seen.get(key)
            fresh=(old is None or now-old["seen"]>0.65 or clock<old["clock"]-0.12)
            self.abandon_seen[key]={"seen":now,"clock":clock}
            abandon_fresh=abandon_fresh or fresh
        previous=self.position
        was_driver=(self.position=="driver" or
                    (self.position=="unknown" and self.camera_inside and
                     self.vehicle is True and now-self.vehicle_at<1.0))
        was_inside=(self.position in ("driver","sniper") or
                    (self.position=="unknown" and self.inside(now)))

        for path,n in zip(paths,names):
            if "/mmax/" not in path:continue
            if "/vehicle/" in path:
                if any(token in n for token in self.EXIT_TOKENS):
                    self.transition_until=now+.22
                    self._position("foot",now,n)
                elif "_vg_enter_" in n:
                    if "_sit" in n:
                        self._position("driver",now,n)
                    elif self.position!="driver":
                        self.transition_until=now+.25
                        if self.position=="unknown":
                            self._position("foot",now,"entry pending")
                elif "sniper_disengage_into_rear" in n:
                    self.transition_until=now+.25
                    self._position("foot",now,n)
                elif "sniper_" in n and now>=self.transition_until:
                    if "into_driver" in n:
                        self.sniper_until=now
                        self._position("driver",now,n)
                    else:
                        self.sniper_until=now+.45
                        self._position("sniper",now,n)
                elif ("_vg_drive_" in n or "_seat_" in n) and now>=max(self.transition_until,self.sniper_until):
                    self._position("driver",now,n)
            elif self.FOOT_RE.search(n) or (
                "/combat/" in path and self._combat_family(n) and
                "_seat_" not in n and "incar" not in n
            ):
                self._position("foot",now,n)

        if previous not in ("driver","sniper") and self.position in ("driver","sniper") and self.cycle!="idle":
            self.cycle="idle";self.arm=None;self.used=False
            self.abandon_seen.clear()
            self.note(now,"bailout_cycle_reset",source="confirmed occupancy re-entry",
                      state=self.position)

        if has_abandon and abandon_fresh:
            if self.cycle in ("armed","consumed"):
                self.note(now,"bailout_duplicate_abandon_ignored",
                          cycle=self.cycle,exit_serial=self.exit_serial,
                          control=control,clock=clock)
            elif was_driver and was_inside:
                self.exit_serial+=1
                self.cycle="armed";self.used=False
                self.arm={"at":now,"until":now+5.0,"serial":self.exit_serial,
                          "source":"abandon_driverside"}
                self.note(now,"bailout_armed",occupancy_before=previous,
                          occupancy_after=self.position,window_ms=5000,
                          exit_serial=self.exit_serial)
            else:
                self.note(now,"bailout_arm_rejected",occupancy_before=previous,
                          production_inside_before=was_inside,
                          camera_inside=self.camera_inside,
                          vehicle_candidate=self.vehicle,
                          vehicle_age_ms=round((now-self.vehicle_at)*1000)
                          if self.vehicle_at>-1e8 else None)
        for n in names:
            if "fetal_pose_v1" in n:
                self.note(now,"bailout_fetal_pose_observed",
                          active_arm=bool(self.arm and now<=self.arm["until"]),
                          effect_trigger=False)

    def event(self,row,now):
        typ=row.get("type")
        name=str(row.get("name") or "").lower()
        details=row.get("details") or row
        if typ=="player_vehicle_candidate":
            inside=details.get("inside",row.get("inside"))
            if inside is not None:
                if self.position!="unknown" and bool(inside)!=self.inside(now):
                    if now-self.last_conflict>.75:
                        self.last_conflict=now
                        self.note(now,"vehicle_occupancy_disagreement",
                                  legacy=bool(inside),selected=self.position)
                    self.vehicle=bool(inside);self.vehicle_at=now
                    return
                self.vehicle=bool(inside);self.vehicle_at=now
                self.note(now,"player_vehicle_candidate",inside=bool(inside),
                          position=self.position)
        if typ=="weapon_signal_candidate" and name in ("arbiter_vehicle_state","player_vehicle_speed"):
            key=details.get("vehicle");state=details.get("state");value=details.get("value")
            if key and isinstance(value,(int,float)):
                if (self.position=="unknown" and now>self.transition_until and
                    self.inside(now) and name=="arbiter_vehicle_state" and state=="gear"):
                    self._position("driver",now,"vehicle gear telemetry")
        if typ=="game_event":
            if name=="signature_sniper_rifle.show":
                self.sniper_until=now+.45
                self._position("sniper",now,name)
            if name in ("cam.activate.player.driving","cam.activate.in.vehicle.combat"):
                self.camera_inside=True
                self.note(now,"vehicle_camera_state",inside=True,source=name)
            elif name=="cam.deactivate.player.driving":
                self.camera_inside=False
                self.note(now,"vehicle_camera_state",inside=False,source=name)

    @staticmethod
    def _is_bodyroll(name,route):
        if route!="event_getInfo":return False
        return (name.startswith("npc_bodyroll_") or
                name.startswith("scav_foley_bodyroll") or
                (name.startswith("surf_") and "_roll_" in name))

    def audio(self,row,now):
        raw=str(row.get("name") or "").replace("\\","/").lower().rsplit("/",1)[-1]
        route=row.get("identity_route")
        if raw=="plr_foley_bodyfall":
            self.note(now,"bailout_bodyfall_observed_only",cue=raw)
        if not self._is_bodyroll(raw,route):return
        q=self.arm
        if not q or now>q["until"] or self.cycle!="armed" or self.position!="foot":
            self.note(now,"bailout_bodyroll_ignored",cue=raw,
                      reason="no live confirmed-occupancy abandonment arm or Max is not confirmed on foot",
                      cycle=self.cycle,position=self.position)
            return
        if self.used:
            self.note(now,"bailout_bodyroll_ignored",cue=raw,
                      reason="one-shot already consumed for this exit")
            return
        self.used=True;self.cycle="consumed";self.start=now
        self.note(now,"bailout_bodyroll_confirmed",cue=raw,
                  arm_age_ms=round((now-q["at"])*1000),
                  exit_serial=q["serial"],one_shot=True,
                  levels=[0,0,26,12],duration_ms=360)

    def sample(self,now):
        age=now-self.start
        if not 0<=age<.36:return ZERO,-1,None
        envelope=max(0.0,1.0-age/.36)
        left=(26 if age%0.09<0.05 else 9)*envelope
        right=12*envelope
        return (0,0,left,right),74,"Bailout body-roll"

class Boost:
    HOLD = 0.8
    FADE = 0.6
    DUPLICATE_WINDOW = 0.120

    def __init__(self, note):
        self.note = note
        self.start = -1e9
        self.last = -1e9
        self.last_identity = None
        self.last_signature = None

    def trigger(self, now, source, identity=None, signature=None):
        # Exact event identity catches duplicate delivery regardless of timing.
        if identity is not None and identity == self.last_identity:
            self.note(now, "boost_duplicate_suppressed", source=source,
                      reason="same telemetry event identity",
                      elapsed_ms=round((now-self.last)*1000))
            return False
        # A very short same-source/caller debounce catches duplicate hook delivery,
        # but does not block legitimate retriggers seconds later.
        if (signature is not None and signature == self.last_signature and
                0 <= now-self.last < self.DUPLICATE_WINDOW):
            self.note(now, "boost_duplicate_suppressed", source=source,
                      reason="same caller/thread inside 120ms duplicate window",
                      elapsed_ms=round((now-self.last)*1000))
            return False
        self.start = now
        self.last = now
        self.last_identity = identity
        self.last_signature = signature
        self.note(now, "boost_confirmed", source=source,
                  hold_ms=800, recovery_ms=600,
                  trigger_target_percent=32,
                  duplicate_guard_ms=120,
                  event_identity=identity,
                  retrigger_policy="accept new event immediately; restart boost envelope")
        return True

    def sample(self, now):
        age = now-self.start
        if not 0 <= age < self.HOLD+self.FADE:
            return ZERO, -1, None
        gain = 1.0 if age < self.HOLD else 1.0-smooth01((age-self.HOLD)/self.FADE)
        v = round(32*gain)
        return (v, v, 0, 0), 80, "Vehicle boost"

class HybridEngine:
    def __init__(self, note, reverse_threshold_ms=100):
        self.note=note
        self.jimmy=JimmyBar(note,reverse_threshold_ms)
        self.crate=CrateStomp(note)
        self.stealth=StealthStrangle(note)
        self.stealth_melee=StealthMeleeObserver(note)
        self.shotgun=ShotgunFire(note)
        self.evade=Evade(note)
        self.bailout=BailoutRoll(note)
        self.boost=Boost(note)
        self.effects=[]
        self.last_vehicle_shot=-1e9
        self.latest={}
        self.owner_evidence_seen=set()
        self.last_candidates=[]

    def process(self,row,now):
        typ=row.get("type")
        self.latest[typ]=row
        if typ=="animation_playback":
            paths=row.get("clip_paths") or []
            if isinstance(paths,str):paths=[paths]
            owner=row.get("owner")
            actor_hint=row.get("asset_actor_hint","")
            owner_text=str(owner or "").strip().lower()
            if owner=="Max":
                is_max=True
                owner_confidence="confirmed_player_owner"
            elif owner_text in ("", "actor unresolved", "unknown", "unresolved") and actor_hint=="Max asset candidate":
                is_max=True
                owner_confidence="max_asset_path_only"
            else:
                is_max=False
                owner_confidence="not_player_or_explicit_other_owner"
            control=str(row.get("control") or "unknown")
            evidence_key=(control,row.get("clip_fingerprint"),tuple(paths),owner_confidence,str(owner))
            if evidence_key not in self.owner_evidence_seen:
                self.owner_evidence_seen.add(evidence_key)
                if is_max:
                    self.note(now,"animation_owner_evidence",
                              owner_status=owner,asset_actor_hint=actor_hint,
                              confidence=owner_confidence,control=control,
                              clip_fingerprint=row.get("clip_fingerprint"),
                              paths=paths,
                              interpretation=("player owner confirmed" if owner_confidence=="confirmed_player_owner"
                                              else "Max-specific asset path accepted as candidate; runtime player ownership remains unresolved"))
                elif actor_hint=="Max asset candidate":
                    self.note(now,"animation_owner_rejected",
                              owner_status=owner,asset_actor_hint=actor_hint,
                              confidence=owner_confidence,control=control,
                              clip_fingerprint=row.get("clip_fingerprint"),paths=paths,
                              interpretation="explicit non-player owner overrides Max-specific resource path")
            if not is_max:return
            clock=row.get("clock_s",0.0)
            previous_position=self.bailout.position
            self.bailout.animation_row(row,now)
            if self.bailout.position=="driver" and previous_position!="driver":
                self.shotgun.draw_arms.clear()
                self.shotgun.request_arms.clear()
            for path in paths:
                p=str(path).replace("\\","/").lower()
                n=leaf(p)
                self.jimmy.animation({**row,"clip_paths":[path]},now)
                if not self.bailout.inside(now):
                    self.shotgun.animation(path,control,clock,now)
                else:
                    self.shotgun.draw_arms.clear()
                    self.shotgun.request_arms.clear()
                if not self.bailout.inside(now):
                    self.evade.animation(path,control,clock,float(row.get("duration_s",0) or 0),now)
                else:self.evade.cancel()
                self.stealth.animation(n,float(clock or 0),
                                       float(row.get("duration_s",0) or 0),now,
                                       control=control)
                self.stealth_melee.animation(path, control, float(clock or 0),
                                             float(row.get("duration_s",0) or 0), now)
                if n.startswith(self.crate.PREFIX):
                    if float(row.get("weight",1) or 0)>=0.025:
                        self.crate.pose(n,float(clock or 0),now,float(row.get("duration_s") or 0))
        elif typ=="audio_playback":
            if row.get("result") not in (0,None) or row.get("paused"):
                return
            name=str(row.get("name") or "")
            route=row.get("identity_route")
            self.jimmy.audio(name,now,row)
            if self.jimmy.consume_cancel_request():
                before = len(self.effects)
                self.effects = [e for e in self.effects
                                if not e.name.startswith("Jimmy Bar")]
                self.note(now, "jimmybar_previous_effects_cancelled",
                          removed_effects=before-len(self.effects),
                          reason="FMOD break completion cue took exclusive ownership")
            self.crate.audio(name,now)
            self.stealth.audio(name,now,row)
            self.stealth_melee.audio(row,now)
            if not self.bailout.inside(now):
                self.shotgun.audio(row,now)
            else:
                self.shotgun.draw_arms.clear()
                self.shotgun.request_arms.clear()
            if not self.bailout.inside(now):self.evade.audio(row,now)
            self.bailout.audio(row,now)
            leafname=leaf(name).removeprefix("snd_")
            if leafname in ("eng_boost_start","veh_boost_lvl01",
                            "veh_boost_lvl02","veh_boost_lvl03",
                            "veh_rammerhead_boost","rammerhead_boost","boost_on"):
                self.note(now,"boost_audio_candidate",cue=leafname,route=route)
        elif typ=="vehicle_telemetry":
            if str(row.get("id"))=="0":
                details=row.get("details") or {}
                driver_confirmed=(self.bailout.position=="driver")
                eligible=row.get("eligible",details.get("eligible",True)) is not False
                vehicle_match=details.get("vehicle_match",row.get("vehicle_match",True)) is not False
                if driver_confirmed and eligible and vehicle_match:
                    event_stamp = (row.get("agent_utc_ms") or row.get("host_utc_ms") or
                                   row.get("event_time_elapsed_ms") or row.get("host_ms"))
                    identity = ((event_stamp, details.get("caller_rva"),
                                 details.get("thread_id"), details.get("vehicle"))
                                if event_stamp is not None else None)
                    signature = (details.get("caller_rva"), details.get("thread_id"),
                                 details.get("vehicle"))
                    self.boost.trigger(now,
                        "Player-driver vehicle telemetry ID 0 · Boost entry",
                        identity=identity, signature=signature)
                else:
                    self.note(now,"boost_candidate_rejected",
                              reason="player-driver occupancy or vehicle match not confirmed",
                              position=self.bailout.position,eligible=eligible,
                              vehicle_match=vehicle_match,
                              vehicle=details.get("vehicle"))
            elif str(row.get("id"))=="11":
                self.note(now,"vehicle_shotgun_signal_observed",label=row.get("label"))
        elif typ in ("game_event","graph_output","event_registration",
                     "weapon_signal_candidate","weapon_selection_candidate",
                     "player_vehicle_candidate","camera_shake_candidate",
                     "combat_move","parry_progress","unblockable_icon",
                     "boarding_action","binding_call","binding_return","effect_resource_candidate","event"):
            self.bailout.event(row,now)
            if self.bailout.inside(now):
                self.shotgun.draw_arms.clear()
                self.shotgun.request_arms.clear()
            self.shotgun.event(row,now,self.bailout.inside(now))
            self.jimmy.process_event(row,now)
            self.stealth_melee.event(row,now)
            if typ=="binding_call" and row.get("name")=="interaction.SetNamedFailEntry":
                self.note(now,"interaction_fail_entry_binding_call_observed",
                          strings=row.get("strings"),args=row.get("args"),
                          interpretation="named failure branch configured; not a failure outcome")
            if typ=="game_event" and "mash_jimmybar_pressed" in str(row.get("name","")):
                self.jimmy.audio(row.get("name"),now,row)
        elif typ=="native_request":
            self.note(now,"native_rumble_request_observed",
                      left=row.get("left"),right=row.get("right"),
                      caller=row.get("caller"),suppressed=bool(row.get("suppressed")))
        elif typ=="native_guard_warning":
            self.note(now,"native_guard_warning",error=row.get("error"))
        else:
            pass

    def pad(self,state,now):
        self.evade.input_sample(state,now)

    def tick(self,now):
        self.jimmy.tick(now)
        self.stealth.tick(now)
        if self.crate.consume_cancel_request():
            before=len(self.effects)
            self.effects=[e for e in self.effects if not e.name.startswith("Low-object crate stomp")]
            self.note(now,"crate_previous_effects_cancelled",removed_effects=before-len(self.effects))
        # Output events are added by Jimmy Bar and crate animation transitions.
        for name,at in self.jimmy.drain_output_events():
            if name=="insert":
                self.add_pulse(at,"Jimmy Bar RF insertion",
                               (self.jimmy.insert_strength,)*4,0.20,0.10,90)
            elif name=="exit":
                self.add_pulse(at,"Jimmy Bar exit",
                               (self.jimmy.exit_strength,)*4,0.20,
                               self.jimmy.exit_decay_ms/1000,95)
            elif name=="completion":
                self.add_pulse(at,"Jimmy Bar successful break",
                               (self.jimmy.exit_strength,)*4,0.20,
                               self.jimmy.exit_decay_ms/1000,100)
        for item in self.crate.drain_output_events():
            stage,at,*extra=item
            if stage=="end":
                # Match the insertion waveform at the confirmed exit impact.
                self.add_pulse(at,"Low-object crate stomp · end insertion",(70,70,70,70),0.20,0.10,90)
            else:
                power=extra[0] if extra else (20 if stage=="into" else 25)
                self.add_pulse(at,"Low-object crate stomp · "+stage,(power,)*4,0.07,0.50,72,delay=0.10)
        self.effects=[e for e in self.effects if now<e.end]
        return self.diagnostic_snapshot(now)

    def add_pulse(self,now,name,levels,hold,decay,priority,
                  delay=0.0,tail=1.0,exponent=1.15,shape=None):
        e=Effect(now,name,levels,hold,decay,priority,exponent,tail,shape,delay)
        self.effects.append(e)
        self.note(now,"effect_scheduled",effect=name,levels=levels,
                  hold_ms=round(hold*1000),decay_ms=round(decay*1000),
                  priority=priority,delay_ms=round(delay*1000))

    def diagnostic_snapshot(self,now):
        """Return an observer summary only; never writes or arbitrates controller output."""
        candidates=[]
        for e in self.effects:
            if e.start<=now<e.end:
                v=e.sample(now)
                if any(v):candidates.append((e.priority,v,e.name))
        for obj in (self.jimmy,self.crate,self.stealth,self.shotgun,
                    self.evade,self.bailout,self.boost):
            v,p,name=obj.sample(now)
            if p>=0 and any(v):candidates.append((p,tuple(v),name))
        self.last_candidates=list(candidates)
        if not candidates:return ZERO,"none",[]
        top=max(x[0] for x in candidates)
        selected=[x for x in candidates if x[0]==top]
        out=tuple(max(x[1][i] for x in selected) for i in range(4))
        return tuple(round(clamp(x),2) for x in out),"+".join(x[2] for x in selected),[x[2] for x in selected]

    def priority(self,now):
        values=[e.priority for e in self.effects if e.start<=now<e.end and any(e.sample(now))]
        for obj in (self.jimmy,self.crate,self.stealth,self.shotgun,
                    self.evade,self.bailout,self.boost):
            levels,p,name=obj.sample(now)
            if p>=0 and any(levels):values.append(p)
        return max(values,default=-1)

    def summary(self):
        return {
            "jimmybar": {"phase":self.jimmy.phase,"family":self.jimmy.family,
                         "main_active":self.jimmy.main_active,
                         "break_grace_remaining_s":max(0.0, round(self.jimmy.break_arm_until-time.monotonic(), 3)),
                         "completion_fired":self.jimmy.completion_fired,
                         "insert_progress_percent":round(self.jimmy.current_progress*100, 2),
                         "insert_target_percent":round(self.jimmy.INSERT_PROGRESS.get(self.jimmy.family,0.45)*100, 2)
                                                 if self.jimmy.family else 45.0,
                         "playback_direction_diagnostic":self.jimmy.last_direction or "undetermined",
                         "mash_count":self.jimmy.mash_count,
                         "next_trigger":self.jimmy.next_trigger.upper(),
                         "left_trigger_level":round(self.jimmy._current("lt", time.monotonic()), 2),
                         "right_trigger_level":round(self.jimmy._current("rt", time.monotonic()), 2),
                         "right_motor_level":round(self.jimmy._current("right_motor", time.monotonic()), 2),
                         "trigger_ceiling_percent":self.jimmy.TRIGGER_CEILING,
                         "mash_increment_percent":self.jimmy.MASH_INCREMENT,
                         "failure_seen":self.jimmy.failed},
            "crate": {"phase":self.crate.phase,"last_trigger_monotonic":self.crate.last_trigger},
            "stealth": {"phase":self.stealth.phase,"final_impact_scheduled":self.stealth.closed,
                        "main_clock_s":round(self.stealth.main_clock,3),
                        "fallback_clock_s":self.stealth.FALLBACK_MAIN_CLOCK},
            "shotgun": {"selected":self.shotgun.selected,
                        "pending_draw_arms":len(self.shotgun.draw_arms),
                        "confirmed_fires":self.shotgun.fire_count},
            "evade": {"pending_effects":len(self.evade.pending)},
            "bailout": {"position":self.bailout.position,"cycle":self.bailout.cycle,
                        "used_for_exit":self.bailout.used,
                        "exit_serial":self.bailout.exit_serial},
            "boost": {"hold_ms":800,"recovery_ms":600,
                      "duplicate_guard_ms":120,
                      "last_trigger_monotonic":self.boost.last,
                      "last_event_identity":self.boost.last_identity},
            "animation_owner_evidence_entries":len(self.owner_evidence_seen),
            "effects_queued":len(self.effects)
        }
