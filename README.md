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
- Gear-specific vibration patterns and gear shifts.
- Vehicle impacts and other driving-related events.
- Independent intensity controls for native and custom haptics.
- Haptic arbitration, prioritization and motor ownership.
- Dedicated impulse trigger feedback.

Arbiter runs externally alongside the game and does not require modification of the original game files.

## MAD LAB

MAD LAB is a standalone demonstration, testing and customization application. It uses gameplay recordings synchronized with captured haptic data, allowing users to experience the system without installing or running Mad Max.

Its features include:

- Real-time comparison between native, custom and hybrid haptic feedback.
- Synchronized four-channel haptic playback.
- Individual motor testing and controller diagnostics.
- Real-time intensity and preset switching.
- A dedicated Lab interface for customizing haptic profiles.
- Configuration export for use in Arbiter.

MAD LAB also serves as a controlled environment for evaluating controller compatibility and experimenting with haptic settings without having to reproduce gameplay scenarios.

## MInput (Mad Input)

MInput is the shared controller recognition and hardware communication layer used by MADHaptics.

It handles controller identification, backend selection, hardware capabilities and vibration output through supported communication interfaces.

Its purpose is to accommodate different controller implementations without requiring changes to the underlying haptic design.

## Controller compatibility

MADHaptics is primarily designed for Xbox One and Xbox Series controllers, specifically around their four-motor configuration consisting of two main vibration motors and two impulse trigger motors.

- Xbox Series controllers have been tested over USB and Bluetooth.
- Third-party controller compatibility is experimental.
- Impulse trigger support depends on the controller's hardware and available communication interfaces.
- An optional two-motor fallback is available for controllers without functional impulse triggers, although this is not the intended haptic configuration.

Controller compatibility is expected to improve through further testing and community feedback.

## Installation and usage

Compiled Windows builds of Arbiter and MAD LAB are available under the **Releases** section of this repository.

**Arbiter:** Extract the archive, connect your controller, launch Mad Max, open Arbiter and press Start. Keep Arbiter running during gameplay.

**MAD LAB:** Extract the archive, launch the application and complete the controller setup before selecting a demonstration.

Neither compiled application requires a separate Python installation.

## Current development scope

A significant portion of the core gameplay systems in Mad Max is currently covered, although not every gameplay interaction has a dedicated haptic implementation.

Future development interests include:

- Expanding haptic coverage across remaining gameplay systems.
- Improving controller identification and hardware compatibility.
- Developing a more extensive, hardware-specific implementation for DualSense.
- Exploring the applicability of the project's systems to other games.

There is currently no fixed development schedule.

## Feedback and contributions

Feedback regarding haptic design, controller compatibility, software issues and potential improvements is welcome.

For controller-related issues, relevant MAD LAB diagnostic logs can help identify hardware communication and compatibility problems. Please review logs for personal information before sharing them.

## Source code and licensing

The repository contains the public source code for Arbiter, MAD LAB, MInput and their associated build scripts.

MADHaptics is distributed under the MIT License. Third-party components retain their respective licenses and attribution requirements.

MADHaptics is an unofficial project and is not affiliated with Avalanche Studios, Warner Bros. Games, Microsoft or Sony.
