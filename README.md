# MADHaptics

**MADHaptics** is an open-source, telemetry-driven haptics system for *Mad Max* (2015) by Avalanche Studios. Rather than simply boosting rumble strength, it reads live gameplay telemetry to deliver layered, context-aware controller feedback—with dedicated support for four-motor Xbox impulse triggers.

---

## Suite Overview

### **Arbiter** *(Runtime Haptics Mod)*
The live gameplay companion that runs alongside *Mad Max*:
- **Telemetry-driven feedback:** Dedicated haptics for hand-to-hand combat, driving dynamics, engine RPM, gear shifts, and vehicle impacts.
- **Native + custom arbitration:** Intelligently blends and arbitrates between the game's native rumble and custom haptic channels.
- **Four-motor impulse trigger support:** Independent routing and intensity controls for main rumble motors and Xbox impulse triggers.
- **Real-time tuning:** Adjust custom and native intensities or switch presets on the fly.

### **MAD LAB** *(Interactive Haptics Sandbox & Configurator)*
An offline testing and tuning environment—no *Mad Max* installation required:
- **Live A/B comparison:** Switch between *Native*, *Custom*, and *Hybrid* feedback modes using captured gameplay telemetry and footage.
- **Hardware diagnostics:** Test individual controller motors and verify impulse trigger routing.
- **Preset authoring:** Dial in your preferred feel in the Lab tab and export configuration files directly into **Arbiter**.

---

## Quick Start (Pre-Built Releases)

Pre-packaged Windows builds are available on the [**Releases**](../../releases) page and do not require a separate Python installation.

1. **Arbiter:** Extract the full ZIP archive into a folder of your choice, connect your controller, launch *Mad Max*, run `Arbiter.exe`, and click **Start**. Keep Arbiter running in the background while playing.
2. **MAD LAB:** Extract the full ZIP archive, connect your controller, and launch `MAD LAB.exe`. Follow the initial controller setup prompt and pick a scenario to preview the haptics.

> **Note on file sizes:** Standalone builds bundle their own Python and media runtimes. `MAD LAB` is a larger download than `Arbiter` because it includes captured demo footage for offline testing.

---

## Hardware & Current Limitations

- **Controller support:** Primarily designed and tuned around **Xbox One** and **Xbox Series** controllers with impulse triggers.
- **Third-party controllers:** Compatibility is experimental. Impulse trigger availability depends on your controller's hardware and connection mode (USB vs. Bluetooth/dongle).
- **Impulse triggers recommended:** An option exists to fold all haptic channels into the main motors, though using impulse triggers is strongly recommended for the intended experience.
- **Coverage:** Core combat and driving loops are implemented, with additional gameplay events planned for future updates.

---

## Troubleshooting & Logs

Detailed diagnostic logging is built in for troubleshooting controller detection or trigger routing issues (keep diagnostics disabled during normal gameplay).

If your controller or impulse triggers aren't behaving as expected, open an **Issue** and attach your log files from **MAD LAB** along with your controller model and connection method.

---

## Roadmap & Vision

MADHaptics is an independent experiment in bringing modern, multi-channel haptics to classic PC games. *Mad Max* is the first implementation:
- **Phase 1 (Current):** Expand event coverage and refine vehicle/combat haptics in *Mad Max*.
- **Phase 2 (Planned):** **DualSense** adaptive trigger and voice-coil haptics support for deeper tactile feedback.

Feedback, bug reports, and pull requests are welcome.

---

## Documentation

- [Architecture & Arbitration Overview](ARCHITECTURE.md) *(for developers and contributors)*
