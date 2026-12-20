# Arbiter 2.5 Compact RC7

Run.cmd starts playback. Capture.cmd starts recording. Extract the whole source folder before running. The Windows executable can be built with Build.cmd. See EXPERIMENTAL_HARDWARE.md for controller setup.

## Driving feel

Legacy retains its original calibration. Intended 0.5 is the former Intended preset. It is kept for compatibility and makes limited use of telemetry. Intended is the recommended default, formerly Intended 2.0. Saved profiles and ASI exports keep their internal IDs. Older release notes use the original names.

Impulse Strength uses 50%, 75%, 100%, 150% or 200% of the tuned trigger signal for both Intended presets. The main motors stay independent. Output rounds to whole percentages and caps at 100%. Device quantization can make adjacent settings feel similar for weak signals. Legacy keeps its original levels.

## Adaptive Cruising

Optional and off by default. Intended 0.5 keeps the earlier fade. In Intended, steady driving after the climb retains 100%, 85%, 70%, 55%, 40% and 30% of sustained trigger feedback at 3, 5, 10, 20, 40 and 60 steady seconds. Smooth transitions connect these points. Light adjustments restore some pressure. A short release preserves memory. After two seconds away from steady driving, memory decays. A stop, a shift, hard braking, lost ground contact or sustained aggressive driving can reset it. Load, RPM and demand changes estimate extra strain when telemetry is available. There is no direct incline measurement. Kicks, feathering, boost, braking, collisions and high-speed turbulence are outside the sustained attenuation.

## Verification

RC6's Python profile saw 416 versus 55 preset-exclusive decision sites (7.56×) across 4,398 matched frames. This is a sample-specific comparison of executed conditional and loop sites in the profiled driving code. It does not measure overall complexity or perceived quality.

274 automated checks passed. In the 37-minute RC4 walkthrough replay, RC7 with cruising off matched RC6 on the recorded comparison channels across 88,363 driver frames at Default. Turning cruising on softened 579 frames, without changes to requested main motors. The original capture had a shutdown error. Steady memory peaked near eight seconds. The full minute, strain and short-release behaviour were tested synthetically. Windows UI, physical controllers and real long-distance cruising remain unverified.
