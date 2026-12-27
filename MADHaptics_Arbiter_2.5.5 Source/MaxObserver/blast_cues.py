"""Only primary identities can authorize a contemporaneous game request."""
def variants(prefix,start=1,end=3):
    return {prefix+str(i).zfill(2) for i in range(start,end+1)}

PRIMARY={'vehicle_explodes','vehicle_explodes_boombug','thunderstick_detonate_npc',
         'thunderstick_launcher_detonate','boombug_explo_01','oilpump_explosion_3',
         'props_jerrycan_explosion','fr_exp_jerrycan_explode01',
         'snd_thunderstick_primary_explosion','thunderstick e3_01_32',
         'thunderstick e3_first_042_bass','thunderstick e3_first_04_bass',
         'thunderstick_e3_firey_01','thunderstick_e3_generic_01'}
PRIMARY.update(variants('car_explo_culture',1,7))
for key in ('barrell','generic_large','generic_medium'):
    PRIMARY.update(variants('fr_exp_'+key+'_explode_culture_',0,2))
for key in ('fr_exp_fueltank_explode_culture_','fr_exp_oiltank_explode_culture_',
            'fr_exp_scarecrow_explode','fr_exp_jerrycan_explode_v2_',
            'traps_explo_primary_culture_','molotov_explosion_primary_'):
    PRIMARY.update(variants(key))
SUPPORT={'snd_thunderstick_secondary_explosion','thunderstick secondary e3_01_22',
         'thunderstick secondary e3_02_22'}
for key in ('barrel','fueltank','oiltank','jerrycan','scarecrow','generic_large','generic_medium'):
    SUPPORT.update(variants('fr_exp_'+key+'_explode_secondary'))
for key in ('molotov_explosion_secondary_','traps_explo_secondary_'):
    SUPPORT.update(variants(key))
