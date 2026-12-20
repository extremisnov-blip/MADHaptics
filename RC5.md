# MADHaptics Arbiter 2.5 Compact RC5

Extract the entire folder on Windows x64. Run.cmd starts normal Python playback. Capture.cmd records a new reference for the future Rust comparison. Stop recording before quitting Mad Max. Build.cmd is the optional Windows executable build. This package includes neither a prebuilt executable nor a Rust ASI.

## Driving

Use Intended or Intended 2.0 for the new pedal response. Legacy keeps its original driving texture. At default gain, the launch and gear peaks are 18%, 23%, 28%, 34% and 42%. Early upshifts can borrow the full gear peak. Steady pressure and speed changes alone do not retrigger the full kick.

Release at least 38 of 255 RT units and press back at least 38. A quick rise of 50, 100, 150 or 200 units targets 8%, 16%, 25% or 40% on RT. Slow movements reduce the response. The accent has a 120 ms retrigger guard. The 40% cap applies before the user's strength multiplier. A shift takes precedence. Boost keeps its 0.8 s hold and 1.5 s recovery through shifts. Braking, airborne protection and weapon priority remain.

Chumbucket's equip animation starts aiming protection. Equipped idle samples renew it. Fire, retreat, retraction, unequip and reload release it to the corresponding effect. Missing animation updates expire after 650 ms. Holding the button alone no longer keeps driving muted. Ongoing repair waits two seconds after getting back in.

## On foot

A confirmed vehicle knockdown can interrupt a protected melee move. Full adrenaline enables the vehicle heartbeat. Zipline uses 5–30% over 12 seconds. Stronger zipline effect restores 10–50% over 7 seconds. Rock squeezes use the maggot pattern with animation-based timing independent of food sliders.

## Hardware

Experimental Hardware stays off until a route is selected. New profiles enable DualSense USB translation, adaptive pressure and shift resistance, plus Valve USB trackpad pulses. Existing saved flags win, including false values from RC4. Check them if upgrading. Valve falls back to the same two-motor XInput device if the USB pad interface is unavailable at startup. See EXPERIMENTAL_HARDWARE.md for slot, controller and connection requirements.

## Verification

263 Python tests passed, including simulated device reports and fallback. Replay of the 37 minute 20 second RC4 capture processed 575,929 events and 242,859 frames. The earlier recording ended with a native hook heartbeat error. Its shutdown is not a clean pass. RC5 changed 22,349 requested frames relative to RC4. This is a comparison against an older design, not a parity pass. The replay showed a vehicle impact and active heartbeat after the interrupted stomp near 31:04, observed kicks in gears 1–5 and recorded a repair re-entry gate for 213 frames.

Pending hands-on checks include Windows launch and packaging, all skin/language layouts, real controller feel, USB compatibility, sustained harpoon aiming, partial throttle and Thunderdome combat. The replay does not test physical hardware. Use a fresh RC5 capture after approval as the comparison reference.
