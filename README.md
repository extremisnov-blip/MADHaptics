# MADHaptics 2.5 — Final Release

**An extensive controller haptics overhaul for Mad Max (2015).**


MADHaptics is a passion project designed to bring the controller experience of Mad Max closer to the quality of its animations, combat, vehicle physics and environmental interactions.

Rather than simply amplifying the game's existing vibration, MADHaptics introduces an entirely new layer of handcrafted, context-sensitive haptic feedback, powered by **Arbiter**, a custom runtime haptics engine developed specifically for Mad Max.

[**Download the latest release**](https://github.com/extremisnov-blip/MADHaptics/releases/latest)

---

## Features

### Combat Haptics

Experience more distinctive feedback throughout the game's combat system, with custom haptic patterns for:

- Light and heavy attacks.
- Counterattacks and incoming attack telegraphs.
- Executions, takedowns and finishers.
- Fury attacks and disarms.
- Melee weapon interactions.
- Shotgun firing and reloading.
- Stealth takedowns.
- Thunderstick interactions.

Custom effects are designed around animation playback, game events, audio signals and contextual information, rather than relying exclusively on the game's native vibration calls.

### Dynamic Driving Haptics

An extensively redesigned driving experience that takes advantage of the Xbox controller's impulse triggers.

- Dynamic acceleration and engine feedback.
- Pressure-sensitive throttle response.
- Gear shifts and RPM progression.
- Adaptive cruising behaviour.
- Braking, reversing and burnouts.
- Boost and surge feedback.
- Vehicle collisions and airborne landings.
- Road turbulence.
- Vehicle weapon and repair interactions.

Unlike conventional vibration systems, the newest driving design responds to actual vehicle telemetry and player input, allowing the intensity and character of feedback to change naturally throughout a drive.

#### Three Driving Presets

| Preset | Description |
|---|---|
| **Legacy** | The original 1.01 driving design, preserved for players who prefer it. |
| **Intended 0.5** | An earlier iteration of the redesigned driving system. |
| **Intended** | The recommended experience, featuring the latest telemetry-driven haptic engine. |

Adaptive Cruising is also available for players who prefer feedback that gradually becomes more subtle during sustained cruising.

### Movement and Environmental Interactions

MADHaptics extends feedback beyond combat and driving, covering a wide range of everyday actions that previously received little or no meaningful vibration.

These include:

- Jumping and landing.
- Evading.
- Climbing and traversing obstacles.
- Zipline traversal.
- Drinking from the canteen.
- Eating food.
- Refuelling and collecting water.
- Kicking open doors.
- Operating environmental mechanisms.
- Hot air balloon controls.

Most on-foot effects are optional, allowing players to decide how much additional feedback they want.

---

## Arbiter — The Haptics Engine

Arbiter is the application responsible for detecting gameplay activity, processing telemetry, managing haptic patterns and communicating with the controller.

It also provides a graphical interface for configuring the experience without manually editing configuration files.

### Customisation

- Independent native rumble and custom haptics settings.
- Multiple intensity profiles.
- Adjustable incoming attack telegraphs.
- Individual gameplay effect toggles.
- Driving presets.
- Adaptive Cruising.
- Impulse trigger intensity adjustments.
- Advanced effect configuration.
- Multiple interface themes.
- Multilingual interface support.
- Persistent user settings.

Arbiter also manages conflicts between custom effects and native vibration, helping prevent overlapping feedback from becoming excessive or indistinguishable.

The intention is not to make the controller vibrate constantly, but to make each supported action feel meaningful and distinct.

---

## Controller Support

| Controller | Support |
|---|---|
| Xbox Series X/S | Primary development and testing platform |
| Xbox One | Intended compatibility |
| Standard XInput controllers | Conventional rumble support |
| DualSense | Experimental support |

MADHaptics was primarily designed around the Xbox controller's four vibration motors, including its two independent impulse trigger motors.

Controllers without impulse triggers may provide a different experience. Experimental controller support should not be considered equivalent to the extensively tested Xbox Series experience.

---

## Game Compatibility

| Game version | Status |
|---|---|
| Steam — Windows | Supported |
| GOG | Not currently supported |
| Other executable versions | Unverified |

MADHaptics relies on runtime information exposed by the game's executable. Differences between executable versions may prevent Arbiter from identifying the functions and signals it requires.

GOG compatibility was investigated during development, but reliable support could not be established. Further work on compatibility is open to community developers.

---

## Installation

1. Download the latest compiled distribution from the [Releases](https://github.com/extremisnov-blip/MADHaptics/releases) page.
2. Extract the downloaded archive into a folder of your choice.
3. Connect your controller.
4. Launch Arbiter and Mad Max.
5. Configure your preferred haptic settings through Arbiter.

Keep Arbiter running while playing.

For release-specific requirements and instructions, refer to the information provided alongside the downloaded distribution.

**Ordinary players do not need to download or compile the source code.**

---

## Recommended Experience

For new players, it is recommended to begin with the default configuration and the **Intended** driving preset.

The newest driving system is deliberately responsive to actual driving conditions. Gentle acceleration, aggressive driving, rapid gear changes and sustained cruising are intended to produce different sensations.

Higher intensity does not necessarily mean better haptic feedback. The patterns have been designed with contrast, timing and variation in mind.

Give yourself time to experience different gameplay situations before adjusting the settings.

---

## About the Project

MADHaptics originally began as an attempt to introduce missing vibration feedback for light punches in Mad Max.

What followed was an extensive reverse-engineering and haptic design project, exploring the game's internal events, animations, audio signals, vehicle telemetry and native vibration behaviour.

Version 2.5 represents the culmination of this work, expanding the original concept into a comprehensive haptic feedback overhaul.

The project was built out of appreciation for Mad Max and a desire to give its remarkably detailed gameplay systems the controller feedback they deserve.

---

## Source Code and Community Development

MADHaptics is an open-source passion project.

The repository contains the source for the latest release, while earlier distributions and available historical source archives can be found on the Releases page.

Community developers interested in expanding the project are welcome to explore:

- Additional gameplay interactions.
- New controller implementations.
- Compatibility with other game executable versions.
- Alternative haptic designs.
- Improvements to runtime detection.
- Native implementations of the haptics engine.

MADHaptics is part of the broader **HF-MDK** project, exploring controller haptics design, runtime observation and development utilities.

---

## Feedback and Bug Reports

If you encounter an issue, please include your game version, controller model, connection method, Arbiter version and a description of the circumstances in which the issue occurred.

Please distinguish between reproducible technical issues and personal preferences regarding vibration intensity.

The mod provides extensive customisation precisely because haptic feedback is a subjective experience.

[Report an issue](https://github.com/extremisnov-blip/MADHaptics/issues)

---

## Credits

**Developed and designed by extremisnov-blip.**

Reverse engineering, programming assistance, technical research and documentation supported by ChatGPT.

Special thanks to the players who have tried MADHaptics, provided feedback and supported the project throughout its development.

Mad Max is the property of its respective rights holders. MADHaptics is an unofficial community project and is not affiliated with Avalanche Studios or Warner Bros. Games.

---
