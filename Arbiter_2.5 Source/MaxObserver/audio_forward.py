"""Shared, pure host audio predicate for live forwarding and offline regression."""
if __package__:from .blast_cues import PRIMARY,SUPPORT
else:from blast_cues import PRIMARY,SUPPORT
BOOST_START=frozenset(('snd_eng_boost_start','veh_boost_lvl01','veh_boost_lvl02',
                       'veh_boost_lvl03','veh_rammerhead_boost','rammerhead_boost','boost_on'))
FLARE_FIRE='plr_flaregun_fire'
def forwardable_audio(row,target_leaves):
    name=str(row.get('name') or '').lower().replace('\\','/').strip().removesuffix('.wav').removesuffix('.mp3');leaf=name.rsplit('/',1)[-1]
    return (leaf in BOOST_START or leaf in ('snd_eng_boost_stop',FLARE_FIRE) or leaf in PRIMARY or leaf in SUPPORT or leaf in target_leaves or leaf=='plr_foley_evade' or leaf.startswith('snd_max_evade_roll_') or any(x in leaf for x in ('plr_climb_interaction','handplant_climb','plr_foley_handplant','plr_foley_standup','max_hit_by_car_','takehit','givehit','prehit','finisher','shiv','knife','wrestl','suplex','piledriver','parry','melee','attack_grab','attack_lunge','impact','bonecrack','bonebreak','armbreak','legbreak','leg_break','break','crack','woosh','whoosh','swish','swoosh','snap','bodyfall','body_ground','ground_impact','stomp','attack_release','thunderstick','watertap','water_tap','heal','health_drink','drink_health','canteen_drink','cantine_drink','ladder_kickdown','interaction_valve','plr_valve','weapon_hit_ground','doors_kick_open','sniper_fire_plr'))) and row.get('result')==0 and not row.get('paused')
