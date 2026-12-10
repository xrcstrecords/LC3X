# LC3X: Custom Ableton Remote Script for Novation Launch Control 3

LC3X is a custom Ableton Live 12 control surface for the **Novation Launch Control 3**. It has three views:

- **Mixer:** sends, volume, Mute/Solo/Arm, and character VU meters on the OLED.
- **Instrument:** 16 device parameters, with bank, track and device navigation.
- **Launch:** clip and scene launching, with clip status on the LEDs and the OLED.

Every knob works in relative mode, so values never jump. The OLED shows what each knob controls, and its value while you turn it.

![Mixer view](docs/images/controller-mixer.svg)

| Mixer screen | Launch screen |
|---|---|
| ![Mixer screen](docs/images/screen-mixer.svg) | ![Launch screen](docs/images/screen-launch.svg) |

## Requirements

- Ableton Live 12.4 or later (Suite, Standard or Intro), on macOS or Windows.
- A Novation Launch Control 3, connected over USB.

## Install

### From the package (recommended)

1. Download `LC3X-<version>.zip` from the [Releases](../../releases) page and unzip it.
2. Quit Live.
3. Run the installer for your system:
   - **macOS:** double-click `install-macos.command`. If macOS blocks it, right-click it, choose **Open**, then confirm.
   - **Windows:** double-click `install-windows.bat`.
4. Start Live and open **Settings → Link, Tempo & MIDI** (on Windows: **Options → Preferences → Link, Tempo & MIDI**).
5. In a free Control Surface slot:
   - choose **LC3X**;
   - set **Input** and **Output** to the Launch Control 3 **DAW** port, not the plain MIDI port. On macOS it is named `LC3 DAW`; on Windows it is the second port, `LC3 1 MIDI (Port 2)`, not `LC3 1 MIDI`.
6. If another slot uses the stock **Launch_Control_3** surface (Live may add it by itself when it detects the controller), set that slot to **None**. Only one script can use the DAW port. Once LC3X holds the DAW port, Live no longer adds the stock script at start-up.

### By hand

Copy the `LC3X` folder (in the package, or `ableton/LC3X` in this repository) into Live's User Library:

- macOS: `~/Music/Ableton/User Library/Remote Scripts/LC3X`
- Windows: `%USERPROFILE%\Documents\Ableton\User Library\Remote Scripts\LC3X`

Then follow steps 4–6 above. If you moved your User Library, use the folder that Live's **Settings → Library** shows.

### From a git clone (macOS, for development)

```bash
git clone https://github.com/xrcstrecords/LC3X.git
cd LC3X
./install.sh            # pulls the latest version, then installs it
./install.sh --link     # or: link Live to the clone instead of copying it
```

Restart Live after each update, or set the Control Surface slot to **None** and back to **LC3X**.

## Manual

The full manual, with diagrams of every view, is in **[docs/MANUAL.md](docs/MANUAL.md)**.

## Quick reference

| Control | Mixer | Instrument | Launch |
|---|---|---|---|
| Top encoders | Send A–X | Parameters 1–8 | Send A–X |
| Bottom encoders | Volume | Parameters 9–16 | Volume |
| Buttons 1–8 | Mute / Solo / Arm | – | Launch / stop clip |
| Page ▲▼ | Previous / next send | Previous / next bank | Previous / next scene |
| Track ◀▶ | Bank of 8 tracks | Previous / next track | Bank of 8 tracks |
| Shift + Track ◀▶ | – | Previous / next device | – |
| Shift + button | – | – | Launch scene |
| Logo | Cycle Mute → Solo → Arm | Launch scene | Launch scene |
| Shift + Logo | Play / stop | Play / stop | Play / stop |
| Function | Next view | Next view | Next view |
| Shift + Function | Previous view | Previous view | Previous view |

## Troubleshooting

- **Nothing happens:** the Input and Output must be the **DAW** port of the Launch Control 3. Also check that no other Control Surface slot uses that port.
- **LC3X is not in the list:** check that the folder is named `LC3X` and contains `__init__.py`, then restart Live.
- **Errors:** LC3X writes lines starting with `LC3X:` to Live's `Log.txt`:
  - macOS: `~/Library/Preferences/Ableton/Live <version>/Log.txt`
  - Windows: `%APPDATA%\Ableton\Live <version>\Preferences\Log.txt`

## Development

- `ableton/LC3X/`: the script.
  - `protocol.py` is the controller's MIDI protocol.
  - `core.py` holds the behaviour, independent of Live.
  - `live_model.py` connects the core to Live.
  - `surface.py` is Live's entry point.
- `ableton/tests/`: tests against a fake Live API. Run them with `python3 -m unittest discover -s ableton/tests`.
- `docs/PROTOCOL.md`: the Launch Control 3 MIDI protocol as LC3X uses it.
- `tools/build_package.sh` builds the release zip. `tools/make_diagrams.py` draws the diagrams.

## Clean-room and trademarks

LC3X was written from Novation's public *Launch Control 3 Programmer's Reference Guide* and from MIDI observed on the hardware. It contains no code from Ableton's or Novation's scripts.

LC3X is an independent project. It is not affiliated with or endorsed by Novation, Focusrite or Ableton. Novation and Launch Control are trademarks of Focusrite Audio Engineering Ltd. Ableton and Live are trademarks of Ableton AG.

## License

[MIT](LICENSE)
