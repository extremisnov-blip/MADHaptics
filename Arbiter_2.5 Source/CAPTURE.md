# Arbiter Capture 07 · RC9 reference recorder

## Windows quick start

1. Extract the full folder to a writable location. Close any other copy of Arbiter, including its tray icon. Keep the Rust ASI and other rumble writers unloaded. This package contains the Python engine.
2. Double-click Capture.cmd. It uses the same Python environment setup and Documents settings as RC9. Run.cmd still starts ordinary RC9 without reference recording. Detailed diagnostics and OBS aren't required.
3. Start the game with your normal controller. Wait for the Recording title or check the window from the tray. Capture starts when the runtime arms. Keep enough free disk space for a long session. The writer stops if free space falls below 128 MiB.
4. Play normally. F8 optionally places a marker near a problem. No manual event labelling is required. Controller samples are taken when available, including during menus. Stop before unplugging the controller or quitting the game.
5. Click Stop and restore. Wait for offline verification to finish. File → Open captures opens Documents/MADHaptics Captures. Each session gets a unique .jsonl.gz file. Share that compressed file. The adjacent .report.json is a small summary. Review the data first. Nothing is uploaded automatically.

Try a short session with at least one obvious effect before the full run. For the full run include a moving bailout, stationary exit, big landing, light strikes, counters, finishers, climbing, food, reload, cruising, impacts and explosions. Include quiet gaps. A recording only tests actions, settings and combinations that occurred. If testing another profile, stop and start a new session.

## Results

PASS means this Python engine reproduced the recorded decisions and motor requests. REVIEW means a quality flag such as lost events, a long gap or no motor activity. MISMATCH includes the first discrepancies by record number and elapsed milliseconds. A .partial file is unfinished. Keep it for investigation, never treat it as an approved reference. Verification can take time on long recordings. If interrupted after finalization, run Verify.cmd again. Drag a particular .jsonl.gz onto it or double-click for the newest capture. Export_MadLab.cmd works the same way and adds a CSV.

This tests commands, not physical vibration, game hook equivalence, or actual USB/Bluetooth delivery. The normal stop and watchdog zero writes are outside the gameplay timeline. Experimental resistance is not reconstructed. Use normal MInput for a four-motor reference. Keep RC9 settings constant during a run. Source capture mode only. No separate overlay, video capture, Rust binary or MAD LAB player is included.

## Data contract for Rust and MAD LAB

Gzip UTF-8 JSON Lines, schema arbiter.capture/1. Process records in seq order from 1 without sorting by timestamp. Header includes settings, channel count, mode, drink button, monotonic start seconds and motor order. Relative ms = (t - start) * 1000. The recording includes selected game event payloads, animation paths, timing, native requests, settings and gamepad state. Game hook data may contain process addresses. This is not a raw process dump.

- event contains the accepted Python event row before dispatch, t for event arrival, now for processing, wall for age checks in Unix milliseconds. Upstream hook filtering is outside this boundary.
- tick advances the engine, pad optionally follows at the same t. A null pad means disconnected. Each frame closes a tick. Do not interpolate or re-sort input events. marker is an optional F8 timestamp.
- frame has requested four-channel logical output, held last acknowledged command, wrote, custom before mixing, layer for supplemental effects, claim, owner, position and effect labels. Only feed inputs to the candidate. Use frame as the reference. Hardware may clamp output. The Python verifier feeds a recorded write acknowledgement back after comparing the request to model the next write decision.
- health summarizes available loss counters. end closes the recording. A sequence gap, malformed file or missing footer must not pass.
- CSV has seq, ms, owner, write, most recent raw native request (unsigned 16-bit, before filtering), then requested, held, custom and layer channels in LT, RT, LM, RM order, percent. Use held for command visualization. The native columns are last seen, not an eligibility decision. Use JSONL for replay.
- Future Rust output CSV needs seq and requested_LT, requested_RT, requested_LM, requested_RM, one row per frame. Run .build-env\Scripts\python.exe Replay.py recording.jsonl.gz --compare rust.csv to compare exact logical output. No matching live hooks are implied by a pass.
