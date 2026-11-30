# MADHaptics

MADHaptics introduces gameplay-driven haptics to Mad Max (2015) by Avalanche Studios. Rather than simply amplifying original rumble, Arbiter responds to gameplay events and mixes custom and native feedback. The project is designed around the four motors of Xbox One and Xbox Series controllers, with an emphasis on impulse triggers.

## Applications

- **Arbiter** — live haptics for Mad Max, with independent intensity settings and controller output routing.
- **MAD LAB** — standalone synchronized gameplay demonstrations, motor testing, native/custom/hybrid comparisons, real-time preset switching and settings export.
- **MInput** — shared controller identification and output routing used by both applications.

## Using the release

Download the Windows ZIPs from Releases and extract each complete application folder. No separate Python installation is required for the frozen builds. Connect your controller, start Mad Max, open Arbiter and press Start. Keep Arbiter running while playing. For MAD LAB, open the application, complete controller setup and select a demonstration.

## Building from source

Use 64-bit Windows with Python 3.10 or newer (Python 3.13 was used for the supplied 1.0 build). From the repository root in PowerShell:

```powershell
python .\Build_All.py
```

The builder installs dependencies and packages both applications under `Windows_Builds/<timestamp>/`. To build one application, pass `arbiter` or `madlab`. Use `--skip-install` only if all required dependencies are already installed.

For a source-only MAD LAB session, install its requirements and run `python .\demo_lab.py` from the `MAD LAB` directory. The source includes the replay core. To add demonstrations to a frozen build, put the paired media and `.haptics.json` files in its `Captures` folder. See [capture naming](MAD%20LAB/Captures/README.md). The source repository does not contain the large video files.

## Compatibility and limitations

Four-motor behavior has been tested on a limited range of controllers, including Xbox Series over USB and Bluetooth. Third-party hardware support and alternative output routes are experimental. A two-motor impulse-trigger fallback is optional and disabled by default. Not every gameplay event has bespoke feedback. Check relevant local diagnostics for controller issues and remove personal information before sharing logs.

## License and credits

MADHaptics original code is intended to be released under the repository's MIT license. Third-party components retain their own licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Artwork, game imagery and recordings are separate from the software license and remain subject to applicable rights.

MADHaptics is an independent, unofficial fan project, not affiliated with Avalanche Studios or Warner Bros. Games.
