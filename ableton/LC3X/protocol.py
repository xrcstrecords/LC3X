"""Launch Control 3 wire protocol for LC3X (see spec/protocol.md).

Written from Novation's public Launch Control 3 programmer's reference v1.1
and MIDI observed on the hardware. Pure Python, no Live imports, so the same
tables can be ported to other hosts.
"""

# MIDI status bytes. Channels are 1-based in the docs, 0-based on the wire.
CC_CH1 = 0xB0
CC_CH7 = 0xB6
CC_CH16 = 0xBF
NOTE_CH16 = 0x9F

SYSEX_HEAD = (0xF0, 0x00, 0x20, 0x29, 0x02, 0x16)

# Inputs
ENC_REL_FIRST = 77          # CC 77-92, channel 16, 64 = no change
ENC_COUNT = 16
ENC_ABS_FIRST = 13          # CC 13-28: LED and popup address of each encoder
BTN_FIRST = 37              # CC 37-44, channel 1
BTN_COUNT = 8
CC_TRACK_RIGHT = 102
CC_TRACK_LEFT = 103
CC_LOGO = 104
CC_PAGE_UP = 106
CC_PAGE_DOWN = 107
CC_FUNCTION = 66
CC_SHIFT = 63               # channel 7
CC_MODE = 30                # channel 7, the LC3 reports its mode here

MODE_DAW_MIXER = 1
MODE_DAW_CONTROL = 2
MODES_CUSTOM = (6, 7, 8, 9, 18, 19, 20, 21)

# Display
TGT_STATIONARY = 0x35
CFG_STATIONARY = 0x02       # three lines: title, name, value
CFG_ENCODER = 0x62          # three lines, pop up on change and on touch
FIELD_SHOW = 0x40           # set on the last field sent, so the screen updates
TEXT_MAX = 18               # characters per line sent (the big font fits about 15-18)

# Button palette (only these three are confirmed on hardware)
PAL_OFF = 0
PAL_WHITE = 3
PAL_DIM = 103
PAL_FAINT = 1             # the faintest white: a muted track
# Novation's usual 128-entry palette. UNCONFIRMED on the LC3: check on hardware.
PAL_GREEN = 21
PAL_BLUE = 45              # UNCONFIRMED on the LC3
PAL_RED = 5
PAL_AMBER = 9


def enc_cc(index):
    """Absolute CC (LED and popup address) of encoder 0-15."""
    return ENC_ABS_FIRST + index


def btn_cc(index):
    return BTN_FIRST + index


def daw_mode(on):
    return (NOTE_CH16, 0x0C, 0x7F if on else 0x00)


def display_config(target, cfg):
    return SYSEX_HEAD + (0x04, target, cfg, 0xF7)


def relative_rows():
    """Both encoder rows relative. Sent AFTER the layout switch: a layout
    switch can put a row back to absolute (seen on the top row, 2026-12-02)."""
    return [(CC_CH7, 0x45, 0x7F), (CC_CH7, 0x48, 0x7F)]


def handshake():
    """Everything sent on connect and whenever the LC3 leaves DAW Control."""
    msgs = [
        daw_mode(True),
        (CC_CH7, CC_MODE, MODE_DAW_CONTROL),
    ] + relative_rows() + [
        display_config(TGT_STATIONARY, CFG_STATIONARY),
    ]
    for i in range(ENC_COUNT):
        msgs.append(display_config(enc_cc(i), CFG_ENCODER))
    return msgs


# The LC3 font's special glyphs (glyph test 2026-12-02). Codes 0x18-0x1F show
# empty box, filled box, flat, heart and the Novation logo; the exact codes
# below are the best reading of a centred line: CONFIRM with the labelled test.
GLYPH_BOX_EMPTY = chr(0x1B)
GLYPH_BOX_FULL = chr(0x1C)
GLYPH_FLAT = chr(0x1D)
GLYPH_HEART = chr(0x1E)
GLYPH_LOGO = chr(0x1F)
GLYPH_HATCH = chr(0x7F)       # confirmed: a hatched block

# Characters LC3X may be given that are not in the LC3 font, and what to send.
GLYPHS = {
    u'\u25a0': GLYPH_BOX_FULL,   # filled square
    u'\u25a1': GLYPH_BOX_EMPTY,  # empty square
}


def clean_text(text):
    """ASCII 0x20-0x7E only, cut to TEXT_MAX. Characters below 0x20 and 0x7F
    pass through too: they are probed as the LC3's special glyphs."""
    out = []
    for ch in text if isinstance(text, str) else str(text):
        o = ord(GLYPHS.get(ch, ch))
        out.append(o if o <= 0x7F else 0x3F)
        if len(out) >= TEXT_MAX:
            break
    return tuple(out)


def text(target, field, value, show=False):
    f = field | (FIELD_SHOW if show else 0)
    return SYSEX_HEAD + (0x06, target, f) + clean_text(value) + (0xF7,)


def encoder_rgb(index, rgb):
    r, g, b = (max(0, min(127, int(c))) for c in rgb)
    return SYSEX_HEAD + (0x01, 0x53, enc_cc(index), r, g, b, 0xF7)


def button_led(index, palette):
    return (CC_CH1, btn_cc(index), palette)


def encoder_position(status, index, value):
    """Set an absolute encoder's position, on the channel it sends on."""
    return (status, enc_cc(index), max(0, min(127, int(value))))


# Novation's 128-colour palette, as far as the button LEDs need it: 4-63 are
# 15 hues of 4 shades (light, full, dim, darker). Hue centres in degrees, by
# the index of the full shade. Matched on hardware: 21 green (2026-12-02).
PALETTE_HUES = ((5, 0), (9, 25), (13, 55), (17, 80), (21, 115), (25, 135),
                (29, 150), (33, 165), (37, 185), (41, 205), (45, 230),
                (49, 260), (53, 290), (57, 325))


def palette_for(rgb, dim=False):
    """Nearest palette index for an RGB (0-255) colour, full or dim shade."""
    import colorsys
    r, g, b = (c / 255.0 for c in rgb)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if s < 0.2 or v < 0.1:
        return PAL_DIM if dim else PAL_WHITE
    deg = h * 360.0
    best = min(PALETTE_HUES,
               key=lambda e: min(abs(deg - e[1]), 360 - abs(deg - e[1])))[0]
    return best + 2 if dim else best


def relative_delta(value):
    """Signed steps from a relative encoder value (64 = still)."""
    return value - 64


# Parsed input events: (kind, a, b)
#   ('enc', index, steps)       encoder turned
#   ('btn', index, pressed)
#   ('nav', name, pressed)      name in track_left/right, page_up/down, function, logo
#   ('shift', pressed, None)
#   ('mode', value, None)       hardware mode report
#   ('daw_left', None, None)    SysEx: the LC3 left DAW mode
_NAV = {
    CC_TRACK_LEFT: 'track_left',
    CC_TRACK_RIGHT: 'track_right',
    CC_PAGE_UP: 'page_up',
    CC_PAGE_DOWN: 'page_down',
    CC_FUNCTION: 'function',
    CC_LOGO: 'logo',
}


def parse(msg):
    """Turn one incoming MIDI message into an event tuple, or None."""
    if not msg:
        return None
    msg = tuple(msg)
    st = msg[0]
    if st == 0xF0:
        if msg[:7] == SYSEX_HEAD + (0x02,) and len(msg) >= 9 and msg[7] == 0:
            return ('daw_left', None, None)
        return None
    if len(msg) < 3:
        return None
    num, val = msg[1], msg[2]
    if st == CC_CH16 and ENC_REL_FIRST <= num < ENC_REL_FIRST + ENC_COUNT:
        d = relative_delta(val)
        return ('enc', num - ENC_REL_FIRST, d) if d else None
    # Fallback: an encoder row that stayed absolute (CC 13-28, channel 1 or 16).
    if st in (CC_CH1, CC_CH16) and ENC_ABS_FIRST <= num < ENC_ABS_FIRST + ENC_COUNT:
        return ('enc_abs', num - ENC_ABS_FIRST, (st, val))
    if st == CC_CH1:
        if BTN_FIRST <= num < BTN_FIRST + BTN_COUNT:
            return ('btn', num - BTN_FIRST, val > 0)
        if num in _NAV:
            return ('nav', _NAV[num], val > 0)
        return None
    if st == CC_CH7:
        if num == CC_SHIFT:
            return ('shift', val > 0, None)
        if num == CC_MODE:
            return ('mode', val, None)
    return None


# What the host routes to the script: (0-based channel, cc). Every CC on the
# channels the LC3 uses, so unknown input can be logged while the map is learned.
FORWARD_CCS = [(ch, cc) for ch in (0, 6, 14, 15) for cc in range(128)]
