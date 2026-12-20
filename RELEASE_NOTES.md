# MADHaptics · Arbiter 2.5

- Added separate Eating food and Shotgun reload switches. Both start enabled.
- Canned food, critters and maggots use the FoodFeel 03 patterns.
- On-foot reloads use 65 ms trigger jolts at 35% for opening and closing. Each shell gives the left motor a 100 ms pulse with a 45% start and a 30% tail. Animation markers back up sound detection. Closing uses the end animation transition when the sound is missing.
- Experimental stealth strangle builds trigger pressure and waits for the specific neck-break sound. The melee-weapon stealth execution remains unchanged.
- Boarding impacts are stronger. Driving texture fades down in 35 ms and returns over 70 ms after the hit.
- Both Intended driving presets use 97% of Legacy main-motor boost strength. Sustained high-speed turbulence reaches 10% left and 2% right, rising to 15% and 5% at eight qualified seconds.
- Troubleshoot now offers tips and a GitHub Issues link. Reports remain local until you choose to share them.
