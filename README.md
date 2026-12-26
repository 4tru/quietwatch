<p align="center">
  <img src="docs/hero.svg" alt="QuietWatch — nighttime microphone monitor" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-0.1.0-55e6bd?style=flat-square" alt="Version 0.1.0">
  <img src="https://img.shields.io/badge/platform-Arch%20%2F%20CachyOS-1793D1?style=flat-square&logo=archlinux&logoColor=white" alt="Arch and CachyOS">
  <img src="https://img.shields.io/badge/license-GPL--3.0--or--later-8b9db4?style=flat-square" alt="GPL-3.0-or-later">
  <img src="https://img.shields.io/badge/privacy-local%20only-55e6bd?style=flat-square" alt="Local only">
</p>

<p align="center">
  <a href="#get-started">Get started</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#privacy">Privacy</a> ·
  <a href="#roadmap">Roadmap</a> ·
  <a href="https://github.com/4tru/quietwatch/issues">Report an issue</a>
</p>

---

## Your voice, at a glance.

A late-night match shouldn't wake the whole house. QuietWatch turns your microphone into a live loudness meter, with personalised visual warnings that help you notice when your voice gets louder. No account, recordings, speech recognition or internet connection required.

<p align="center">
  <img src="docs/dashboard.jpg" width="900" alt="QuietWatch dashboard in demonstration mode, showing a live relative loudness meter, a fifteen-second history and adjustable quiet-zone settings">
</p>

<sub>Dashboard shown in demo mode with simulated readings.</sub>

## Get started

**First release:** Arch Linux / CachyOS, with Python 3, Qt 6 and PipeWire or PulseAudio. On an already fully updated Arch-based system:

```bash
sudo pacman -S --needed git python-pyqt6 python-numpy libpulse
git clone https://github.com/4tru/quietwatch.git
cd quietwatch
python -m quietwatch
```

For a desktop menu launcher instead, run `bash install.sh` from the cloned repository. It installs only to your user account and will not replace an existing installation.

Want to explore the UI without opening your microphone?

```bash
python -m quietwatch --demo
```

### Set your quiet zone

1. Select your microphone and press **Start monitoring**.
2. Speak at the volume you normally use at night.
3. Press **Calibrate from a quiet voice**, or adjust the warning slider.
4. Open **Compact monitor** and keep it visible while gaming.

## How it works

| Level | What it means |
| :--- | :--- |
| 🟢 **Quiet** | Below your personalised warning threshold. |
| 🟡 **Getting louder** | At your threshold or above. Time to ease back. |
| 🟠 **Too loud** | Six decibels above your threshold. |
| 🔴 **Very loud** | Twelve decibels above your threshold. |

QuietWatch calculates RMS and peak levels from short audio windows in memory. It smooths momentary changes so warnings don't flicker whenever you make a stray sound. You can see the last 15 seconds, peak level, highest session level and percentage of time above your limit. Your chosen sensitivity persists between launches.

**What does dBFS mean?** Decibels relative to the maximum digital signal your microphone can report. This is not a calibrated physical sound-pressure measurement (dB SPL). Mic gain, distance and background noise affect the number. QuietWatch cannot determine whether someone elsewhere can hear you; calibrate for your own environment.

## Privacy

- Monitoring is **off until you press Start**.
- No audio recordings or speech transcripts.
- No network requests, telemetry, account or AI service in the app.
- Only rolling loudness statistics are held in memory; preferences are saved locally.
- Stop monitoring or close the app to release the microphone.

## Build and test

```bash
python -m unittest discover -s tests -v
QT_QPA_PLATFORM=offscreen python -m quietwatch --demo
```

The audio engine and user interface are tested separately. Microphone data is handled through the PulseAudio-compatible client `parec`; no system-wide input settings are changed.

## Roadmap

| Platform | Status |
| :--- | :--- |
| Arch Linux / CachyOS | 🟢 Source preview available |
| Other Linux distributions | 🟡 Planned packaging and testing |
| Windows | ⚪ Planned |
| macOS | ⚪ Planned |

The compact monitor requests an always-on-top window. Some Wayland compositors and exclusive-fullscreen games may limit this; use borderless or windowed mode if needed.

## Contributing

Found a bug or have a feature idea? [Open an issue](https://github.com/4tru/quietwatch/issues). Include your Linux distribution, desktop environment, audio backend and app version. Please don't attach private audio recordings.

## License

[GNU General Public License v3.0 or later](LICENSE). Open source, local by design.
