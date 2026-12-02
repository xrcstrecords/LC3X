# Launch Control 3 MIDI protocol, as LC3X uses it

Sources:
- Novation's public *Launch Control 3 Programmer's Reference Guide* v1.1.
- MIDI observed on the hardware.

Channels below are 1-based, so "channel 7" is status byte `B6` for a CC.

## Port

The Launch Control 3 has two USB MIDI ports. LC3X uses the **DAW** port only.

## Handshake

LC3X sends this on connect, and whenever the controller leaves DAW mode:

```
9F 0C 7F                 DAW mode on   (9F 0C 00 = off, sent on exit)
B6 1E 02                 layout: DAW Control (1 = DAW Mixer)
B6 45 7F                 encoder row 1 relative
B6 48 7F                 encoder row 2 relative
F0 00 20 29 02 16 04 35 02 F7                  stationary screen: 3 lines
F0 00 20 29 02 16 04 <0D..1C> 62 F7            encoder pop-ups: 3 lines, show on change
```

The layout switch must come **before** the relative switches: a layout switch can put a row back into absolute mode.

## Mode reports

The controller reports its mode as CC 30 on channel 7:

| Value | Mode | LC3X answers |
|---|---|---|
| 1 | DAW Mixer | `B6 1E 02`, then the relative switches |
| 2 | DAW Control | the relative switches |
| 6–9, 18–21 | Custom 1–8 | the whole handshake |

- The SysEx `F0 00 20 29 02 16 02 00 F7` means DAW mode was left; LC3X answers with the whole handshake.
- All of these answers are rate-limited (at most every 0.5 s).
- If an encoder still sends an absolute value (CC 13–28), LC3X sends the relative switches again, also rate-limited.

## Inputs

| Control | Message |
|---|---|
| Encoders, relative | CC 77–92, channel 16. 64 = no change; 65 = +1, 63 = −1, accelerated up to ±8 |
| Encoders, absolute | CC 13–28 (only if relative mode was lost) |
| Buttons 1–8 | CC 37–44, channel 1 |
| Track ◀ / ▶ | CC 103 / 102, channel 1 |
| Page ▲ / ▼ | CC 106 / 107, channel 1 |
| Function | CC 66, channel 1 |
| Logo button | CC 104, channel 1 (127 press, 0 release) |
| Shift | CC 63, channel 7 |

Shift + turn is the firmware's own value preview and sends nothing.

## Outputs

| What | Message |
|---|---|
| Encoder LED (RGB) | `F0 00 20 29 02 16 01 53 <13..28> <r> <g> <b> F7`, 7-bit values |
| Button LED (palette) | CC 37–44 on channel 1, value = palette index |
| Screen text | `F0 00 20 29 02 16 06 <target> <field> <ASCII…> F7` |

- The button LEDs take palette values only. They ignore the RGB SysEx.
- **Palette:** Novation's 128-colour palette. 0 is off, 1 is faint white, 3 is white and 103 is dim white. Indices 4–59 are hues in groups of four shades (light, full, dim, dark), for example red 4–7 and green 20–23.
- **Screen targets:** 0x35 is the stationary screen; 0x0D–0x1C are the encoder pop-ups.
- **Screen fields:** 0, 1 and 2 are lines 1–3. Set bit 0x40 on the field byte of the last field sent, so the screen updates.

## Screen font

- Line 1 is small and left-aligned. Lines 2 and 3 are big, proportional and centred, and their trailing spaces are dropped.
- Text is 7-bit. Besides ASCII 0x20–0x7E, the font has these glyphs:

| Code | Glyph |
|---|---|
| 0x18–0x1F | empty box, filled box, flat, heart and the Novation logo (LC3X uses 0x1B empty box, 0x1C filled box) |
| 0x7F | hatched block |

## Throttling

The controller drops or delays messages when it is flooded, so LC3X:
- sends changes only;
- updates each LED at most every 30 ms and each screen target at most every 50 ms;
- sends at most 40 messages per update;
- sends the encoder being turned first.
