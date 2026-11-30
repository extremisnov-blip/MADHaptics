# MADHaptics

MADHaptics is an independent, open-source project focused on implementing a new haptic feedback system in Mad Max (2015), developed by Avalanche Studios.

The project aims to make better use of modern controller hardware by introducing context-sensitive haptic feedback based on gameplay events. The system operates alongside the game's original vibration system, which can also be independently enhanced and customized.

MADHaptics currently consists of two public applications, Arbiter and MAD LAB, supported by a shared controller communication layer called MInput.

## Arbiter

Arbiter is the main runtime application responsible for observing gameplay events, generating custom haptic feedback and managing the interaction between native and custom vibrations.

Current implementations include:

- Combat actions and hit-confirmed feedback.
- Enemy attack telegraphs.
- Dynamic engine RPM feedback.
- Gear-specific vibration patterns and gear shifts
