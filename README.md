# MADHaptics 2.5 — Final Release

**A VERY extensive controller haptics overhaul for Mad Max (2015).**


MADHaptics is a passion project designed to bring the controller experience of Mad Max closer to the quality of its animations, combat, vehicle physics and environmental interactions.

Rather than simply amplifying the game's existing vibration, MADHaptics introduces an entirely new layer of handcrafted, context-sensitive haptic feedback, powered by **Arbiter**, a custom runtime haptics engine developed specifically for Mad Max in Python.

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
- Protection logic to preserve unique effects that deserve isolated playback.

Custom effects are designed around animation playback, game events, audio signals and contextual information, rather than relying exclusively on the game's native vibration calls. Almost every aspect of the combat system was carefully evaluated , tested and built for throughout the development of MADHaptics 2.5 , repeatedly iterated upon manually by me until it was perfect , trust me....once you play the game with this , it'll be jarring to go back to the original haptic feedback system.

### Dynamic Driving Haptics

An extensively redesigned driving experience that takes advantage of the Xbox controller's impulse triggers.

- Dynamic acceleration and engine feedback.
- Pressure-sensitive throttle response.
- Gear shifts and RPM progression.
- Optional Adaptive cruising behavior.
- Braking, reversing and burnouts , etc have unique behavior and effects.
- Boost and surge feedback.
- Vehicle collisions and airborne landings.
- Turbulence effects when reaching top speeds.
- New Vehicle Weapon effects with smart protection logic.
- Subtle effects for minor interactions that increase immersion without being invasive.

Unlike conventional vibration systems, the newest driving design responds to actual vehicle telemetry and player input, allowing the intensity and character of feedback to change naturally throughout a drive , 2.5 (and later) versions put 1.01 to a shame , which says a lot when even 1.01's driving haptic feedback system was leagues ahead of the original game. The goal was to let you feel your ride roar , coast , collide , crash and breathe in your hands through your controller.

#### Three Unique Driving Presets

| Preset | Description |
|---|---|
| **Legacy** | The original 1.01 driving design, preserved for players who might prefer it. |
| **Intended 0.5** | An earlier iteration of the redesigned driving system , retained for legacy purposes. |
| **Intended** | The recommended experience, featuring an incredibly lively and dynamic driving haptic feedback system. |

If you like your long drives to be a bit more "calm" then you can enable Adaptive Cruising under the driving menu in Arbiter 2.5 (and later) , which intelligently (tries its best) to learn your driving behavior and quiet the controller down overtime during repetitive driving habits that may feel fatiguing overtime.  

### Movement and Environmental Interactions

MADHaptics extends feedback beyond combat and driving, covering a wide range of everyday actions that previously received little or no vibration at all.

These include:

- Jumping and landing.
- Evading.
- Climbing and traversing obstacles.
- Zipline traversal.
- Drinking from the canteen.
- Eating food.
- Refuelling your car , collecting water from different sources.
- Kicking open doors , destroying Insignias , Levers.
- Hot air balloon controls.
- Eating critters , canned food or Maggots.

Most on-foot effects are optional , enabled by default but toggle able in the settings. 

---

## Arbiter — The Haptics Engine

Arbiter is the application responsible for detecting gameplay activity, processing telemetry, managing haptic patterns and communicating with the controller.

It also provides a graphical interface for configuring the experience without manually editing configuration files , i personally designed its look and other skins. Unlike 1.01 , this new version now has multiple language support , and MANY more options to explore. Just don't touch the button that does nothing......it does nothing.....unless?...haha.....no it really doesn't do anything no matter how many times you click it.

### Customisation

- Independent native rumble and custom haptics settings.
- Multiple intensity profiles.
- Adjustable incoming attack telegraphs (not recommended , makes combat a mess in 2.5 where the impulse triggers are heavily utilized in other effects)
- Individual gameplay effect toggles.
- Driving presets..
- Impulse trigger intensity adjustments.
- Advanced effect configuration.
- Multiple interface themes.
- Multilingual interface support.
- Persistent user settings. ( it saves in a named folder in your documents folder)

Arbiter has a huge catalogue for in-game events and signals that help it understand what's happening in the game at the moment and apply the appropriate effects , it doesn't guess , it knows...for the most part , i have tried my best to make it as bullet proof as i could , there MAY be a stray vibration here and there at times but nothing invasive , some of it might even be from the game itself actually. Native Rumble doesn't simply pass through or mix into MADhaptics Haptic systems , there are multiple protection logic's and intelligent pass through , ideally the game's own rumble should be allowed to still supply rumble for effects i couldn't manage to cover without interrupting or messing up the new designs. 

---

## Controller Support

| Controller | Support |
|---|---|
| Xbox Series X/S | Primary development and testing platform |
| Xbox One | Intended compatibility |
| Standard XInput controllers | Conventional rumble support |
| DualSense | Experimental support |
| DualShock | Experimental support |
| Steam Controller | Experimental Support|
| Steam Deck | Experimental Support|

MADHaptics was primarily designed around the Xbox Series/One controller's four vibration motors, including its two independent impulse trigger motors.

Controllers without impulse triggers may provide a different experience. Experimental controller support should not be considered equivalent to the extensively tested Xbox Series experience in any way , i couldn't test the mod on the experimental hardware but i've added the support in hopes that it ideally works right out of the box for most people or atleast leaves something to build upon for collaborators as the project is open-source. I've already spent weeks making the mod as good as it is and i can't promise its flawless , i could only test on my steam copy and the controllers i own so pardon me for a lack of support for GOG copy and refinement for the dualsense and other popular controllers.

---

## Game Compatibility

| Game version | Status |
|---|---|
| Steam — Windows | Supported |
| GOG | Not thoroughly tested , likely not Supported |
| "other" copies| Tested , works as long as the executable is the same as steam or exposes similar addresses|

MADHaptics relies on runtime information exposed by the game's executable. Differences between executable versions may prevent Arbiter from identifying the functions and signals it requires , don't rename your game exe. 

GOG compatibility was investigated during development, but reliable support could not be established. Further work on compatibility is open to community developers.

---

## Installation

1. Download the latest compiled distribution from the [Releases](https://github.com/extremisnov-blip/MADHaptics/releases) page.
2. Extract the downloaded archive into a folder of your choice.
3. Connect your controller.
4. Launch Arbiter and Mad Max.
5. Configure your preferred haptic settings through Arbiter.

Keep Arbiter running while playing. Stop and restart after changing settings.

If you wish to use Arbiter with Mad Max automatically without having to launch it seperately , use the create shortcut option , select the shortcut or game exe you use to launch the game and Arbiter will create a shortcut that you can then use to launch the game alongside it , ideally relevant settings should be turned ON (ON by default) under program settings inside Arbiter 2.5 (and later) so that after connection to the game upon launch , Arbiter , minimizes to the tray and quits itself automatically upon game exit (disconnection).

For release-specific requirements and instructions, refer to the information provided alongside the downloaded distribution.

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

Version 2.5 represents the culmination of this work, expanding the original concept into a comprehensive haptic feedback overhaul , a TON of effort was put into this mod despite being created with A.I. Assistance , as an artist myself i even created all of the art used in the mod myself except the controller layout vector art in 1.01's MAD LAB utility , which is a temporary placeholder until it's replaced in the next update to the MAD LAB utility that accommodates 2.5 and its features.

None of the designs and patterns were conjured up by the A.I. itself as i sat around , i meticulously designed all the effects you feel in this mod by myself , they are a reflection of my own taste in haptics design as someone who's very passionate about controllers and how they bring you closer into the action through these haptic sensations. I've always felt like Controller Vibration/Haptic Feedback has always been incredibly under-appreciated by most people and even big studios , even when something as incredible like the Dualsense or Nintendo's HD Rumble comes out it never ends up being thrived towards by most studios not working under Sony or Nintendo. Mad Max missed its opportunity to add meaningful haptic feedback for so many of its interactions and gameplay systems and didn't even utilize the impulse triggers in the slightest back then , this mod finally brings to this game what it always deserved.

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

MADHaptics is part of my broader **HF-MDK** project (Haptic Feedback Modding Developement Kit, exploring controller haptics design, runtime observation and development utilities.
I may work on other games in the same way later after a long break , such as the Arkham games or Splinter cell , and alike. 

---

## Feedback and Bug Reports

If you encounter an issue, please include your game version, controller model, connection method, Arbiter version and a description of the circumstances in which the issue occurred. Use Arbiter's Diagnostics mod to collect data in-game , Arbiter automatically generates a log file besides it on hook errors or alike so remember to share those.

Please distinguish between reproducible technical issues and personal preferences regarding vibration intensity. And if viberation suddenly stops working , ummm...check your controller's battery level.

The mod provides extensive customisation precisely because haptic feedback is a subjective experience.

[Report an issue](https://github.com/extremisnov-blip/MADHaptics/issues)

---

## Credits

**Developed and designed by extremisnov-blip.**

Reverse engineering, programming assistance, technical research and documentation supported by ChatGPT , Claude and Gemini.

Special thanks to the creators of the thunderdome and entityspawner mods , without these two , rigorous testing for making the mod bullet proof wouldn't have been possible

Mad Max is the property of its respective rights holders. MADHaptics is an unofficial community project and is not affiliated with Avalanche Studios or Warner Bros. Games.


