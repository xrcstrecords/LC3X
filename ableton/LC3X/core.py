"""LC3X behaviour core: views, banking, display, LEDs, throttling.

Host-agnostic. The host feeds MIDI in (`midi`) and calls `tick` about every
100 ms; the core answers through `send(msg)`. All DAW access goes through the
`model` object (see live_model.py for the Live version and tests/fake_live.py
for the test double). Other hosts can reuse it with their own model.

Model interface (indices are absolute visible-track / scene numbers):
    track_count() track_name(i) track_color(i) -> (r, g, b) 0-255 or None
    volume_param(i) send_param(i, k) -> Param or None   send_count()
    is_muted(i) set_muted(i, on) meter(i) -> 0.0-1.0 (1.0 = clip)
    selected_track() -> index or None, select_track(i)
    device_count() selected_device() -> index or None, select_device(j)
    device_name() device_params() -> [Param]   (selected track's device)
    scene_count() selected_scene() select_scene(k) scene_name(k) launch_scene(k)
    slot_state(i, k) -> 'none' | 'empty' | 'stopped' | 'playing' | 'recording'
                        | 'triggered' | 'triggered_rec'
    clip_name(i, k) launch(i, k) stop_slot(i, k)
    set_highlight(track_offset, scene, width, height)   (None: hide)
Param: name, norm() 0-1, display(), quantized, steps, set_norm(x)
"""

import re

from . import protocol as P

MIXER, INSTRUMENT, LAUNCH = 'Mixer', 'Instrument', 'Launch'
VIEWS = (MIXER, INSTRUMENT, LAUNCH)
# The view tag, at the start of the stationary screen's first line. Lines 2
# and 3 are centred by the firmware in a bigger font (about 10-12 characters),
# so they carry no column and are always padded to a fixed width.
MODE_TAG = {MIXER: 'MXR', INSTRUMENT: 'INS', LAUNCH: 'LNC'}

BANK = 8
BUTTON_MODES = ('MUTE', 'SOLO', 'ARM')     # Mixer buttons; the logo cycles them
PARAMS_PER_BANK = 16
CONT_RES = 200.0        # relative steps across a continuous parameter's range
QUANT_STEPS = 3         # relative steps per item of a quantized parameter
POPUP_S = 1.5           # our stationary-screen popups
HOT_S = 0.6             # an encoder turned this recently goes first
LED_S = 0.03            # per-LED minimum interval
TEXT_S = 0.05           # per-display-target minimum interval
FIX_S = 0.5             # DAW-mode repairs at most this often
MAX_MSGS = 40           # messages per flush
BLINK_S = 0.25          # software blink half-period
LOGO_HOLD_S = 2.0       # logo held this long: the glyph test
ABS_CENTRE = 64         # an absolute encoder is kept here, and read as relative
ABS_MAX_STEP = 8        # steps at most per absolute message (as the relative rows)
LOG_UNKNOWN_MAX = 300   # unknown MIDI messages logged per session
RETRY_S = 2.0           # handshake re-sent this often until the LC3 answers
RETRY_MAX = 15          # ... at most this many times (30 s)

# Character VU: two rows of 8, one character per track, top row first.
# Each row is the full width: '|' cells, 8 tracks, 17 characters. The font is
# proportional, so the cells use only box-width glyphs:
# the row is wider and never shifts sideways when a cell changes.
VU_GLYPH = P.GLYPH_HATCH        # signal
VU_CLIP_GLYPH = P.GLYPH_BOX_FULL
VU_EMPTY = P.GLYPH_BOX_EMPTY
CELL_SEP = '.'           # between cells
VU_LOW = 0.05           # signal from here
VU_CLIP = 0.98          # clip from here
VU_CLIP_HOLD_S = 1.0

# Launch view slot marks: box-width glyphs only, like the VU, so the row never shifts. Blinking states alternate between
# their two marks every BLINK_S.
# Playing shows an arrow. The font has no wide arrow found yet, so it
# is ASCII '>', which is narrower than the boxes.
SLOT_PLAY = '>'
SLOT_CHAR = {'none': P.GLYPH_BOX_EMPTY, 'empty': P.GLYPH_BOX_EMPTY,
             'stopped': P.GLYPH_BOX_FULL, 'playing': SLOT_PLAY}
SLOT_BLINK = {'triggered': (SLOT_PLAY, P.GLYPH_BOX_EMPTY),
              'triggered_rec': (SLOT_PLAY, P.GLYPH_BOX_EMPTY),
              'recording': (SLOT_PLAY, P.GLYPH_BOX_FULL)}

ROW_COLOR = ((0, 180, 255), (255, 120, 0))      # Instrument view: top, bottom row
# Glyph test: a ruler page, then 8 codes per page, each shown after its low hex digit.
GLYPH_PAGES = ('ruler', 0x18, 0x10, 0x00, 0x08, 0x78)

_DB = re.compile(r'^\s*(-?\d+(?:\.\d+)?)\s*dB\s*$')


def whole_db(text):
    """'-6.02 dB' -> '-6 dB'; anything else unchanged."""
    m = _DB.match(text or '')
    if not m:
        return text
    v = int(round(float(m.group(1))))
    return '%d dB' % (0 if v == 0 else v)


def send_letter(k):
    return chr(ord('A') + k) if k < 26 else str(k + 1)


def _scale(rgb, level):
    """Scale an RGB (0-255) colour to 7-bit at brightness `level` 0-1."""
    k = (0.12 + 0.88 * max(0.0, min(1.0, level))) / 2.0
    return tuple(int(c * k) for c in rgb)


def _cells(marks):
    """'|a|b|..|h|': the full-width row the firmware cannot re-centre."""
    return CELL_SEP + CELL_SEP.join(marks) + CELL_SEP


def _track_rgb(rgb):
    return rgb if rgb else (200, 200, 200)


class Out(object):
    """Changes-only, throttled output. A key holds one desired payload
    (a list of MIDI messages); it is sent when it differs from what the
    device last got and its interval has passed."""

    def __init__(self, send):
        self._send = send
        self.want = {}
        self.sent = {}
        self.when = {}
        self.hot = {}

    def set(self, key, msgs, force=False):
        msgs = tuple(tuple(m) for m in msgs)
        self.want[key] = msgs
        if force:
            self.sent.pop(key, None)

    def forget(self):
        """The device lost its state (handshake): resend everything."""
        self.sent.clear()

    def flush(self, now):
        budget = MAX_MSGS
        keys = [k for k, v in self.want.items() if self.sent.get(k) != v]
        keys.sort(key=lambda k: 0 if now - self.hot.get(k, -99) < HOT_S else 1)
        for k in keys:
            gap = LED_S if k[0] == 'led' else TEXT_S
            if now - self.when.get(k, -99) < gap:
                continue
            msgs = self.want[k]
            if len(msgs) > budget:
                break
            for m in msgs:
                self._send(m)
            budget -= len(msgs)
            self.sent[k] = msgs
            self.when[k] = now


class Core(object):

    def __init__(self, model, send, log=None):
        self.m = model
        self._raw_send = send
        self.log = log or (lambda s: None)
        self.out = Out(send)
        self.view = MIXER
        self.track_offset = 0
        self.send_index = 0
        self.button_mode = 0        # index into BUTTON_MODES (Mixer view)
        self.param_bank = 0
        self._bank_device = None
        self.shift = False
        self.popup = None           # (lines, until)
        self.glyph_page = None      # glyph test page index, or None
        self._acc = [0] * P.ENC_COUNT
        self._last_fix = -99.0
        self._last_rel = -99.0
        self._shift_logs = 0
        self._logo_down = None          # time the logo went down, None = up
        self._logo_held = False
        self._clip_until = {}       # track -> time the clip mark ends
        self._highlight = None
        self._unknown = 0
        self._heard = False        # any MIDI from the LC3 since start-up
        self._retries = 0
        self._next_retry = 0.0
        self.now = 0.0

    # ---------- lifecycle ----------

    def connect(self, now):
        self.now = now
        for msg in P.handshake():
            self._raw_send(msg)
        self._next_retry = now + RETRY_S
        self.out.forget()
        self.refresh(now)

    def disconnect(self):
        self.m.set_highlight(None, None, 0, 0)
        self._raw_send(P.daw_mode(False))

    def refresh(self, now):
        self.now = now
        self._render()
        self.out.flush(now)

    # ---------- input ----------

    def midi(self, msg, now):
        self.now = now
        if not self._heard:
            self._heard = True
            self.log('LC3 answered')
        ev = P.parse(msg)
        if ev is None:
            if self._unknown < LOG_UNKNOWN_MAX:
                self._unknown += 1
                self.log('unknown MIDI ' + ' '.join('%02X' % b for b in msg))
            return
        kind, a, b = ev
        if kind == 'enc':
            self._encoder(a, b)
        elif kind == 'enc_abs':
            self._encoder_abs(a, b)
        elif kind == 'btn':
            if b:
                self._button(a)
        elif kind == 'nav':
            if a == 'logo':
                self._logo(b)
            elif b:
                self._nav(a)
        elif kind == 'shift':
            if a != self.shift and self._shift_logs < 20:
                self._shift_logs += 1
                self.log('shift ' + ('down' if a else 'up'))
            self.shift = a
        elif kind == 'mode':
            self._mode_report(a)
        elif kind == 'daw_left':
            self._repair(full=True)
        self._render()
        self.out.flush(now)

    def tick(self, now):
        self.now = now
        # Live can create the script before the output port is open (seen on
        # Windows): the first handshake is then lost. Re-send it until the LC3
        # sends anything.
        if (not self._heard and self._retries < RETRY_MAX
                and now >= self._next_retry):
            self._retries += 1
            self.log('no answer from the LC3: handshake re-sent (%d)' % self._retries)
            self.connect(now)
        if self.popup and now >= self.popup[1]:
            self.popup = None
        if (self._logo_down is not None and not self._logo_held
                and now - self._logo_down >= LOGO_HOLD_S):
            self._logo_held = True
            self.glyph_page = None
            self._glyph_test()
        self._render()
        self.out.flush(now)

    def _mode_report(self, value):
        if value == P.MODE_DAW_CONTROL:
            self._reassert_relative()
            return
        if value == P.MODE_DAW_MIXER:
            self._repair(full=False)
        elif value in P.MODES_CUSTOM:
            self._repair(full=True)

    def _reassert_relative(self):
        if self.now - self._last_rel < FIX_S:
            return
        self._last_rel = self.now
        self.log('encoder rows: relative mode re-sent')
        for msg in P.relative_rows():
            self._raw_send(msg)

    def _repair(self, full):
        if self.now - self._last_fix < FIX_S:
            return
        self._last_fix = self.now
        if full:
            self.connect(self.now)
        else:
            self._raw_send((P.CC_CH7, P.CC_MODE, P.MODE_DAW_CONTROL))
            for msg in P.relative_rows():
                self._raw_send(msg)

    # ---------- encoders ----------

    def _encoder_param(self, idx):
        """(param, title) under encoder idx in the current view."""
        if self.view == INSTRUMENT:
            params = self.m.device_params()
            n = self.param_bank * PARAMS_PER_BANK + idx
            p = params[n] if n < len(params) else None
            return p, self.m.device_name() or ''
        track = self.track_offset + (idx % BANK)
        if track >= self.m.track_count():
            return None, ''
        if idx < BANK:
            p = self.m.send_param(track, self.send_index)
        else:
            p = self.m.volume_param(track)
        return p, self.m.track_name(track)

    def _encoder_abs(self, idx, status_value):
        """A row that sends absolute positions has lost its relative mode: ask
        for relative again (rate-limited). Until it takes, the distance from the
        centre is the step and the encoder is put back to the centre at once."""
        status, value = status_value
        self._reassert_relative()
        self._raw_send(P.encoder_position(status, idx, ABS_CENTRE))
        steps = max(-ABS_MAX_STEP, min(ABS_MAX_STEP, value - ABS_CENTRE))
        if steps:
            self._encoder(idx, steps)

    def _encoder(self, idx, steps):
        p, title = self._encoder_param(idx)
        if p is None:
            return
        if p.quantized and p.steps > 1:
            self._acc[idx] += steps
            moves = int(self._acc[idx] / QUANT_STEPS)
            if not moves:
                return
            self._acc[idx] -= moves * QUANT_STEPS
            cur = int(round(p.norm() * (p.steps - 1)))
            new = max(0, min(p.steps - 1, cur + moves))
            p.set_norm(float(new) / (p.steps - 1))
        else:
            p.set_norm(max(0.0, min(1.0, p.norm() + steps / CONT_RES)))
        self._popup_encoder(idx, p)

    def _popup_encoder(self, idx, p):
        _, title = self._encoder_param(idx)
        value = p.display()
        if self.view != INSTRUMENT:
            value = whole_db(value)
        tgt = P.enc_cc(idx)
        key = ('txt', tgt)
        self.out.hot[key] = self.now
        self.out.hot[('led', tgt)] = self.now
        self.out.set(key, self._block(tgt, (title, p.name, value)), force=True)

    # ---------- buttons and navigation ----------

    def _button(self, idx):
        track = self.track_offset + idx
        scene = self.m.selected_scene()
        if self.view == LAUNCH and self.shift:
            if scene is not None:
                self.m.launch_scene(scene)
                self._show(('Scene %d' % (scene + 1), self.m.scene_name(scene), 'LAUNCH'))
            return
        if track >= self.m.track_count():
            return
        name = self.m.track_name(track)
        if self.view == MIXER:
            mode = BUTTON_MODES[self.button_mode]
            if mode == 'MUTE':
                muted = not self.m.is_muted(track)
                self.m.set_muted(track, muted)
                self._show((name, 'Mute', 'MUTED' if muted else 'UNMUTED'))
            elif mode == 'SOLO':
                on = not self.m.is_soloed(track)
                self.m.set_soloed(track, on)
                self._show((name, 'Solo', 'SOLO ON' if on else 'SOLO OFF'))
            elif self.m.can_arm(track):
                on = not self.m.is_armed(track)
                self.m.set_armed(track, on)
                self._show((name, 'Arm', 'ARMED' if on else 'DISARMED'))
            else:
                self._show((name, 'Arm', 'CANNOT ARM'))
        elif self.view == LAUNCH and scene is not None:
            state = self.m.slot_state(track, scene)
            clip = self.m.clip_name(track, scene) or '(no clip)'
            if state in ('playing', 'recording', 'triggered', 'triggered_rec'):
                self.m.stop_slot(track, scene)
                self._show((name, clip, 'STOP'))
            else:
                self.m.launch(track, scene)
                self._show((name, clip, 'LAUNCH'))

    def _nav(self, name):
        if name == 'function':
            step = -1 if self.shift else 1
            self.view = VIEWS[(VIEWS.index(self.view) + step) % len(VIEWS)]
            self.glyph_page = None
            self._show(('LC3X', self.view, ''))
            return
        if name in ('track_left', 'track_right'):
            d = -1 if name == 'track_left' else 1
            if self.view == INSTRUMENT:
                if self.shift:
                    self._step_device(d)
                else:
                    self._step_track(d)
            else:
                self._step_bank(d)
            return
        if name in ('page_up', 'page_down'):
            d = -1 if name == 'page_up' else 1
            if self.view == INSTRUMENT:
                self._step_param_bank(d)
            elif self.view == LAUNCH:
                self._step_scene(d)
            else:
                self._step_send(d)

    def _logo(self, pressed):
        """Logo: launch the selected scene, on release, so a
        hold can open the glyph test instead. Shift + logo: global start/stop.
        While the glyph test shows, each press is its next page."""
        if pressed:
            if self.glyph_page is not None:
                self._glyph_test()
            elif self.shift:
                playing = not self.m.is_playing()
                self.m.set_playing(playing)
                self._show(('Transport', 'PLAY' if playing else 'STOP', ''))
            else:
                self._logo_down = self.now
                self._logo_held = False
            return
        down, self._logo_down = self._logo_down, None
        if down is None or self._logo_held:
            return
        if self.view == MIXER:
            self.button_mode = (self.button_mode + 1) % len(BUTTON_MODES)
            self._show(('Buttons', BUTTON_MODES[self.button_mode], ''))
            return
        scene = self.m.selected_scene()
        if scene is not None:
            self.m.launch_scene(scene)
            self._show(('Scene %d' % (scene + 1), self.m.scene_name(scene), 'LAUNCH'))

    def _glyph_test(self):
        """Hold logo (or Shift + logo): first a ruler (how many characters fit
        on a line), then the font codes 8 per page, each after its low hex
        digit. Each press shows the next page; after the last it ends."""
        if self.glyph_page is None:
            self.glyph_page = 0
        elif self.glyph_page + 1 < len(GLYPH_PAGES):
            self.glyph_page += 1
        else:
            self.glyph_page = None
            self.popup = None
            return
        base = GLYPH_PAGES[self.glyph_page]
        if base == 'ruler':
            lines = ('Ruler', '123456789012345678901', 'ABCDEFGHIJKLMNOPQRSTU')
        else:
            cell = lambda c: '%X%s' % (c & 0xF, chr(c))
            lines = ('Codes %02X-%02X' % (base, base + 7),
                     ' '.join(cell(base + i) for i in range(4)),
                     ' '.join(cell(base + i) for i in range(4, 8)))
        self.popup = (lines, self.now + 3600)

    def _step_bank(self, d):
        n = self.m.track_count()
        last = max(0, ((n - 1) // BANK) * BANK)
        self.track_offset = max(0, min(last, self.track_offset + d * BANK))
        hi = min(n, self.track_offset + BANK)
        self._show((self.view, 'Tracks', '%d-%d' % (self.track_offset + 1, hi)))

    def _step_send(self, d):
        n = self.m.send_count()
        if not n:
            self._show(('Top row', 'No sends', ''))
            return
        self.send_index = max(0, min(n - 1, self.send_index + d))
        self._show(('Top row', 'Send %s' % send_letter(self.send_index),
                    '%d/%d' % (self.send_index + 1, n)))

    def _step_track(self, d):
        n = self.m.track_count()
        if not n:
            return
        cur = self.m.selected_track()
        new = 0 if cur is None else max(0, min(n - 1, cur + d))
        self.m.select_track(new)
        self._show(('Track', self.m.track_name(new), ''))

    def _step_device(self, d):
        n = self.m.device_count()
        if not n:
            return
        cur = self.m.selected_device()
        new = 0 if cur is None else max(0, min(n - 1, cur + d))
        self.m.select_device(new)
        self._show(('Device', self.m.device_name() or '', '%d/%d' % (new + 1, n)))

    def _param_banks(self):
        n = len(self.m.device_params())
        return max(1, (n + PARAMS_PER_BANK - 1) // PARAMS_PER_BANK)

    def _step_param_bank(self, d):
        banks = self._param_banks()
        self.param_bank = max(0, min(banks - 1, self.param_bank + d))
        lo = self.param_bank * PARAMS_PER_BANK + 1
        self._show((self.m.device_name() or 'No device',
                    'Bank %d/%d' % (self.param_bank + 1, banks),
                    'P%d-%d' % (lo, lo + PARAMS_PER_BANK - 1)))

    def _step_scene(self, d):
        n = self.m.scene_count()
        if not n:
            return
        cur = self.m.selected_scene()
        new = 0 if cur is None else max(0, min(n - 1, cur + d))
        self.m.select_scene(new)
        self._show(('Scene %d' % (new + 1), self.m.scene_name(new), ''))

    def _show(self, lines):
        self.glyph_page = None
        self.popup = (lines, self.now + POPUP_S)

    # ---------- rendering ----------

    def _block(self, target, lines):
        return [P.text(target, i, s, show=(i == 2)) for i, s in enumerate(lines)]

    def _render(self):
        n = self.m.track_count()
        if self.track_offset and self.track_offset >= n:
            self.track_offset = max(0, ((n - 1) // BANK) * BANK) if n else 0
        sends = self.m.send_count()
        if self.send_index >= sends:
            self.send_index = max(0, sends - 1)
        dev = (self.m.selected_track(), self.m.selected_device())
        if dev != self._bank_device:
            self._bank_device = dev
            self.param_bank = 0
        self.param_bank = min(self.param_bank, self._param_banks() - 1)
        hl = (self.track_offset, self.m.selected_scene() or 0)
        if hl != self._highlight:
            self._highlight = hl
            self.m.set_highlight(hl[0], hl[1], BANK, 1)
        self._render_encoders()
        self._render_buttons()
        self._render_screen()

    def _render_encoders(self):
        for idx in range(P.ENC_COUNT):
            p, _ = self._encoder_param(idx)
            if p is None:
                rgb = (0, 0, 0)
            elif self.view == INSTRUMENT:
                rgb = _scale(ROW_COLOR[idx // BANK], p.norm())
            else:
                track = self.track_offset + idx % BANK
                rgb = _scale(_track_rgb(self.m.track_color(track)), p.norm())
            self.out.set(('led', P.enc_cc(idx)), [P.encoder_rgb(idx, rgb)])

    def _render_buttons(self):
        n = self.m.track_count()
        blink_on = int(self.now / BLINK_S) % 2 == 0
        scene = self.m.selected_scene()
        for i in range(P.BTN_COUNT):
            track = self.track_offset + i
            msgs = [P.button_led(i, P.PAL_OFF)]
            if track < n and self.view == MIXER:
                msgs = [P.button_led(i, self._mixer_button_palette(track))]
            elif track < n and self.view == LAUNCH and scene is not None:
                msgs = [P.button_led(i, self._slot_palette(
                    self.m.slot_state(track, scene), blink_on))]
            self.out.set(('led', P.btn_cc(i)), msgs)

    def _mixer_button_palette(self, track):
        """Mute: track colour, faint grey when muted. Solo / Arm: blue / red
        when on, the track's darkest shade when off (none if it cannot arm)."""
        rgb = _track_rgb(self.m.track_color(track))
        mode = BUTTON_MODES[self.button_mode]
        if mode == 'MUTE':
            return P.PAL_FAINT if self.m.is_muted(track) else P.palette_for(rgb)
        if mode == 'SOLO':
            return P.PAL_BLUE if self.m.is_soloed(track) else P.palette_for(rgb, dim=True)
        if not self.m.can_arm(track):
            return P.PAL_OFF
        return P.PAL_RED if self.m.is_armed(track) else P.palette_for(rgb, dim=True)

    @staticmethod
    def _slot_palette(state, blink_on):
        if state == 'stopped':
            return P.PAL_DIM
        if state == 'playing':
            return P.PAL_GREEN
        if state == 'recording':
            return P.PAL_RED
        if state == 'triggered':
            return P.PAL_GREEN if blink_on else P.PAL_OFF
        if state == 'triggered_rec':
            return P.PAL_RED if blink_on else P.PAL_OFF
        return P.PAL_OFF

    def _render_screen(self):
        if self.popup:
            lines = self.popup[0]
        elif self.view == MIXER:
            lines = self._mixer_lines()
        elif self.view == INSTRUMENT:
            lines = self._instrument_lines()
        else:
            lines = self._launch_lines()
        if self.glyph_page is None:
            lines = ('%s %s' % (MODE_TAG[self.view], lines[0]),) + tuple(lines[1:])
        self.out.set(('txt', P.TGT_STATIONARY), self._block(P.TGT_STATIONARY, lines))

    def _mixer_lines(self):
        if self.m.send_count():
            top = 'SEND %s' % send_letter(self.send_index)
        else:
            top = 'NO SEND'
        # Line 1: what the top row controls; line 2: the bottom row; line 3: VU.
        return (top, 'VOLUME / %s' % BUTTON_MODES[self.button_mode], self.vu_row())

    def vu_row(self):
        """One full-width row, |x|x|..|x|: empty box = no
        signal, hatch = signal, filled box = clipped (held VU_CLIP_HOLD_S)."""
        n = self.m.track_count()
        cells = []
        for i in range(BANK):
            track = self.track_offset + i
            level = self.m.meter(track) if track < n else 0.0
            if level >= VU_CLIP:
                self._clip_until[track] = self.now + VU_CLIP_HOLD_S
            if self.now < self._clip_until.get(track, 0.0):
                cells.append(VU_CLIP_GLYPH)
            else:
                cells.append(VU_GLYPH if level >= VU_LOW else VU_EMPTY)
        return _cells(cells)

    def _instrument_lines(self):
        t = self.m.selected_track()
        track = self.m.track_name(t) if t is not None else '-'
        dev = self.m.device_name() or 'No device'
        lo = self.param_bank * PARAMS_PER_BANK + 1
        return (track, dev, 'B%d/%d P%d-%d' % (
            self.param_bank + 1, self._param_banks(), lo, lo + PARAMS_PER_BANK - 1))

    def _launch_lines(self):
        n = self.m.track_count()
        scene = self.m.selected_scene()
        hi = min(n, self.track_offset + BANK)
        title = 'T%d-%d' % (self.track_offset + 1, hi) if n else 'No tracks'
        if scene is None:
            return (title, 'No scene', '')
        blink_on = int(self.now / BLINK_S) % 2 == 0
        marks = []
        for i in range(BANK):
            track = self.track_offset + i
            st = self.m.slot_state(track, scene) if track < n else 'none'
            if st in SLOT_BLINK:
                marks.append(SLOT_BLINK[st][0 if blink_on else 1])
            else:
                marks.append(SLOT_CHAR.get(st, '?'))
        name = self.m.scene_name(scene)
        return (title, 'S%d %s' % (scene + 1, name), _cells(marks))
