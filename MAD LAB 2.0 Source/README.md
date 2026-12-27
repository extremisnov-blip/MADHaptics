# MAD LAB 2.0

Play three Mad Max showcases with synchronized controller feedback. A recording can feel different from driving or fighting yourself. Try MADHaptics in the game before deciding which settings suit you.

## Windows quick start

1. Extract the entire folder to a writable location. Use 64-bit Python 3.12 with the Windows Python launcher.
2. Put the matching videos in Captures. The three .madlab data files are included.
3. Run Build.cmd. The builder installs PySide6, hidapi and PyInstaller, then creates a numbered Desktop_Build folder. Keep everything inside its MAD LAB folder together. Run MAD LAB.exe. To run from source, install requirements with `py -3 -m pip install -r requirements.txt` and open Run.cmd.
4. Pick a language on first launch. The selection lives in Config/language.json. Delete that file to choose again. All 28 Arbiter packs are included. Some controls, explanations and diagnostics use English fallback. Clip names stay as authored.
5. Connect a controller and select Rescan. Verify the motors or continue in visual mode. Feedback starts automatically on supported hardware at the authored strength. Pause to stop the motors. Two-motor adaptation is automatic.

The player runs independently of the game, OBS and Arbiter. For optional WGI support install winrt-Windows.Gaming.Input before building. SDL routes need a compatible official 64-bit SDL3.dll beside the app. Use a single controller for direct HID routes. XInput and WGI also offer manual slot selection. Virtual controllers may mask the model. DualSense and DualShock 4 direct output require USB. Steam Controller trackpad output requires the supported USB interface plus XInput. Steam Deck uses two-channel adaptation. Experimental routes need verification on each device.

## Playback

- Intended plays the recorded motor commands. Native Rumble plays the game's recorded requests. Neither changes when a profile is saved.
- Custom regenerates feedback from recorded gameplay signals using the offline Arbiter 2.5.5 engine. Each OBS cut restarts simulation. History spanning a cut can differ from the original run. Calibration lasts two seconds, with extra preparation time if the renderer is still working. Switching modes while paused keeps playback paused.
- Lab pauses playback. Select Apply settings to update Custom. Your applied profile stays local until you choose Export settings for Arbiter. This creates Documents/MADHaptics Settings/arbiter25-settings.json or asks before replacing it. Restart Arbiter to load it. Named presets live under Config/Presets.
- Play starts immediately. Space toggles playback and F11 switches fullscreen. The Deck layout mirrors the same video inside the handheld display, preserving the original aspect ratio.
- Live inputs appear during playback and while paused. Recorded inputs provide a fallback during playback when controller readings are unavailable. Developer → Controller layout changes only the drawing. The output route remains independent.
- Developer → P.T.S. sets presentation start and end without changing the video. The Developer menu also provides Haptic advance, sync reset and Open logs. Haptic advance is saved per recording. Positive values move feedback earlier. A duration mismatch blocks physical playback. A matching duration alone cannot verify timing.

## Source map

demo_lab.py contains the player and setup flow. studio.py manages presets, mode changes and export. sets.py pairs media with recordings and validates input timing. timeline.py looks up motor frames. replay_core contains the offline simulation and its signal catalogues. device_view.py positions controls and animates the approved SVGs in art. controller.py owns motor writes, disconnect handling and the output timeout. experimental_output.py handles Sony USB and Steam trackpad effects.

Run `py -3 -m unittest discover` for the unit tests and `py -3 test_sets.py` to exercise the included tracks. Use the controller qualification screen to check real hardware.

## Counter Telegraph

Counter Telegraph warns of incoming attacks using HUD cues. Counter Vibrations controls feedback when you counter. Leave Telegraph off for the intended experience or choose Lowest, Medium or High. Repeated warnings can retrigger feedback. Protected moves take priority.

In Lab, choose the level under Feedback, apply settings and select Custom in Showcase. Intended and Native Rumble stay unchanged.
