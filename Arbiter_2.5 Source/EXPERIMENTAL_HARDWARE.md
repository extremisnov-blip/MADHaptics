# Arbiter 2.5 experimental hardware developer guide

## Player setup

These adapters target Windows. Physical compatibility and feel remain unverified.
Keep Experimental Hardware set to Off to use the standard MInput path.
No change to the Mad Max installation is needed.

1. Launch Arbiter before the game. Stop an active session before changing output.
2. In the top bar, select Experimental Hardware. Pick one route.
3. Use Main motors to feel left and then right. For USB DualSense or Valve pads, leave translation enabled and try Impulses. Rest fingers lightly on L2/R2 or on the pads. Resistance sends one brief R2 effect. Reset output sends a neutral request. A successful write alone cannot confirm what you felt.
4. Save, then start the game. If connection fails, stop Arbiter, select Off and save. If a trigger stays loaded, close other output apps, reset the output and reconnect the USB cable.
5. Report controller model, USB or virtual route, enabled boxes, whether each test was felt, and the first error. Review diagnostic logs before sharing.

## Routes

- DualShock 4 USB sends standard left/right rumble to Sony 054C devices 05C4 and 09CC. It uses the existing two-motor adaptation.
- DualSense USB targets Sony 0CE6 and Edge 0DF2. With translation disabled, body rumble uses two-motor adaptation. Translation requests conventional rumble plus oscillation on the corresponding trigger. It does not stream audio haptics. Trigger oscillation may only be felt when pressed.
- Steam on Windows requires one XInput controller in slot 0, visible to Arbiter itself. Without pad pulses this is a two-channel route. The extra path, enabled by default on fresh profiles, sends short USB pulses to the first and second pads. It requires exactly one supported Valve vendor collection. The USB product allowlist is 1102, 1205 and 1302 with vendor 28DE. Other IDs, wireless dongles and Bluetooth HID are excluded. Older pads may share actuators with rumble. Independent four-channel output is not guaranteed. SteamOS is untested and unsupported.
- Virtual XInput targets the same single slot without direct Sony or Valve reports. Use this with a translation layer when the physical device is hidden. Steam can expose a controller only to the game. If the test fails, check visibility first.

All routes leave game input to the game or the user's existing mapper. Direct Sony output still needs the physical USB interface visible to Arbiter. Driving pressure needs fresh mapped accelerator/brake input through XInput slot 0. Avoid duplicate rumble writers. Do not enable experimental hardware unless you intend to override the home hardware route. Turning it off restores the existing preferences. Experimental flags persist in exported profiles.

## Output contract

The main program imports experimental_output only when selected or when opening the test window. The default route still runs output_route.choose. FinalTest.Runtime passes the experimental device channel count to the original mixer. A session-local normal output setting permits automatic two-motor adaptation, while translated four-channel routes receive LT, RT, left body and right body at 0–100. Neither changes stored Xbox output preferences.

Fresh profiles enable DualSense trigger translation, adaptive pressure and shift resistance. Existing saved flags take precedence. The Sony driver uses classic rumble. The adaptive path evaluates live driving data even when ordinary rumble is zero. Resistance takes priority over same-side oscillation while the pedal is pressed. Forward shifts give 35 ms release followed by 70 ms higher resistance on the active pedal. Legacy relaxes in gears five and six after one second. Intended 0.5 and Intended use the scaled live pedal output for acceleration resistance and the selected gain for braking and shifts. Confirmed boost overrides shifts during the hold and recovery. The older pulse path has a 450 ms accent. Stale input, stale gear data, airborne state, seat changes and driving fade remove adaptive load. Trigger strength is quantized. Gear six and boost can reach the same cap. No feedback writes change controller input values.

GuardedOutput serializes adaptive writes with its emergency zero. Manual stop, normal close, test cleanup and watchdog trip attempt to clear output. Physical removal, blocked drivers and abrupt process termination can prevent delivery. Pad pulses use finite counts. Steam falls back to its existing XInput slot when the USB pad interface cannot open. A failed XInput connection still stops startup.

## Contributor checks

Run python -m unittest discover -p '*Checks.py' from the extracted source (use double quotes in Windows cmd). Mock tests cover the USB report layout, device filtering, defaults, cleanup, stale input, watchdog and changing trigger load during silent frames. Build.cmd runs a packaged startup check with a hidden hardware panel. Test on real hardware before claiming support. Log device identifiers and interface capabilities before adding product IDs. Test all routes for app exit, game exit, cable removal and competing Steam output.

Protocol references

- https://partner.steamgames.com/doc/api/ISteamInput
- https://codebrowser.dev/linux/linux/drivers/hid/hid-steam.c.html
- https://github.com/osyka-yuri/InputNext/blob/main/docs/dualsense-usb.md
- https://gist.github.com/Nielk1/6d54cc2c00d2201ccb8c2720ad7538db
