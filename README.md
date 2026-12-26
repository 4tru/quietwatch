# QuietWatch

<img src="assets/quietwatch.svg" width="104" alt="QuietWatch logo">
**Stay in the game. Keep the house quiet.**

A local-only, configurable microphone loudness monitor for late-night gamers. Linux preview 0.1.0: tested on CachyOS/Arch with PipeWire's PulseAudio-compatible server. Windows and macOS are not yet supported.

## Run locally
Requires Python 3, PyQt6, NumPy and the PulseAudio client tools (`parec`, `pactl`).
For an already fully updated Arch/CachyOS system:
```sh
sudo pacman -S --needed python-pyqt6 python-numpy libpulse
python -m quietwatch
```

To install a user-local desktop launcher, run `bash install.sh` from this checkout. It refuses to overwrite an existing installation.

Test the UI without opening a microphone: `python -m quietwatch --demo`.

Click **Start monitoring** to open the selected microphone. Speak at your desired nighttime volume and use **Calibrate** to set a personalised threshold. Controls change warning sensitivity only; they don't change system microphone volume or permissions. Warning tiers begin at the configured limit, +6 dB and +12 dB. The history displays 15 seconds of relative level values, not recorded audio. The compact window requests always-on-top; exclusive fullscreen/Wayland compositors may not grant it.

## What dBFS means
QuietWatch measures digital signal level (dB relative to full scale). It is **not** a calibrated sound-level meter (dB SPL), and can't tell whether someone can hear you through a wall. The number depends on mic distance, gain, noise and processing. Recalibrate when changing devices or settings. A level of 0 dBFS is the maximum digital signal, not zero sound.

Audio is consumed in memory to calculate RMS and peak. No recordings, speech recognition, uploads, network services, telemetry or accounts. Monitoring begins only on explicit Start and stops on Stop or close. Demo mode uses synthetic values.

## Development
```sh
python -m unittest discover -s tests -v
QT_QPA_PLATFORM=offscreen python -m quietwatch --demo --screenshot /tmp/quietwatch.png
```
Linux preview. Windows and macOS support are planned.

## License
GNU GPL v3 or later (see LICENSE).
