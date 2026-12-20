# MADHaptics · Arbiter 2.5

Created by [extremisnov-blip](https://github.com/extremisnov-blip/MADHaptics) under the MIT License. See START_HERE.txt for setup.

## Driving feel

| Selection | Response |
| --- | --- |
| Legacy | Original driving model with fifth-gear intensity and surge controls |
| Intended 0.5 | First manually designed iteration with authored acceleration curves and shift timing |
| Intended | Default refinement using RPM, engine load, demand and acceleration, with a speed fallback for missing RPM |

Impulse Strength scales the driving trigger channels from 50% to 200% before output projection. At 100% each design retains its own calibration. Legacy keeps its original levels. Adaptive climb peaks are built into both Intended designs. Adaptive Cruising starts off. Enable it to soften steady running after the climb. The refined model also considers load. New acceleration or boost releases softening.

High-Speed Turbulence includes brief gear texture and sustained high-speed feedback. Both Intended designs estimate the car's top speed from a stable high-throttle plateau. A plateau on a hill can underestimate top speed. The estimate resets on vehicle change or exit. It does not read the visual speed trails. For an estimate of 35, qualification starts near 30 and ends below 29.4. Sustained turbulence fades in to 10% left and 2% right over three seconds and builds to 15% left and 5% right after eight seconds in range. During ordinary turbulence the right side is capped at 2%. Leaving the band fades it out over one second. Other effects such as collisions, boost, gear kicks and native rumble can independently request more.

Both Intended models use engine-running transitions or corroborated start evidence, with a 350 ms handover and independent collision feedback. Boost activates from actual state changes. A brief dropout cannot rearm it.

Both Intended presets use 97% of the Legacy main-motor boost envelope. Impulse Strength still controls the separate trigger layer. Confirmed boarding hits briefly reduce background driving vibration.

## On foot

Eating food and Shotgun reload have independent switches, both enabled by default. Food feedback follows the animation clock for cans, critters and maggots. On-foot shotgun reloads use opening and closing trigger jolts and a left grip pulse for each load marker. The standard animation and five variants are covered. Movement and interactions controls the trigger component.

Door kicks, lever strikes and matching object smashes share a 70%, 85%, 100% sequence. The next strike starts again at 70% after a 1.25-second gap. Duplicate sounds within 120 ms collapse into one hit. Balloon travel uses active burner animations to select the trigger when both are held. Stealth strangle is experimental and enabled by default. Its ending requires a matching animation and audio cue.

## Hardware

Use MInput automatic first. The direct X1nput route accepts only its known identifiers. An unrecognized third-party controller may present a two-channel XInput route even if it has four physical motors. Two-motor adaptation preserves main impacts and maps missing driving and balloon pressure to the corresponding grip. See EXPERIMENTAL_HARDWARE.md for USB DualSense, DualShock 4, Steam Controller and virtual output options. Those routes require testing with actual hardware.

## Troubleshooting and privacy

If vibration stops, check battery charge and try USB. Stop Arbiter, select another Hardware output and restart. Open Troubleshoot for more tips and a link to [GitHub Issues](https://github.com/extremisnov-blip/MADHaptics/issues). Include the controller model, connection type, selected output and steps to reproduce. Review logs for personal information before sharing.

Normal sessions replace Results/Arbiter25-Latest.zip. The compact trace covers up to 12 minutes or 10 MB of uncompressed events including controller inputs, gameplay signals, telemetry and motor requests. Detailed diagnostics retains additional game and controller data and can produce large files. Reports stay on the computer until you share them.

## Development

Use a writable extracted copy. Run the checks with python -m unittest discover -p "*Checks.py". Build.cmd runs PyInstaller on Windows, tests the standalone launch and creates dist/MADHaptics_Arbiter_2.5.zip. This source ships separately from any executable built on your computer.
