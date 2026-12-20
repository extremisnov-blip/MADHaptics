# Arbiter 2.5 verification

See AUTOMATED_TEST_RESULTS.txt for this revision. New checks exercise settings persistence, both Intended boost levels, Legacy preservation, animation and audio deduplication, and simulated motor output for all six on-foot reload variants. Windows startup, controller response and live event timing still require Windows testing.

## Historical results before the food and reload changes

The previous 219 automated checks passed, including settings migration, motor scaling, adaptive routes, simulated stealth, interaction timing, header asset selection and the local compatibility report. The Recommended test now checks that the refined preset is the default and the manual preset can still be selected.

Two earlier, unmodified test suites were also loaded against this implementation. Their counts overlap with the current tests.

| Source | Outcome |
| --- | --- |
| MADHaptics_Arbiter_2.0_Final_Source | 96 of 97 passed. LauncherTests.test_scan expects immediate connection on the first poll. |
| Arbiter_2.0_Experimental_Hardware_Source | All 112 passed, including the later two-poll startup check. |

The second poll deliberately allows the game to start before connection. The two historical expectations conflict. The two-poll behavior remains.

## Recorded driving replay

The vehicle model received recorded driver transitions, frame snapshots and start signals from two December 18 sessions. Each was replayed in Legacy, Intended and Intended 2.0 with Adaptive Cruising on and off. Motor requests stayed within 0–100. Both Intended designs gave the following results.

| Capture | Entry starts | Boost activations | Sustained peak reached |
| --- | ---: | ---: | --- |
| 224042 | 4 | 3 | 10% left and 5% right |
| 232604 | 2 | 5 | 10% left and 5% right |

Cruise softening engaged in both driving captures when enabled and stayed inactive when disabled. These are sampled replays, not new live sessions. Neither a physical controller nor game attachment was tested here. The header test checks drawing calls and packaged asset names. The Windows interface and PyInstaller build still require Windows verification.
