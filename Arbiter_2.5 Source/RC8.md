# Arbiter 2.5 Compact RC8

Extract the full folder on Windows x64. Run.cmd starts normal playback. Capture.cmd records a new session. Use Build.cmd for the optional executable build. See RC7.md for cruising, EXPERIMENTAL_HARDWARE.md for hardware setup and CAPTURE.md for recording.

## Intended

Pre-climb trigger feedback now responds to the pace of each confirmed upshift and recent speed gain. Short gearing alone cannot qualify. Ordinary acceleration uses RC7 tuning. A hard first-gear launch can reach 34% at Default. During rapid acceleration, the target for gears 2–4 is 34% and for fifth it is 42%, multiplied by 0.75 plus 0.25 times normalized throttle. Blend toward that target without weakening the original kick. Impulse Strength still scales the result.

The initial references for shifts into second through fifth are 1.6, 1.6, 1.9 and 3.6 seconds. References adapt to qualifying near-full-throttle observations in the current vehicle session and reset with vehicle state. The blend uses a recent speed window up to 650 ms and requires at least 250 ms of data. A rate of 1–4 game speed units per second and gain of 0.4–1.2 units progressively increase the response. These are tuning choices, not calibrated physical units. Braking, boost, lost telemetry and throttle release invalidate the current observation. Feathering, cruise, RPM climb references and the four-channel main-motor pattern retain RC7 tuning. Legacy and Intended 0.5 do not use the new acceleration logic.

## Controller output

DualSense USB uses the response for adaptive accelerator shifts and translated trigger feedback. Steam USB pad pulses receive the updated trigger signal. Two-channel routes including DualShock 4 and virtual XInput use a right-motor accent to carry reinforced kicks. Experimental routes remain optional. Old Mix profiles migrate to Adapt. The Mix checkbox has been removed.

## Verification

282 checks passed, including simulated controller outputs. With default strength and Adaptive Cruising off, replaying the RC4 walkthrough against RC7 and RC8 produced 88,363 matching driver timestamps. Trigger commands changed on 1,604 frames. No requested main-motor values changed on this four-channel replay. The original capture has a shutdown error. Real controller feel, Windows UI and physical USB behaviour still require verification. No Rust binary or Windows executable is included.
