# Arbiter 2.5 Compact RC6

Extract the full Python folder. Run.cmd launches normal playback. Capture.cmd records a new reference. RC5.md describes the earlier baseline.

Only Intended 2.0 driving changed. Intended and Legacy keep their RC5 behaviour. Adaptive Cruising is still optional and off by default. Enable it under Driving. Stable cruising can soften continuous trigger output by up to 42% over two seconds. A pedal change larger than 12 of 255 units within 150 ms, a kick, feathering, boost or a new climb clears the reduction immediately. It can build again once driving settles.

Pre-climb trigger kicks now use the lower of current RT pressure and its recent 150 ms sample average. Half throttle gives about 30% of the former kick. Consecutive upshifts spaced 2–6 seconds apart gradually reduce the kick to 60% of that pressure-adjusted value. This works even with cruising off. The original full peaks remain the ceiling before user gain. DualSense accelerator shift resistance follows the same curve. Main impacts, fast-climb reference peaks, feathering and boost retain their RC5 tuning.

268 automated tests passed including synthetic comparisons of the two Intended presets. No new in-game test, real hardware verification, full walkthrough replay or Windows executable build was performed for RC6.
