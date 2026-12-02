#!/usr/bin/env python3
"""Draw the manual's diagrams as SVG into docs/images/.

Controller diagrams are schematic (control groups, not exact positions).
Screen diagrams approximate the LC3's OLED: line 1 small and left-aligned,
lines 2-3 big and centred, box glyphs drawn as boxes.
Run: python3 tools/make_diagrams.py
"""

import os
from xml.sax.saxutils import escape

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'images')

BG, PANEL, KNOB, TXT, DIM, ACC = '#16181c', '#24272d', '#3a3e46', '#e8eaed', '#9aa0a6', '#4fc3f7'
FONT = 'font-family="Helvetica, Arial, sans-serif"'


def text(x, y, s, size=12, fill=TXT, anchor='middle', weight='normal'):
    return ('<text x="%g" y="%g" %s font-size="%g" fill="%s" text-anchor="%s" '
            'font-weight="%s">%s</text>' % (x, y, FONT, size, fill, anchor, weight, escape(s)))


def controller(title, enc_top, enc_bottom, buttons, left, colors=None, note=''):
    """enc_top / enc_bottom / buttons: 8 labels each (or one label for all).
    left: dict of the left-hand controls' labels."""
    W, H = 980, 470
    o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (W, H, W, H),
         '<rect width="100%" height="100%" fill="{}"/>'.format(BG),
         '<rect x="10" y="40" width="960" height="380" rx="14" fill="%s"/>' % PANEL,
         text(20, 28, title, 18, TXT, 'start', 'bold')]
    # left column: screen, Page, Track, Shift / Function / logo
    o.append('<rect x="30" y="60" width="200" height="90" rx="6" fill="#000" stroke="#555"/>')
    o.append(text(130, 110, left.get('screen', 'Screen'), 12, ACC))

    def key(x, y, w, label, func):
        o.append('<rect x="%g" y="%g" width="%g" height="34" rx="5" fill="%s"/>' % (x, y, w, KNOB))
        o.append(text(x + w / 2, y + 22, label, 12, TXT))
        if func:
            o.append(text(x + w / 2, y + 52, func, 11, ACC))
    key(30, 170, 95, 'Page ^', left.get('page_up', ''))
    key(135, 170, 95, 'Page v', left.get('page_down', ''))
    key(30, 250, 95, 'Track <', left.get('track_left', ''))
    key(135, 250, 95, 'Track >', left.get('track_right', ''))
    key(30, 330, 60, 'Shift', '')
    key(100, 330, 60, 'Func', '')
    key(170, 330, 60, 'Logo', '')
    o.append(text(130, 405, left.get('bottom', ''), 11, ACC))

    def labels(v):
        return v if isinstance(v, (list, tuple)) else [v] * 8
    x0, dx = 300, 85
    for row, (y, labs) in enumerate(((95, labels(enc_top)), (215, labels(enc_bottom)))):
        for i in range(8):
            cx = x0 + i * dx
            ring = (colors or {}).get(('enc', row, i), '#5f6b7a')
            o.append('<circle cx="%g" cy="%g" r="26" fill="%s" stroke="%s" stroke-width="4"/>' % (cx, y, KNOB, ring))
            o.append(text(cx, y + 48, labs[i], 11, ACC))
    for i, lab in enumerate(labels(buttons)):
        cx = x0 + i * dx
        fill = (colors or {}).get(('btn', i), KNOB)
        o.append('<rect x="%g" y="320" width="60" height="30" rx="5" fill="%s"/>' % (cx - 30, fill))
        o.append(text(cx, 372, lab, 11, ACC))
    for i in range(8):
        o.append(text(x0 + i * dx, 60, str(i + 1), 11, DIM))
    if note:
        o.append(text(20, 455, note, 12, DIM, 'start'))
    o.append('</svg>')
    return '\n'.join(o)


# Box glyphs in screen lines: write them as these placeholders.
EMPTY, FULL, HATCH = '\x01', '\x02', '\x03'
GLYPH = {EMPTY: 'empty', FULL: 'full', HATCH: 'hatch'}


def g(s):
    """Screen-line shorthand: o = empty box, # = filled box, % = hatch."""
    return s.replace('o', EMPTY).replace('#', FULL).replace('%', HATCH)


def screen(title, line1, line2, line3, caption=''):
    """line2 / line3 may hold box glyphs (see g())."""
    W, H = 420, 250
    o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (W, H, W, H),
         '<defs><pattern id="hatch" width="4" height="4" patternUnits="userSpaceOnUse">'
         '<rect width="2" height="2" fill="%s"/><rect x="2" y="2" width="2" height="2" fill="%s"/>'
         '</pattern></defs>' % (ACC, ACC),
         '<rect width="100%" height="100%" fill="{}"/>'.format(BG),
         text(14, 24, title, 15, TXT, 'start', 'bold'),
         '<rect x="14" y="38" width="392" height="180" rx="10" fill="#000" stroke="#444" stroke-width="3"/>',
         text(30, 80, line1, 22, ACC, 'start', 'bold')]

    def big(y, line):
        # Runs of ordinary text are one <text>; box glyphs are drawn boxes.
        runs, cur = [], ''
        for c in line:
            if c in GLYPH:
                if cur:
                    runs.append(cur)
                    cur = ''
                runs.append(c)
            else:
                cur += c
        if cur:
            runs.append(cur)

        def w(r):
            if r in GLYPH:
                return 20
            return sum(8 if c in '.|!' else 15 for c in r)
        x = 210 - sum(w(r) for r in runs) / 2.0
        for r in runs:
            if r in GLYPH:
                kind = GLYPH[r]
                box = 'x="%g" y="%g" width="16" height="26"' % (x + 2, y - 24)
                if kind == 'empty':
                    o.append('<rect %s fill="none" stroke="%s" stroke-width="3"/>' % (box, ACC))
                elif kind == 'full':
                    o.append('<rect %s fill="%s"/>' % (box, ACC))
                else:
                    o.append('<rect %s fill="url(#hatch)"/>' % box)
            else:
                o.append(text(x, y, r, 26, ACC, 'start', 'bold'))
            x += w(r)
    big(140, line2)
    big(195, line3)
    if caption:
        o.append(text(14, 240, caption, 12, DIM, 'start'))
    o.append('</svg>')
    return '\n'.join(o)


def main():
    os.makedirs(OUT, exist_ok=True)
    files = {
        'controller-mixer.svg': controller(
            'Mixer view', 'Send A-X', 'Volume', 'M / S / A',
            {'screen': 'SEND x / VOLUME / meters', 'page_up': 'previous send', 'page_down': 'next send',
             'track_left': 'tracks 1-8 back', 'track_right': 'next 8 tracks',
             'bottom': 'Logo: Mute > Solo > Arm   Shift+Logo: play/stop'},
            note='Function: next view   Shift + Function: previous view   Hold Logo 2 s: glyph test'),
        'controller-instrument.svg': controller(
            'Instrument view', ['P%d' % i for i in range(1, 9)], ['P%d' % i for i in range(9, 17)], '-',
            {'screen': 'track / device / bank', 'page_up': 'previous bank', 'page_down': 'next bank',
             'track_left': 'previous track', 'track_right': 'next track',
             'bottom': 'Shift+Track: device   Logo: launch scene'},
            note='Parameters of the selected device, 16 per bank (bank 1 = parameters 1-16, bank 2 = 17-32, ...)'),
        'controller-launch.svg': controller(
            'Launch view', 'Send A-X', 'Volume', ['Clip %d' % i for i in range(1, 9)],
            {'screen': 'tracks / scene / clips', 'page_up': 'previous scene', 'page_down': 'next scene',
             'track_left': 'tracks 1-8 back', 'track_right': 'next 8 tracks',
             'bottom': 'Shift+button / Logo: launch scene'},
            colors={('btn', 0): '#2e7d32', ('btn', 1): '#2e7d32', ('btn', 2): '#555a62', ('btn', 4): '#c62828'},
            note='Button: launch the clip, press again to stop it. LEDs: off empty, dim stopped, green playing, red recording, blinking triggered'),
        'screen-mixer.svg': screen('Mixer screen', 'MXR SEND A', 'VOLUME / MUTE', g('.%.%.#.o.o.o.o.o.'),
                                   'Meters: tracks 1-2 signal, 3 clipped, 4-8 silent'),
        'screen-instrument.svg': screen('Instrument screen', 'INS Bass', 'Operator', 'B1/3 P1-16',
                                        'Selected track, device and parameter bank'),
        'screen-launch.svg': screen('Launch screen', 'LNC T1-8', 'S2 Verse', g('.>.>.#.o.#.o.o.o.'),
                                    'Clips: 1-2 playing, 3 and 5 stopped, others empty'),
    }
    for name, svg in files.items():
        with open(os.path.join(OUT, name), 'w') as fh:
            fh.write(svg + '\n')
        print(name)


if __name__ == '__main__':
    main()
