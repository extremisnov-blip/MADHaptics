# MADHaptics changelog

[Downloads and earlier releases](https://github.com/extremisnov-blip/MADHaptics/releases) · [Setup and controller support](README.md)

## Arbiter 2.5.5

These changes cover the updates since 2.5, including the final driving recovery and Counter Telegraph changes.

### Driving

- Added Dev’s Mix as the default Impulse Strength for new profiles. It combines Very High kicks, boost and burnout with High RPM climb peaks and sustained top-speed pressure. The original Default remains available.
- Refined trigger kicks for light throttle, feathering and rapid shifts. Strong RPM kicks lets full throttle deliver a strong kick even when shifts are further apart.
- Added independent Stronger Top Speed Pressure and Stronger Ramming Effect options. Standard rams now distinguish light, medium and heavy impacts.
- Improved boost detection across vehicles and shortened the effect to an 800 ms hold with 600 ms recovery. A new confirmed boost can restart it.
- Fixed weak driving feedback after boost or landing by keeping the underlying RPM climb and gear changes up to date.
- Added low-speed bailout rolls and improved player identification for sniper recoil.

### Combat

- Restored Counter Telegraph as an optional incoming attack warning. It defaults to Off and works independently of Counter Vibrations.
- Added Stronger Final Blows, enabled by default. During eligible finishing contacts, each grip can use the stronger of the game’s rumble and the custom effect.
- Strengthened the German suplex and elbow drop. Refined shiv finishes and preserved confirmed accents across animation transitions.
- Added Feral Blaster counters, experimental Top Dog executions, Thunderstick stab and kick feedback, and melee weapon breakage.
- Improved stealth strangle timing and shotgun firing detection for aimed shots, quickfire and grab executions.

### Movement and interactions

- Added Jimmy Bar feedback with alternating trigger pressure, decay during reverse movement and a distinct successful break.
- Improved low crate impacts, ladder ownership and slide timing, climbing grips and mirrored evades.
- Retimed canned food, critters and maggots using measured animation timings. Added per-action adjustments in 10 ms steps and refined refuelling pulses.

### Interface and controllers

- Improved window spacing, checkbox visibility, diagnostics and wired DualSense guidance.
- Updated two-motor adaptation and experimental output paths. Hardware compatibility varies by device and connection.
- Removed the experimental ASI export option from the interface.

## MAD LAB 2.0

- Added three showcase sets covering Interactions, Combat and Vehicle. Each video pairs with a matching .madlab data file.
- Added Native Rumble, Intended and Custom comparisons. Lab pauses playback while editing. Apply settings to update Custom without changing the two reference modes.
- Added named presets and export to Arbiter’s saved settings.
- Added first-launch language selection, controller scanning, animated controller layouts and live input display during playback and pause.
- Automated physical playback and two-motor adaptation. Pausing stops motor output.
- Added a Developer menu for presentation timing, haptic advance, visual layout previews and logs.
- Improved video aspect ratio, playback controls and device-specific motor animations.

## Arbiter 2.5

- Expanded gameplay detection across animation playback, audio, game events and vehicle telemetry.
- Introduced the redesigned Intended driving system, pressure-sensitive feedback and Adaptive Cruising.
- Expanded combat, traversal and everyday interaction effects, with individual settings, interface skins, translations and experimental controller support.

## Earlier releases

The original 1.01 driving design remains available as Legacy. See the [release history](https://github.com/extremisnov-blip/MADHaptics/releases) for earlier packages.
