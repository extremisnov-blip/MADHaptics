# Arbiter 2.5 Compact RC9 · Python

Extract the whole folder on Windows x64. Run.cmd starts ordinary playback. Capture.cmd records a reference session. Build.cmd builds the Windows executable locally. Existing settings are reused. RC9 introduces no vehicle profile files. Learning resets with vehicle state as in RC8.

## Driving changes

Intended uses the same acceleration evidence for a pre-climb kick and the peak borrowed by its RPM climb. Hard first-gear launches qualify directly. Rapid upshifts blend toward the resolved kick according to acceleration and timing. At Default, full reinforcement can reach 34% in gears 1–4 and 42% in fifth. The first fifth-gear climb no longer receives an automatic maximum. Trigger gains are applied once. High-gear body turbulence retains its own RC8 timing.

With Adaptive Cruising enabled, a gentle one-gear downshift keeps 85% of steady time. A gentle return upshift within six seconds can keep 85% of what remains. Both transitions release attenuation during the shift. Above roughly 70% throttle, braking, a stop, boost or lost ground contact, this exception does not apply. The retained time can still decay as usual.

DualSense shift resistance uses the same target calculation. The resulting climb feeds the existing trigger translation, Steam pad and two-motor adaptation routes. No changes to combat, interactions, weapon detection, settings IDs or translations.

## Checks before release

Try one full-throttle launch and quick shifts, one gentle run into fifth, and a cruising downshift through a bend. For a clean new capture, stop recording before closing the game. To confirm Thunderstick behaviour in the game, hold aim, fire, then equip again and retreat. Tests verified the shared Chumbucket animation path with Thunderstick selected. The walkthrough did not establish live Thunderstick selection.

See EXPERIMENTAL_HARDWARE.md for hardware limits. No Windows executable or Rust ASI is bundled. Windows packaging, physical controller response and game-specific behaviour still require hands-on validation.

## Automated verification

296 checks passed. RC8 and RC9 replayed the same 242,859 frames from the RC4 walkthrough with Adaptive Cruising off. All 9,521 differing output frames occurred in driving climbs or settling. Main-motor commands, the 108 kick onset frames, boost frames and all non-driver output matched. This compares requested outputs, not physical motor movement. The original recording reported a hook error at shutdown. Cruise retention was verified separately with synthetic inputs.
