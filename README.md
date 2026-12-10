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

## REQUIREMENTS

MADHaptics has been tested successfully with Steam Input enabled and disabled using an Xbox Series controller, including impulse trigger support.

Using Steam Input is recommended. You may also want to install [MadMaxFix](https://www.nexusmods.com/madmax/mods/215), which is highly recommended in general and may help with controller detection.

Mad Max itself may fail to recognize certain controllers due to limitations in its native controller support. This is not necessarily an issue with MADHaptics. In fact, Arbiter may successfully recognize your controller even when the game itself does not.

Other controllers, including the new Steam Controller and DualSense, may provide standard vibration feedback, but compatibility remains unverified as I do not currently have access to these controllers for testing.

Community feedback regarding compatibility with other controllers is welcome.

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

### Downloading the applications

1. Open the **Releases** section of this GitHub repository.
2. Select the latest release.
3. Scroll down to the **Assets** section.
4. Download the Arbiter or MAD LAB ZIP archive, depending on which application you want to use.
5. Right-click the downloaded ZIP and select **Extract All**.

Do not download the automatically generated Source code archives unless you intend to inspect, modify or compile the applications yourself.

Both applications are standalone Windows programs. No separate Python installation or programming knowledge is required.

### Using Arbiter with Mad Max

1. Extract the entire Arbiter archive into a folder of your choice.
2. Connect your controller through USB or Bluetooth.
3. Launch Mad Max normally.
4. Open the extracted Arbiter folder and launch the executable.
5. Press **Start** in Arbiter.
6. Return to the game and play normally.

Arbiter must remain running in the background during gameplay. Closing it will stop the custom haptic feedback.

You do not need to place Arbiter inside the game's installation directory or replace any original game files.

The default settings represent the intended haptic design. You can adjust the intensity and behavior of different feedback categories through Arbiter's settings.

### Using MAD LAB

Mad Max is not required to use MAD LAB.

1. Extract the entire MAD LAB archive.
2. Connect your controller.
3. Launch the MAD LAB executable.
4. Follow the controller setup process.
5. Test the individual vibration motors to confirm which ones are functional.
6. Select one of the available gameplay demonstrations.
7. Start playback.

During playback, you can switch between three feedback modes:

- **Native:** The original game's recorded vibration feedback.
- **Custom:** The newly designed haptic feedback.
- **Hybrid:** A combination of native and custom feedback using the haptic arbitration system.

MAD LAB includes gameplay recordings, which accounts for its larger download size compared to Arbiter.

### Customizing the haptics

Both applications offer independent controls for native and custom feedback.

MAD LAB allows you to experiment with these settings during demonstration playback, making it easier to compare different configurations without repeatedly recreating scenarios in the game.

Once you are satisfied with your configuration, export it from MAD LAB and import it through Arbiter's settings.

### Basic troubleshooting

If you are not receiving vibration feedback:

- Confirm that your controller is connected and recognized by Windows.
- Use MAD LAB's individual motor tests to check its vibration capabilities.
- Ensure that vibration is enabled in the game when using Arbiter.
- Check that Arbiter has been started and is running alongside the game.
- Try reconnecting your controller or using an alternative connection method.
- Ensure that all files from the downloaded archive have been extracted. Do not run the executable directly from inside the ZIP or move it away from its associated files.

If the main motors work but the impulse triggers do not, this may indicate a hardware or communication compatibility limitation.

Relevant MAD LAB diagnostic logs can help investigate these issues.

## Development tools

MADHaptics was developed alongside a collection of internal research, observation and testing utilities that collectively form its development kit.

These include:

- **Discovery Tool:** Used to observe and investigate gameplay events, identify potential haptic triggers and understand relationships between different game systems.
- **Arbiter Capture:** Used to record haptic output and synchronize it with gameplay footage for analysis, testing and MAD LAB demonstrations.

These tools are intended for development purposes and are not included in the standard public release.

I am open to sharing the development kit with other developers and modders interested in haptic research, controller feedback systems or similar implementations in other games. Feel free to contact me through this repository if you are interested.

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

If you experience an issue, useful information includes your controller model, connection method, the application you were using and a description of the problem.

For controller-related issues, relevant MAD LAB diagnostic logs can help identify hardware communication and compatibility problems. Please review logs for personal information before sharing them.

Suggestions for new haptic implementations, improvements to existing feedback and contributions to the project's source code are also welcome.

## Source code and licensing

The repository contains the public source code for Arbiter, MAD LAB, MInput and their associated build scripts.

MADHaptics is distributed under the MIT License. Third-party components retain their respective licenses and attribution requirements.

MADHaptics is an unofficial project and is not affiliated with Avalanche Studios, Warner Bros. Games, Microsoft or Sony.

##Antivirus notice

Some antivirus software may flag Arbiter due to its use of Frida for runtime game instrumentation. This is necessary for observing gameplay events and generating haptic feedback in real time.

MADHaptics is not designed to perform any malicious activity. The entire public implementation is open-source and available for inspection in this repository.

If your antivirus flags an executable or dependency, please report the detection so it can be investigated and submitted for false-positive review. Users can also compile the applications themselves using the provided source code and build scripts.

Development credits

MADHaptics is an independently directed project developed with extensive AI assistance.

- Project creator: Concept, haptic design, creative direction, gameplay research, hardware testing and final implementation decisions.
- ChatGPT (OpenAI): Software development, reverse-engineering assistance, system architecture, debugging, testing and documentation.

