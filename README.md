# MADHaptics 2.5.5

**A VERY extensive controller haptics overhaul for Mad Max (2015).**


MADHaptics is a passion project designed to bring the controller experience of Mad Max closer to the quality of its animations, combat, vehicle physics and environmental interactions.

Rather than simply amplifying the game's existing vibration, MADHaptics introduces an entirely new layer of handcrafted, context-sensitive haptic feedback, powered by **Arbiter**, a custom runtime haptics engine developed specifically for Mad Max in Python.

[**Download Arbiter and MAD LAB**](https://github.com/extremisnov-blip/MADHaptics/releases) • [Installation](#installation) • [Controller Support](#controller-support)

**Arbiter 2.5.5** is what you need to play Mad Max with the mod. **[MAD LAB 2.0](#mad-lab-20)** is an optional standalone demo. You can actually feel what I've added with a controller in your hands, even if you don't have Mad Max installed.

**IMPORTANT: MADHaptics was designed specifically around four independent vibration motors. Two-motor adaptation is provided for compatibility, but significantly compromises the intended experience. Some subtle effects may be imperceptible. I strongly recommend playing with an Xbox Series or Xbox One controller with functioning impulse triggers. ALSO , Windows Defender might quarantine the Arbiter immediately mid-game , please make sure you allow the file through Windows Defender in that case , it is completely harmless and Windows Defender tends to mark files downloaded from the internet as malware in general , if you don't trust the mode you can check its source here in the Repo and even build it yourself**


---

## Features

### Combat Haptics

<img width="1280" height="720" alt="MAD AMX" src="https://github.com/user-attachments/assets/dd205f86-29e4-475e-92bf-906a5e07e51c" />


Experience more distinctive feedback throughout the game's combat system, with custom haptic patterns for:

- Light and heavy attacks.
- Counterattacks, including the Feral Blaster’s lunge, and optional incoming attack telegraphs.
- Executions, takedowns and finishers.
- Fury attacks and disarms.
- Melee weapon hits and weapon breakage.
- Shotgun firing and reloading.
- Stealth takedowns.
- Thunderstick executions, with separate feedback for the stab and the kick.
- Protection logic to preserve unique effects that deserve isolated playback.

Custom effects are designed around animation playback, game events, audio signals and contextual information, rather than relying exclusively on the game's native vibration calls. Almost every aspect of the combat system was carefully evaluated , tested and built for throughout the development of MADHaptics , repeatedly iterated upon manually by me until it was perfect , trust me....once you play the game with this , it'll be jarring to go back to the original haptic feedback system.

### Dynamic Driving Haptics

<img width="622" height="345" alt="aeef480c3b9c414ad6340dc479026758" src="https://github.com/user-attachments/assets/2d2cce95-c559-4d66-99ad-6cc3fdcaeb6b" />


An extensively redesigned driving experience that takes advantage of the Xbox controller's impulse triggers.

- Dynamic acceleration and engine feedback.
- Pressure-sensitive throttle response.
- Gear shifts and RPM progression.
- Optional Adaptive cruising behavior.
- Braking, reversing and burnouts , etc have unique behavior and effects.
- Boost and surge feedback that follows your gear changes through the boost and back into normal driving.
- Vehicle collisions, ramming, heavy landings and rolling out of the car at low speeds.
- High-Speed Turbulence and an independent Stronger Top Speed Pressure option for the right trigger.
- Vehicle weapon feedback for the harpoon, shotgun and sniper rifle.
- Subtle effects for things like Chumbucket repairing your car while you’re sitting in it.

Unlike conventional vibration systems, the newest driving design responds to actual vehicle telemetry and player input, allowing the intensity and character of feedback to change naturally throughout a drive , 2.5 (and later) versions put 1.01 to a shame , which says a lot when even 1.01's driving haptic feedback system was leagues ahead of the original game. The goal was to let you feel your ride roar , coast , collide , crash and breathe in your hands through your controller.

#### Three Unique Driving Presets

| Preset | Description |
|---|---|
| **Legacy** | The original 1.01 driving design, preserved for players who might prefer it. |
| **Intended 0.5** | An earlier iteration of the redesigned driving system , retained for legacy purposes. |
| **Intended** | The recommended experience, featuring an incredibly lively and dynamic driving haptic feedback system. |

**Dev's Mix** is my pick under Impulse Strength and the default for new players. I liked the initial trigger kicks, boost and burnout on Very High, but preferred the RPM climbs and sustained top-speed pressure on High.

Try feathering the accelerator between shifts, then hold it all the way down. With **Strong RPM kicks** enabled, even a car that takes its sweet time shifting gears can give you that strong kick in the trigger as the RPM starts climbing again.

If you like your long drives to be a bit more "calm", enable **Adaptive Cruising**. It quiets things down during repetitive stretches of driving that might otherwise get a bit fatiguing , however it's a feature i haven't tested as much as the others , i wouldn't recommend it unless you have a genuine issue with the intended feel.

### Movement and Environmental Interactions

MADHaptics extends feedback beyond combat and driving, covering a wide range of everyday actions that previously received little or no vibration at all.

These include:

- Jumping and landing.
- Evading.
- Climbing, sliding down ladders and squeezing through rocks.
- Zipline traversal.
- Drinking from the canteen.
- Using the flashlight.
- Refuelling your car , collecting water from different sources.
- Kicking open doors and loot crates, breaking insignias and levers.
- Prying things open with the Jimmy Bar. You can feel the pressure build as you mash the button and ease off as Max loses progress.
- Hot air balloon controls.
- Eating critters, canned food or maggots. Even the two scoops out of a can have their own timing.

Most on-foot effects are enabled by default and can be turned off individually. If eating feels out of sync on your system, there's a **Timing** window next to Eating food. I'd leave it alone unless you actually notice an issue.

---

## Arbiter — The Haptics Engine

Arbiter is the application responsible for detecting gameplay activity, processing telemetry, managing haptic patterns and communicating with the controller.

It also provides a graphical interface for configuring the experience without manually editing configuration files , i personally designed its look and other skins. Unlike 1.01 , this new version now has multiple language support , and MANY more options to explore. Just don't touch the button that does nothing......it does nothing.....unless?...haha.....no it really doesn't do anything no matter how many times you click it.

### Customisation

- Independent native rumble and custom haptics settings.
- Multiple intensity profiles.
- **Counter Vibrations** a strong jolt on counters and an even stronger one for perfect parries.
- Individual gameplay effect toggles.
- Driving presets.
- Impulse trigger intensity adjustments.
- Advanced effect configuration.
- Four interface skins.
- Multilingual interface support.
- Persistent settings saved in `Documents/MADHaptics Settings/arbiter25-settings.json`.

and umm.....well
- **Counter Telegraph** warns you when an attack is coming. It's OFF by default, with Lowest, Medium and High available. KEEP THIS OFF , in the latest version it destroys how i want combat to feel + it is also sort of broken (i have no intentions of fixing it , it sucks)

Arbiter has a huge catalogue for in-game events and signals that help it understand what's happening in the game at the moment and apply the appropriate effects , it doesn't guess , it knows...for the most part , i have tried my best to make it as bullet proof as i could , there MAY be a stray vibration here and there at times but nothing invasive , some of it might even be from the game itself actually. Native Rumble doesn't simply pass through or mix into MADhaptics Haptic systems , there are multiple protection states for effect and it all intelligently passes through instead of blindly , ideally the game's own rumble should be allowed to still supply rumble for effects i couldn't manage to cover without interrupting or messing up the new designs (that is if the game has anything valuable left to contribute here next to the gazillion effects i had to add). 

---

## MAD LAB 2.0

How the hell do you showcase a haptic feedback mod in a video? That was pretty much the reason I made MAD LAB in the first place.

I recorded three sets of footage along with the haptic data. Connect your controller, pick a clip and you'll feel what was happening in my hands as I played.

- **Interactions** — eating, drinking, refuelling, traversal, breaking things and a whole lot of little interactions.
- **Combat** — shotgun effects and a fight in the Thunderdome where I tried to squeeze in as many different moves as I could.
- **Vehicle** — driving, car combat and vehicle interactions.

Try the same bit of footage in **Native Rumble** to feel the game's original feedback (for contrast) , then switch to **Intended** to feel my version. If there's something you'd change, open **Lab**, adjust the settings, press **Apply settings**, then go back to **Showcase** and select **Custom**. Playback pauses while you're in Lab.

You can save different presets by name. **Export settings for Arbiter** creates or replaces the settings file in your Documents folder. Restart Arbiter to pick up the changes.

Keep each video and its matching `.madlab` file together in the **Captures** folder beside MAD LAB.exe. If you downloaded the videos separately, that's where they go. Keep their filenames intact.

Also, actually driving the car and feeling the trigger kick back under the finger you're accelerating with is a very different experience from watching me do it. So don't judge too early based on the demo alone, its really just to "convince" you to give the mod a shot.

## Controller Support

| Controller | Support |
|---|---|
| Xbox Series X/S | Primary development and testing platform |
| Xbox One | Intended compatibility |
| Standard XInput controllers | Two-motor adaptation for supported effects |
| DualSense / Edge | Experimental, use a wired USB connection for trigger effects |
| DualShock 4 | Experimental, USB with two-motor adaptation |
| Steam Controller | Experimental, supported USB trackpad pulses on Windows |
| Steam Deck | Experimental on Windows, SteamOS untested |

<img width="544" height="420" alt="MAD_LAB_Xbox" src="https://github.com/user-attachments/assets/fc592306-1a02-49e6-a8c6-186473d42748" />


MADHaptics was primarily designed around the Xbox Series/One controller's four vibration motors, including its two independent impulse trigger motors.

**Using a third-party controller?** I'd expect some controllers advertising impulse triggers to work through the same Windows interfaces that games already use for Xbox controllers. Whether Arbiter can reach all four motors depends on what your particular controller exposes over USB, Bluetooth or its dongle. Seeing “Xbox 360 Controller” in Windows alone doesn't tell you which motors are physically inside it.

If your controller only exposes two motors, Arbiter can adapt effects for the grips. I did get to have this tested on a third-party two-motor controller and it worked. If Arbiter doesn't pick yours up, try connecting it first with other controllers disconnected. For XInput, make sure it's in **slot 0** (the first player slot). Virtual controllers can take that slot too.

Controllers without impulse triggers may provide a different experience. Experimental controller support should not be considered equivalent to the extensively tested Xbox Series experience in any way , i couldn't test the mod on the experimental hardware but i've added the support in hopes that it ideally works right out of the box for most people or atleast leaves something to build upon for collaborators as the project is open-source. I've already spent weeks making the mod as good as it is and i can't promise its flawless , i could only test on my steam copy and the controllers i own so pardon me for a lack of support for GOG copy and refinement for the dualsense and other popular controllers.

---

## Game Compatibility

| Game version | Status |
|---|---|
| Steam — Windows | Supported |
| GOG | Unsupported|
| "other" copies| Tested , works as long as the executable is the same as steam or exposes similar addresses|

MADHaptics relies on runtime information exposed by the game's executable. Differences between executable versions may prevent Arbiter from identifying the functions and signals it requires , don't rename your game exe. 

GOG compatibility was investigated during development, but reliable support could not be established. Further work on compatibility is open to community developers.

---

## Installation

1. Download the compiled **Arbiter** distribution from the [Releases](https://github.com/extremisnov-blip/MADHaptics/releases) page.
2. Extract the downloaded archive into a folder of your choice.
3. Connect your controller and leave vibration enabled in Mad Max.
4. Launch Arbiter and Mad Max.
5. Configure your preferred haptic settings through Arbiter.

You can leave Arbiter outside the game folder. No ASI loader or MAD LAB installation is required. Keep Arbiter running while playing. Stop and restart after changing settings.

If you wish to use Arbiter with Mad Max automatically without having to launch it seperately , use the create shortcut option , select the shortcut or game exe you use to launch the game and Arbiter will create a shortcut that you can then use to launch the game alongside it , ideally relevant settings should be turned ON (ON by default) under program settings inside Arbiter 2.5 (and later) so that after connection to the game upon launch , Arbiter , minimizes to the tray and quits itself automatically upon game exit (disconnection).

For release-specific requirements and instructions, refer to the information provided alongside the downloaded distribution.

---
## Troubleshooting
Arbiter disappears or vibration suddenly stops mid-game
First check your controller's battery and whether Arbiter is still running in the system tray. If it’s gone, check Windows Security.
While testing the published 2.5.5 build, I had Microsoft Defender quarantine Arbiter during gameplay. The first flashlight click worked and the next one didn’t. Arbiter uses Frida to observe gameplay signals, but I don’t yet know what triggered the detection. I’m submitting the executable to Microsoft for analysis. A false positive hasn’t been confirmed.
Open Windows Security → Virus & threat protection → Protection history. Expand the alert from the time feedback stopped and check whether the affected file was `Arbiter.exe`. Note the exact detection name.
If Defender quarantined Arbiter, leave it quarantined while the detection is unresolved. Keep real-time protection on and avoid adding exclusions. If you already allowed it, go to Virus & threat protection → Allowed threats, select the matching entry and choose Don't allow.
Under Virus & threat protection updates, select Protection updates → Check for updates. Check the release notes for a review result or a replacement build.
Once the affected build has been cleared or a fix is available, download the appropriate archive from Releases, extract it to a fresh folder and scan it with Microsoft Defender before launching. If the alert returns, stop there and report it with the detection name, Arbiter version and when it happened. Redact personal paths from screenshots.
If there’s no matching alert, reconnect your controller as the first XInput device (slot 0), check that vibration is enabled in Mad Max and restart Arbiter. If it still fails, see Feedback and Bug Reports.
Microsoft’s Protection History guide · Windows Security settings

## Recommended Experience

For new players, it is recommended to begin with the default configuration and the **Intended** driving preset and **Dev's Mix** under Impulse Strength.

The newest driving system is deliberately responsive to actual driving conditions. Gentle acceleration, aggressive driving, rapid gear changes and sustained cruising are intended to produce different sensations.

Higher intensity does not necessarily mean better haptic feedback. The patterns have been designed with contrast, timing and variation in mind.

Give yourself time to experience different gameplay situations before adjusting the settings.

---

## About the Project

MADHaptics originally began as an attempt to introduce missing vibration feedback for light punches in Mad Max.

What followed was an extensive reverse-engineering and haptic design project, exploring the game's internal events, animations, audio signals, vehicle telemetry and native vibration behaviour.

Version 2.5.5 represents the culmination of this work. A TON of effort went into this mod despite it being created with A.I. assistance. As an artist myself, I also designed Arbiter's look, its skins and drew the icon myself. MAD LAB 2.0 now has its own animated controller layouts for Xbox Series, DualSense, DualShock 4, Steam Controller and Steam Deck.

None of the designs and patterns were conjured up by the A.I. itself , i meticulously designed all the effects you feel in this mod by myself , they are a reflection of my own taste in haptics design as someone who's very passionate about controllers and how they bring you closer into the action via these haptic sensations. I've always felt that Controller Vibration/Haptic Feedback has always been incredibly under-appreciated by most people , even when something as incredible as the Dualsense  or Nintendo's HD Rumble never ends up being a bigger part of any conversation and most studio simply don't care to develop special experiences surrounding them if they are not working under Sony or Nintendo. Mad Max missed its opportunity to add meaningful haptic feedback for so many of its interactions and gameplay systems and didn't even utilize the impulse triggers in the slightest back when it released , despite the impulse triggers already being a thing during its production and launch , this mod finally fixes that and gives this game what it deserved all that time ago.

---

## Source Code and Community Development

MADHaptics is an open-source passion project.

If you’re building from source, check the version in the source folder against the [release](https://github.com/extremisnov-blip/MADHaptics/releases) you want to build. Arbiter and MAD LAB each have their own README and build instructions. I have private documentation of how everything works that i would be happy to provide alongside my own insight to help fork the mod.

Community developers interested in expanding the project are welcome to explore:

- Additional gameplay interactions.
- New controller implementations.
- Compatibility with other game executable versions.
- Alternative haptic designs.
- Improvements to runtime detection.
- Native implementations of the haptics engine.

MADHaptics is part of my broader **HF-MDK** project (Haptic Feedback Modding Development Kit), exploring controller haptics design, runtime observation and development utilities.
I may work on other games in the same way later after a long break , such as the Arkham games or Splinter cell , and alike. 

---

## Feedback and Bug Reports

If you encounter an issue, please include your game version, controller model, connection method, Arbiter version and a description of the circumstances in which the issue occurred. For Arbiter, check `Results/Arbiter25-Latest.zip` beside the app before starting another session. For MAD LAB, use **Developer → Open logs**. Review logs before sharing them.

Please distinguish between reproducible technical issues and personal preferences regarding vibration intensity. And if vibration suddenly stops working , ummm...check your controller's battery level.

The mod provides extensive customisation precisely because haptic feedback is a subjective experience.

[Report an issue](https://github.com/extremisnov-blip/MADHaptics/issues)

---

## Credits

**Developed and designed by extremisnov-blip.**

Reverse engineering, programming assistance, technical research and documentation supported by ChatGPT , Claude and Gemini.

Special thanks to the creators of the thunderdome, entityspawner and the sandbox save file mods , without these three , rigorous testing to make the mod bullet proof wouldn't have been possible.

Mad Max is the property of its respective rights holders. MADHaptics is an unofficial community project and is not affiliated with Avalanche Studios or Warner Bros. Games.


