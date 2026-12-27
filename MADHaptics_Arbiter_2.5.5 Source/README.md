# MADHaptics · Arbiter 2.5.5

Arbiter is a Windows companion app for the Steam version of **Mad Max**. It reads animation playback, gameplay events, vehicle telemetry, FMOD event names and native rumble requests. It uses those signals to time effects for the controller grips and impulse triggers. The Xbox Series controller is the primary target.

## Run from source

1. Install 64-bit Python with Tk on Windows. Python 3.13 is recommended. Extract the complete source folder to a writable location.
2. Connect one controller and close other rumble writers, including any experimental MADHaptics ASI. Double-click **Run.cmd**. The first run creates a local virtual environment and installs the packages in `requirements.txt`.
3. Launch the Steam game. Let Auto Scan connect, or select **Start Arbiter**. Use **Stop and restore** before switching devices.

**Configure.cmd** opens preferences without starting a session. Settings are stored in `Documents/MADHaptics Settings/arbiter25-settings.json`. Existing preferences take precedence over defaults. The game executable matters because the observer uses build-specific locations. GOG compatibility is unverified.

For DualSense, DualShock 4, Steam Controller, Steam Deck and virtual XInput routes, see [Experimental hardware](EXPERIMENTAL_HARDWARE.md). These routes are experimental. A controller exposing only two channels cannot reproduce independent trigger vibrations.

## Changes since 2.5

- **Driving recovery.** Intended tracks RPM climbs and shifts during boost and held acceleration in the air. Landing impacts can play through the boost fade without restarting the climb.

- **Driving.** Dev’s Mix combines stronger kicks, boost and burnout with less intense RPM peaks. Strong RPM kicks and Stronger Top Speed Pressure can be toggled independently. Boost Haptics uses matching driver telemetry and an 800 ms hold followed by 600 ms of recovery. A new confirmed boost can restart it.
- **Impacts and vehicle weapons.** Standard rams use 50%, 80% or 100% grip peaks and 10%, 24% or 40% trigger peaks. Stronger Ramming Effect retains the longer landing-style pattern. Sniper recoil accepts the firing event or vehicle signal. Shared firing audio needs recent player input. Low-speed bailouts have a separate roll effect.
- **Combat.** Added dedicated Feral Blaster counters, experimental Top Dog executions and Thunderstick stab and kick feedback. The stab peaks at 90% and the kick at 70%. Confirmed shiv accents survive animation changes. Strangle uses a delayed bone-crack cue and an animation-clock fallback. On-foot shotgun recoil uses a confirmed firing sound.
- **Stronger Final Blows** is on by default under On Foot. During a confirmed finish, Arbiter can use a live game rumble that began up to 150 ms before or after contact. Each grip takes the stronger of the two signals. Earlier stages stay protected, and the game never drives the trigger channels through this option. Turn it off to keep the custom finish on its own.
- **Impact tuning.** The German suplex alternates sides for 120 ms each, then hits all four channels at 100% for 85 ms and fades over 620 ms. Elbow drops peak at 95% on the grips. Shiv finishes last 275 ms or 325 ms according to the animation, with the original intermediate accents. These changes apply with either setting. Weapon breakage uses the clothesline pulse when Max’s breakage animation plays or a break sound coincides with his weapon contact. It follows Basic hits and weapon fallback.
- **Traversal.** Ladder entry and sliding use player camera or sound evidence alongside animations. Slide onset targets 90% of the opening clip. Climbs have a second grip pulse. Evades target 89% of the directional clip or the estimated forward roll phase, with an audio fallback when progress is unavailable.
- **Interactions.** Jimmy Bar pressure alternates between triggers and fades to zero over two seconds of reverse animation travel on both triggers and the right grip. Leaving the pry animation clears the pressure immediately. Low crate kicks use a 100 ms offset. The last hit targets 18% of the exit animation with a scoped wood-crash fallback. Fuel glugs repeat every 600 ms after the opening pair. Food timing can be adjusted per action in 10 ms steps.
- **Desktop and diagnostics.** The wider layout gives the menu and settings more room. Added USB guidance for DualSense, simplified troubleshooting and expanded local logging. ASI export is hidden. The compact trace records effect transitions and motor decisions for up to one hour or 48 MB, whichever comes first.

## Source map

| Start here | Responsibility |
| --- | --- |
| `Arbiter.py`, `launcher.py`, `desktop.py` | Startup, tray, menus and settings controls |
| `settings_panel.py`, `availability.py`, `languages.py`, `locales/`, `skins.py`, `art/` | Defaults, migration, control availability, translations and presentation |
| `MaxObserver/` | Game observation. Start with `Observer.py` for dispatch, `audio_forward.py` for sound selection and `clips.csv` for animation names |
| `FinalTest.py` | Live session, input queue, frame scheduling, capture and controller writes |
| `integration.py` | Vehicle occupancy, ownership, priorities, weapon breakage, final-blow pairing, native rumble, motor mixing and channel adaptation |
| `approved_actions.py` | Jimmy Bar, crate, shotgun, strangle, evade and bailout detectors. Live boost acceptance is in `integration.py` |
| `grand_design.py`, `combat_design.py`, `field08.py`, `arena_combat.py` | Finishers, shiv accents, melee contacts, counters and special enemies |
| `design.py`, `traversal.py`, `refinements.py` | Fuel and water patterns, zipline, ladders, Thunderstick and climbing |
| `calculated.py`, `strikes.py`, `food25.py`, `meal_dialog.py`, `reload25.py` | Interaction mixing, object hits, meal timing, timing UI, reloads and compact traces |
| `ArbiterRuntime/` | Vehicle effects in `MadMax_HapticArbiter_Capture.py`, RPM and boost envelopes in `new_driving.py`, controller routes and the output watchdog |
| `experimental_output.py`, `experimental_panel.py` | Device reports, adaptive resistance, trackpad pulses and configuration |
| `capture_stream.py`, `Replay.py`, `*_Checks.py` | Recording, hardware-free replay and regression checks |
| `asi_config.py`, `ASI-schema.json`, `MADHaptics.ini` | Compatibility code and default data for INI round-trip tests. The desktop app uses JSON. No ASI is bundled. |

Motor values use **left trigger, right trigger, left grip, right grip** order on a 0–100 scale. A useful way to trace a missing effect is to follow the cue through `Runtime.dispatch`, `Engine.sample`, `Engine.mix` and `Runtime.write_frame`. Check the final requested levels as well as the detector. Shared animations can also be played by NPCs.

## Build and verify

Run **Build.cmd** on Windows x64 to build `dist/Arbiter.exe`, run the standalone startup check and package `dist/MADHaptics_Arbiter_2.5.5.zip`. The build uses PyInstaller. Run the offline checks from the source root with `python -m unittest discover -p "*Checks.py"`.

**Capture.cmd** records a session under `Documents/MADHaptics Captures`. Drag a completed `.jsonl.gz` file onto **Verify.cmd** for offline comparison. Normal sessions write `Results/Arbiter25-Latest.zip` beside Arbiter. Detailed diagnostics retain additional logs. Review captures before sharing because they contain gameplay events and controller input. Replay verifies software requests only. Physical delivery and timing require a controller.

See [LICENSE](LICENSE) and [third-party notices](THIRD_PARTY_NOTICES.md).

## Counter Telegraph

Counter Telegraph warns of incoming attacks using HUD cues. Counter Vibrations controls feedback when you counter. Leave Telegraph off for the intended experience or choose Lowest, Medium or High. Repeated warnings can retrigger feedback. Protected moves take priority.
