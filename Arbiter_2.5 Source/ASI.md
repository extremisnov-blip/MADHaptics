# MADHaptics configuration v1

Use File → Export ASI settings to write MADHaptics.ini with the current selections, including unsaved changes. Choose File → Save settings for Python. Arbiter stores arbiter25-settings.json in the MADHaptics Settings folder in Windows Documents. There are no import commands. Language is a separate local preference in arbiter-language.txt. It never changes motor output.

Run Configure.cmd in the source folder, or launch Arbiter.exe with --config-only to edit without starting game detection or controller output. Close an existing instance first. The editor disables hardware tests. Normal Run.cmd is the Python engine. Never run both engines together.

## Future Rust reader

The included MADHaptics.ini contains the intended Python defaults. Rust support is pending. Do not assume RC1 reads this file. On each ASI load, resolve the module directory and read MADHaptics.ini there once. Begin from compiled defaults. Missing or unreadable files, unsupported schema, duplicate keys or invalid values should leave the entire default profile active. Valid partial files override only supplied fields. Use the Python launch_profile function in asi_config.py as the reference. No live reload.

Read UTF-8, an optional BOM, a single [MADHaptics] section and key=value pairs. Keys are lowercase. Boolean fields use true or false. Other switches use on or off. Do not translate tokens. The version string is informational. See ASI-schema.json for exported defaults and allowed choices. Desktop preferences are retained for round trips. The future ASI should ignore desktop-only keys. Controller backends and experimental modes require independent compatibility checks.

For food, add master and individual delays in milliseconds. Negative moves earlier. Each input ranges from −1000 to 1000 in steps of 50. Overlaps take the maximum per channel. Clip expiry still cancels output. Disabling the advanced view hides controls while keeping their values active.

## Interface

Language files in locales are UTF-8 JSON. Each has a native name, rtl flag and strings dictionary. Use English text as the fallback key. Diagnostics stay in English. Long technical help, some hardware and operating system dialogs, and some status details still use English. Non-English troubleshooting tips are abbreviated. Verify layout and text shaping on Windows.

The novelty button opens a YouTube link on the 30th consecutive press. Edit videos.txt beside the program to change the pool or empty it to disable. Spanish selection checks only for the presence of CPY.ini beside the running game. No file contents are read.

RC4 fixes native=true and redirect=on. Side burner routing still requires native output, vehicle triggers and independent four-channel feedback. Older saved profiles are normalized on load.

RC5 adds zipline=on and strong_zipline=off. Ignore strong_zipline whenever zipline is off. Hardware enhancements default to true while experimental stays off.

RC7 keeps the saved IDs stable. legacy = Legacy, intended = Intended 0.5, intended2 = Intended (default). trigger_strength is displayed as Impulse Strength.

RC8 exports normal or adapt. Map an older output=mix to adapt when reading saved settings.
