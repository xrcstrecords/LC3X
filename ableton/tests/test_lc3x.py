"""LC3X tests against the fake Live API. Run: python3 -m unittest discover -s ableton/tests"""

import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))           # ableton/
sys.path.insert(0, HERE)

import fake_live as F                                # noqa: E402
from LC3X import protocol as P                       # noqa: E402
from LC3X import core as C                           # noqa: E402
from LC3X.surface import LC3X                        # noqa: E402

with open(os.path.join(HERE, '..', '..', 'fixtures', 'protocol.json')) as fh:
    FIX = json.load(fh)


def hx(s):
    return tuple(int(b, 16) for b in s.split())


class Rig(object):
    """Surface + fake Live with a controllable clock."""

    def __init__(self, ntracks=12):
        self.song = F.Song(ntracks)
        self.c = F.CInstance(self.song)
        F.install_fake_live_module(self.c)
        self.t = 1000.0
        import LC3X.surface as S
        S.time.time = lambda: self.t
        self.s = LC3X(self.c)

    def send(self, name_or_hex):
        msg = FIX['inputs'].get(name_or_hex, name_or_hex)
        self.c.sent = []
        self.s.receive_midi(hx(msg))
        return self.c.sent

    def tick(self, dt=0.1):
        self.t += dt
        self.c.sent = []
        self.s.update_display()
        return self.c.sent

    @property
    def core(self):
        return self.s._core

    def screen(self):
        return [bytes(m[9:-1]).decode() for m in self.core.out.want[('txt', 0x35)]]


class ProtocolTest(unittest.TestCase):

    def test_handshake_matches_fixture(self):
        self.assertEqual(P.handshake(), [hx(m) for m in FIX['handshake']])

    def test_connect_sends_handshake_first(self):
        r = Rig()
        n = len(FIX['handshake'])
        self.assertEqual(r.c.sent[:n], [hx(m) for m in FIX['handshake']])

    def test_disconnect(self):
        r = Rig()
        r.c.sent = []
        r.s.disconnect()
        self.assertEqual(r.c.sent, [hx(m) for m in FIX['disconnect']])

    def test_forwarded_ccs(self):
        r = Rig()
        r.s.build_midi_map(0)
        self.assertIn((15, 77), r.c.forwarded)
        self.assertIn((15, 92), r.c.forwarded)
        self.assertIn((0, 66), r.c.forwarded)
        self.assertIn((6, 30), r.c.forwarded)

    def test_text_message(self):
        self.assertEqual(P.text(0x35, 2, 'Hi', show=True),
                         hx(FIX['outputs']['stationary_text_last_field']))
        self.assertEqual(len(P.clean_text('x' * 40)), P.TEXT_MAX)
        self.assertEqual(P.clean_text(u'éa'), (0x3F, 0x61))

    def test_led_messages(self):
        self.assertEqual(P.encoder_rgb(0, (127, 0, 0)),
                         hx(FIX['outputs']['encoder_1_led_rgb_example']))
        self.assertEqual(P.button_led(0, P.PAL_WHITE), hx(FIX['outputs']['button_1_led_white']))


class ModeRepairTest(unittest.TestCase):

    def test_daw_mixer_report_answered_and_rate_limited(self):
        r = Rig()
        r.t += 1
        out = r.send('mode_daw_mixer')
        self.assertIn(hx(FIX['outputs']['repair_daw_mixer']), out)
        out = r.send('mode_daw_mixer')
        self.assertNotIn(hx(FIX['outputs']['repair_daw_mixer']), out)
        r.t += 0.6
        out = r.send('mode_daw_mixer')
        self.assertIn(hx(FIX['outputs']['repair_daw_mixer']), out)

    def test_custom_mode_and_daw_left_resend_handshake(self):
        for ev in ('mode_custom_1', 'daw_mode_left'):
            r = Rig()
            r.t += 1
            out = r.send(ev)
            self.assertEqual(out[:3], [hx(m) for m in FIX['handshake'][:3]])

    def test_daw_control_report_reasserts_relative(self):
        r = Rig()
        r.t += 1
        self.assertEqual(r.send('B6 1E 02'), [(0xB6, 0x45, 0x7F), (0xB6, 0x48, 0x7F)])
        self.assertEqual(r.send('B6 1E 02'), [])

    def test_handshake_retried_until_lc3_answers(self):
        r = Rig()
        hs = [hx(m) for m in FIX['handshake']]
        self.assertNotEqual(r.tick(0.5)[:len(hs)], hs)
        self.assertEqual(r.tick(2.0)[:len(hs)], hs)
        r.send('B6 1E 02')
        for _ in range(5):
            self.assertNotEqual(r.tick(2.0)[:len(hs)], hs)

    def test_handshake_retry_stops_after_max(self):
        r = Rig()
        hs = [hx(m) for m in FIX['handshake']]
        n = sum(r.tick(2.0)[:len(hs)] == hs for _ in range(40))
        self.assertEqual(n, 15)

    def test_layout_switch_before_relative_rows(self):
        hs = P.handshake()
        self.assertLess(hs.index((0xB6, 0x1E, 0x02)), hs.index((0xB6, 0x45, 0x7F)))


class MixerTest(unittest.TestCase):

    def test_volume_encoder_relative(self):
        r = Rig()
        vol = r.song.visible_tracks[0].mixer_device.volume
        before = vol.value
        r.send('BF 55 41')                  # encoder 9 (bottom 1) +1
        self.assertAlmostEqual(vol.value, before + 1 / C.CONT_RES)

    def test_send_a_encoder_and_popup(self):
        r = Rig()
        out = r.send('encoder_1_plus_1')
        send = r.song.visible_tracks[0].mixer_device.sends[0]
        self.assertGreater(send.value, 0)
        popup = [m for m in out if m[:8] == P.SYSEX_HEAD + (0x06, 0x0D)]
        self.assertTrue(popup)
        self.assertEqual(popup[-1][8] & 0x40, 0x40)     # last field shows

    def test_no_jump_clamps(self):
        r = Rig()
        for _ in range(100):
            r.send('encoder_16_plus_8')
        self.assertEqual(r.song.visible_tracks[7].mixer_device.volume.value, 1.0)

    def test_mute_button_and_led(self):
        r = Rig()
        r.send('button_1_press')
        self.assertTrue(r.song.visible_tracks[0].mute)
        self.assertEqual(r.core.out.want[('led', 37)][0][2], P.PAL_FAINT)
        r.send('button_1_release')
        self.assertTrue(r.song.visible_tracks[0].mute)
        self.assertEqual(r.screen()[1:], ['Mute', 'MUTED'])
        r.t += 0.1
        r.send('button_1_press')
        self.assertEqual(r.screen()[2], 'UNMUTED')

    def test_bank_navigation(self):
        r = Rig(12)
        r.send('track_right')
        self.assertEqual(r.core.track_offset, 8)
        r.send('track_right')
        self.assertEqual(r.core.track_offset, 8)       # 12 tracks: last bank
        r.send('button_1_press')
        self.assertTrue(r.song.visible_tracks[8].mute)
        r.t += 0.1
        r.send('track_left')
        self.assertEqual(r.core.track_offset, 0)

    def test_mixer_overview_and_vu(self):
        r = Rig(4)
        for t, l in zip(r.song.visible_tracks, [0.0, 0.1, 0.7, 1.0]):
            t.output_meter_level = l
        r.t += 2
        r.tick()
        g = lambda t: t.replace('H', P.GLYPH_HATCH).replace('o', P.GLYPH_BOX_EMPTY).replace('!', P.GLYPH_BOX_FULL)
        self.assertEqual(r.screen(), ['MXR SEND A', 'VOLUME / MUTE', g('.o.H.H.!.o.o.o.o.')])

    def test_clip_mark_holds(self):
        r = Rig(1)
        r.song.visible_tracks[0].output_meter_level = 1.0
        r.tick()
        r.song.visible_tracks[0].output_meter_level = 0.0
        r.tick(0.5)
        g = lambda t: t.replace('H', P.GLYPH_HATCH).replace('o', P.GLYPH_BOX_EMPTY).replace('!', P.GLYPH_BOX_FULL)
        self.assertEqual(r.screen()[2], g('.!.o.o.o.o.o.o.o.'))
        r.tick(1.0)
        self.assertEqual(r.screen()[2], g('.o.o.o.o.o.o.o.o.'))

    def test_page_selects_send(self):
        r = Rig()
        r.send('page_down')
        self.assertEqual(r.screen(), ['MXR Top row', 'Send B', '2/2'])
        r.send('encoder_1_plus_1')
        self.assertGreater(r.song.visible_tracks[0].mixer_device.sends[1].value, 0)
        r.tick(C.POPUP_S + 0.1)
        self.assertEqual(r.screen()[0], 'MXR SEND B')
        r.send('page_down')
        self.assertEqual(r.core.send_index, 1)

    def test_volume_popup_whole_db(self):
        self.assertEqual(C.whole_db('-6.02 dB'), '-6 dB')
        self.assertEqual(C.whole_db('-0.4 dB'), '0 dB')
        self.assertEqual(C.whole_db('-inf dB'), '-inf dB')
        self.assertEqual(C.whole_db('C'), 'C')

    def test_absolute_top_row_is_relative_and_recentred(self):
        r = Rig()
        send = r.song.visible_tracks[0].mixer_device.sends[0]
        r.t += 1
        out = r.send('BF 0D 42')                    # 64 + 2
        self.assertEqual(out[:3], [(0xB6, 0x45, 0x7F), (0xB6, 0x48, 0x7F),
                                   (0xBF, 0x0D, 64)])   # relative again, centre
        out = r.send('BF 0D 41')
        self.assertNotIn((0xB6, 0x45, 0x7F), out)   # rate-limited
        self.assertAlmostEqual(send.value, 3 / C.CONT_RES)
        for _ in range(300):                        # no end stop
            r.send('BF 0D 48')
        self.assertEqual(send.value, 1.0)
        r.send('BF 0D 7F')                          # far from centre: capped
        r.send('BF 0D 00')
        self.assertAlmostEqual(send.value, 1.0 - C.ABS_MAX_STEP / C.CONT_RES)

    def test_unknown_midi_logged(self):
        r = Rig()
        r.send('B4 01 02')
        self.assertTrue(any('unknown MIDI B4 01 02' in l for l in r.c.logs))

    def test_session_highlight_follows_bank(self):
        r = Rig(12)
        self.assertEqual(r.c.highlight, (0, 0, 8, 1, False))
        r.send('track_right')
        self.assertEqual(r.c.highlight, (8, 0, 8, 1, False))
        r.s.disconnect()
        self.assertEqual(r.c.highlight, (-1, -1, -1, -1, False))

    def test_mute_button_track_colour_palette(self):
        r = Rig()
        r.song.visible_tracks[0].color = 0x00FF00
        r.tick(1)
        self.assertEqual(r.core.out.want[('led', 37)], ((0xB0, 37, 21),))
        r.send('button_1_press')
        self.assertEqual(r.core.out.want[('led', 37)], ((0xB0, 37, P.PAL_FAINT),))

    def test_logo_cycles_mute_solo_arm(self):
        r = Rig()
        t = r.song.visible_tracks[0]
        r.send('B0 68 7F'); r.send('B0 68 00')
        self.assertEqual(r.core.button_mode, 1)
        self.assertEqual(sum(sc.fired for sc in r.song.scenes), 0)
        r.send('button_1_press')
        self.assertTrue(t.solo)
        self.assertFalse(t.mute)
        self.assertEqual(r.core.out.want[('led', 37)][0][2], P.PAL_BLUE)
        r.t += 0.1
        r.send('B0 68 7F'); r.send('B0 68 00')
        r.send('button_1_press')
        self.assertTrue(t.arm)
        self.assertEqual(r.core.out.want[('led', 37)][0][2], P.PAL_RED)
        r.tick(C.POPUP_S + 0.1)
        self.assertEqual(r.screen()[1], 'VOLUME / ARM')
        r.send('B0 68 7F'); r.send('B0 68 00')
        self.assertEqual(r.core.button_mode, 0)

    def test_palette_matching(self):
        self.assertEqual(P.palette_for((255, 0, 0)), 5)
        self.assertEqual(P.palette_for((0, 0, 255)), 45)
        self.assertEqual(P.palette_for((200, 200, 200)), P.PAL_WHITE)
        self.assertEqual(P.palette_for((200, 200, 200), dim=True), P.PAL_DIM)

    def test_popup_expires_back_to_overview(self):
        r = Rig()
        r.send('button_1_press')
        self.assertEqual(r.screen()[1], 'Mute')
        r.tick(C.POPUP_S + 0.1)
        self.assertNotEqual(r.screen()[1], 'Mute')

    def test_changes_only(self):
        r = Rig()
        r.core._heard = True    # the LC3 has answered: no handshake retries
        r.tick(1)
        self.assertEqual(r.tick(1), [])

    def test_encoder_led_follows_value(self):
        r = Rig()
        r.tick(1)
        led_before = r.core.out.want[('led', 0x15)]
        r.song.visible_tracks[0].mixer_device.volume.value = 0.0
        out = r.tick(1)
        self.assertNotEqual(r.core.out.want[('led', 0x15)], led_before)
        self.assertTrue(any(m[:9] == P.SYSEX_HEAD + (0x01, 0x53, 0x15) for m in out))


class InstrumentTest(unittest.TestCase):

    def rig(self):
        r = Rig()
        r.send('function')
        self.assertEqual(r.core.view, C.INSTRUMENT)
        return r

    def test_params_1_to_16(self):
        r = self.rig()
        dev = r.song.visible_tracks[0].devices[0]
        r.send('encoder_1_plus_1')
        self.assertGreater(dev.parameters[1].value, 0.5)
        r.send('encoder_16_plus_8')
        self.assertGreater(dev.parameters[16].value, 0.5)

    def test_param_bank(self):
        r = self.rig()
        dev = r.song.visible_tracks[0].devices[0]         # 40 params, 3 banks
        r.send('page_down')
        r.send('encoder_1_plus_1')
        self.assertGreater(dev.parameters[17].value, 0.5)
        r.send('page_down')
        r.send('page_down')
        self.assertEqual(r.core.param_bank, 2)
        r.send('encoder_16_plus_8')                       # param 48 does not exist
        r.send('page_up')
        self.assertEqual(r.core.param_bank, 1)

    def test_track_and_device_navigation(self):
        r = self.rig()
        r.send('track_right')
        self.assertIs(r.song.view.selected_track, r.song.visible_tracks[1])
        r.send('shift_down')
        r.send('track_right')
        r.send('shift_up')
        self.assertEqual(r.song.visible_tracks[1].view.selected_device.name, 'Dev B')
        self.assertEqual(r.core.param_bank, 0)

    def test_quantized_param_needs_steps(self):
        r = self.rig()
        dev = r.song.visible_tracks[0].devices[0]
        dev.parameters[1] = F.Param('Mode', 0, 0, 3, True, ['A', 'B', 'C', 'D'])
        r.core.m._pcache_key = None
        r.send('encoder_1_plus_1')
        r.send('encoder_1_plus_1')
        self.assertEqual(dev.parameters[1].value, 0)
        r.send('encoder_1_plus_1')
        self.assertEqual(dev.parameters[1].value, 1)

    def test_overview(self):
        r = self.rig()
        r.tick(C.POPUP_S + 0.1)
        self.assertEqual(r.screen(), ['INS Track 1', 'Dev A', 'B1/3 P1-16'])


class LaunchTest(unittest.TestCase):

    def rig(self):
        r = Rig()
        r.send('function')
        r.send('function')
        self.assertEqual(r.core.view, C.LAUNCH)
        return r

    def test_launch_then_stop(self):
        r = self.rig()
        slot = r.song.visible_tracks[0].clip_slots[0]
        slot.clip = F.Clip('Beat')
        r.send('button_1_press')
        self.assertEqual(slot.fired, 1)
        r.send('button_1_press')                  # now triggered: stop
        self.assertEqual(slot.stopped, 1)
        slot.clip.is_triggered = False
        slot.clip.is_playing = True
        r.send('button_1_press')
        self.assertEqual(slot.stopped, 2)
        slot.clip.is_playing = False
        r.send('button_1_press')
        self.assertEqual(slot.fired, 2)

    def test_shift_button_launches_scene(self):
        r = self.rig()
        r.send('page_down')
        r.send('shift_down')
        r.send('button_1_press')
        self.assertEqual(r.song.scenes[1].fired, 1)

    def test_overview(self):
        r = self.rig()
        tr = r.song.visible_tracks
        tr[1].clip_slots[0].clip = F.Clip('a')
        tr[2].clip_slots[0].clip = F.Clip('b', playing=True)
        r.tick(C.POPUP_S + 0.1)
        g = lambda t: t.replace('H', P.GLYPH_HATCH).replace('o', P.GLYPH_BOX_EMPTY).replace('#', P.GLYPH_BOX_FULL)
        self.assertEqual(r.screen(), ['LNC T1-8', 'S1 Scene 1', g('.o.#.>.o.o.o.o.o.')])

    def test_logo_launches_scene_on_release(self):
        r = self.rig()
        r.send('page_down')
        r.send('B0 68 7F')
        self.assertEqual(r.song.scenes[1].fired, 0)
        r.send('B0 68 00')
        self.assertEqual(r.song.scenes[1].fired, 1)
        self.assertFalse(r.song.is_playing)

    def test_shift_logo_start_stop(self):
        r = self.rig()
        r.send('shift_down')
        r.send('B0 68 7F')
        r.send('B0 68 00')
        self.assertTrue(r.song.is_playing)
        self.assertEqual(r.screen()[1], 'PLAY')
        r.send('B0 68 7F')
        self.assertFalse(r.song.is_playing)
        self.assertEqual(sum(sc.fired for sc in r.song.scenes), 0)

    def test_logo_hold_opens_glyph_test_without_launch(self):
        r = self.rig()
        r.send('B0 68 7F')
        r.tick(C.LOGO_HOLD_S + 0.1)
        self.assertEqual(r.screen()[0], 'Ruler')
        r.send('B0 68 00')
        self.assertEqual(sum(sc.fired for sc in r.song.scenes), 0)
        r.send('B0 68 7F')
        self.assertEqual(r.screen(), ['Codes 18-1F', '8\x18 9\x19 A\x1a B\x1b',
                                      'C\x1c D\x1d E\x1e F\x1f'])
        r.send('B0 68 00')
        for _ in range(len(C.GLYPH_PAGES) - 2):
            r.send('B0 68 7F')
        self.assertEqual(r.screen()[0], 'Codes 78-7F')
        r.send('B0 68 7F')
        self.assertEqual(r.screen()[0], 'LNC T1-8')

    def test_function_cycles_and_shift_goes_back(self):
        r = self.rig()
        r.send('function')
        self.assertEqual(r.core.view, C.MIXER)
        r.send('shift_down')
        r.send('function')
        self.assertEqual(r.core.view, C.LAUNCH)


class ThrottleTest(unittest.TestCase):

    def test_budget_per_flush(self):
        sent = []
        o = C.Out(sent.append)
        for i in range(100):
            o.set(('led', i), [(0xB0, i, 1)])
        o.flush(0.0)
        self.assertEqual(len(sent), C.MAX_MSGS)

    def test_led_interval(self):
        sent = []
        o = C.Out(sent.append)
        o.set(('led', 1), [(0xB0, 1, 1)])
        o.flush(0.0)
        o.set(('led', 1), [(0xB0, 1, 2)])
        o.flush(0.01)
        self.assertEqual(len(sent), 1)
        o.flush(0.05)
        self.assertEqual(len(sent), 2)

    def test_hot_goes_first(self):
        sent = []
        o = C.Out(sent.append)
        for i in range(60):
            o.set(('led', i), [(0xB0, i, 1)])
        o.hot[('led', 59)] = 0.0
        o.flush(0.0)
        self.assertEqual(sent[0], (0xB0, 59, 1))


if __name__ == '__main__':
    unittest.main()
