# LC3X user manual

LC3X turns the Novation Launch Control 3 into a three-view controller for Ableton Live 12.4+. This manual explains every control and every screen. For installation, see the [README](../README.md#install).

The diagrams are schematic: they show the groups of controls, not their exact positions on the hardware.

## Contents

1. [Basics](#1-basics)
2. [Mixer view](#2-mixer-view)
3. [Instrument view](#3-instrument-view)
4. [Launch view](#4-launch-view)
5. [Controls in every view](#5-controls-in-every-view)
6. [The screen](#6-the-screen)
7. [LEDs](#7-leds)
8. [Troubleshooting](#8-troubleshooting)

## 1. Basics

- **Views.** LC3X has three views: Mixer, Instrument and Launch.
  - **Function** goes to the next view, and **Shift + Function** to the previous one.
  - The screen shows the new view's name for a moment.
  - The first word of the screen's top line always names the view: `MXR`, `INS` or `LNC`.
- **Relative encoders.** Every encoder sends steps, not positions, so a parameter never jumps when you touch a knob. Turning faster takes bigger steps. All 16 encoders work this way.
- **Feedback.** When you turn an encoder, the screen shows the track or device, the parameter name and its value. After about 1.5 s it goes back to the view's overview.
- **Banks.** The encoders and buttons always work on 8 tracks at a time. In Live, a coloured rectangle in the Session view marks the 8 tracks and the selected scene.

When Live starts, LC3X switches the Launch Control 3 into its DAW mode. When Live quits or the script is turned off, the controller goes back to standalone.

## 2. Mixer view

![Mixer view](images/controller-mixer.svg)

| Control | Action |
|---|---|
| Top encoders 1–8 | The selected send (A by default) of tracks 1–8 of the bank |
| Bottom encoders 1–8 | Volume of tracks 1–8 |
| Buttons 1–8 | Mute, Solo or Arm of tracks 1–8, depending on the button mode |
| Logo | Next button mode: Mute → Solo → Arm → Mute |
| Page ▲ / ▼ | Previous / next send for the top row (A, B, C… up to your number of return tracks) |
| Track ◀ / ▶ | Previous / next bank of 8 tracks |

### Screen

![Mixer screen](images/screen-mixer.svg)

- **Line 1:** the view, and what the top encoders control, for example `MXR SEND A`.
- **Line 2:** what the bottom encoders control and the button mode, for example `VOLUME / MUTE`.
- **Line 3:** the level meters of the 8 tracks, one cell per track:

| Cell | Meaning |
|---|---|
| empty box | no signal |
| hatched block | signal |
| filled box | the track clipped (held for 1 s) |

Volume and send values are shown in whole dB, for example `-6 dB`.

### Button LEDs

| Mode | Lit | Not lit |
|---|---|---|
| Mute | the track's colour, when the track plays | faint grey, when it is muted |
| Solo | blue, when soloed | a dark shade of the track's colour |
| Arm | red, when armed | a dark shade of the track's colour; off if the track cannot be armed |

The track colours are the nearest colours of the controller's palette. They can differ a little from Live's colours.

## 3. Instrument view

![Instrument view](images/controller-instrument.svg)

| Control | Action |
|---|---|
| Top encoders 1–8 | Parameters 1–8 of the current bank of the selected device |
| Bottom encoders 1–8 | Parameters 9–16 of the bank |
| Page ▲ / ▼ | Previous / next parameter bank (bank 1 = parameters 1–16, bank 2 = 17–32, …) |
| Track ◀ / ▶ | Select the previous / next track |
| Shift + Track ◀ / ▶ | Select the previous / next device on the track |
| Logo | Launch the selected scene |

- The parameters follow the device's own order. On an Instrument or Effect Rack, parameters 1–16 are the rack's macros.
- Switching track or device goes back to bank 1.

### Screen

![Instrument screen](images/screen-instrument.svg)

- **Line 1:** the view and the selected track.
- **Line 2:** the selected device.
- **Line 3:** the bank and its parameter range, for example `B1/3 P1-16`.

The encoder LEDs are blue on the top row and orange on the bottom row. They are brighter for higher values, and off where the bank has no parameter.

## 4. Launch view

![Launch view](images/controller-launch.svg)

| Control | Action |
|---|---|
| Buttons 1–8 | Launch the clip of the selected scene on tracks 1–8. Press again while it plays (or is about to start) to stop it. |
| Shift + any button | Launch the selected scene |
| Logo | Launch the selected scene |
| Page ▲ / ▼ | Select the previous / next scene |
| Track ◀ / ▶ | Previous / next bank of 8 tracks |
| Top / bottom encoders | Send and volume, as in Mixer view |

### Screen

![Launch screen](images/screen-launch.svg)

- **Line 1:** the view and the bank, for example `LNC T1-8`.
- **Line 2:** the selected scene's number and name.
- **Line 3:** one cell per track:

| Cell | Clip |
|---|---|
| empty box | no clip |
| filled box | stopped |
| `>` | playing |
| `>` blinking with an empty box | about to start |
| `>` blinking with a filled box | recording |

### Button LEDs

| LED | Clip |
|---|---|
| off | no clip |
| dim white | stopped |
| green | playing |
| red | recording |
| blinking | about to start |

## 5. Controls in every view

| Control | Action |
|---|---|
| Function | Next view (Mixer → Instrument → Launch → Mixer) |
| Shift + Function | Previous view |
| Shift + Logo | Start / stop Live's transport |
| Hold Logo 2 s | Character test (see below). This does not launch anything. |

The logo button acts when you let go of it. That way, holding it can open the character test instead.

**Character test.** This shows how the controller's screen draws text, and is useful for development:
- Page 1 is a ruler, to see how many characters fit on a line.
- The next pages show the font's character codes, each after its last hex digit.
- Each press of the logo shows the next page. The test ends after the last page.

## 6. The screen

The Launch Control 3 shows three lines of text:
- **Line 1** is small and left-aligned.
- **Lines 2 and 3** use a bigger, proportional font and are centred by the controller.

LC3X therefore draws its meter and clip rows from characters of equal width, so the rows stay in place while they change.

Pop-ups after a button or navigation press last about 1.5 s. Encoder pop-ups are drawn by the controller itself.

## 7. LEDs

- **Encoder LEDs** show the colour of the track (Mixer and Launch) or of the row (Instrument). They are brighter for higher values.
- **Button LEDs** show the state of the view: Mute/Solo/Arm, or clip status.
- LC3X sends only changes and limits how often it updates each LED and each screen line, so the controller never gets flooded.

## 8. Troubleshooting

| Problem | Fix |
|---|---|
| Nothing reacts | Use the **DAW** port for both Input and Output (Windows: `LC3 1 MIDI (Port 2)`). Make sure no other Control Surface slot (such as the stock Launch_Control_3, which Live may add by itself) uses it. |
| LC3X is not listed | The folder must be named `LC3X` and sit directly in `Remote Scripts`. Restart Live. |
| The controller shows its own pages | Press Function, or set the Control Surface slot to None and back to LC3X: the script puts the controller back into DAW mode. |
| Something else | Look for lines starting with `LC3X:` in Live's `Log.txt` (paths in the README). |
