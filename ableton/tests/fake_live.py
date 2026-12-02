"""A small fake of the Live Object Model and of Live's c_instance, enough
to drive LC3X without Live. Only the calls LC3X makes are modelled."""

import sys
import types


class Param(object):
    def __init__(self, name, value=0.0, lo=0.0, hi=1.0, quantized=False, items=None):
        self.name = name
        self.value = value
        self.min = lo
        self.max = hi
        self.is_quantized = quantized
        self.value_items = items or []
        self.is_enabled = True

    def str_for_value(self, v):
        if self.value_items:
            return self.value_items[int(v)]
        return '%.2f' % v


class Obj(object):
    def __init__(self, **kw):
        self.__dict__.update(kw)


class Clip(object):
    def __init__(self, name, playing=False, recording=False, triggered=False):
        self.name = name
        self.is_playing = playing
        self.is_recording = recording
        self.is_triggered = triggered


class Slot(object):
    def __init__(self, clip=None):
        self.clip = clip
        self.is_triggered = False
        self.will_record_on_start = False
        self.fired = 0
        self.stopped = 0

    @property
    def has_clip(self):
        return self.clip is not None

    def fire(self):
        self.fired += 1
        if self.clip:
            self.clip.is_triggered = True

    def stop(self):
        self.stopped += 1


class Device(object):
    def __init__(self, name, nparams=20):
        self.name = name
        self.parameters = [Param('Device On', 1, 0, 1, True)] + [
            Param('P%d' % (i + 1), 0.5) for i in range(nparams)]


class Track(object):
    def __init__(self, name, color=0xFF0000, scenes=4, devices=None):
        self.name = name
        self.color = color
        self.mute = False
        self.solo = False
        self.arm = False
        self.can_be_armed = True
        self.has_audio_output = True
        self.output_meter_level = 0.0
        self.mixer_device = Obj(volume=Param('Volume', 0.85),
                                sends=[Param('Send A', 0.0), Param('Send B', 0.0)])
        self.clip_slots = [Slot() for _ in range(scenes)]
        self.devices = devices or []
        self.view = Obj(selected_device=self.devices[0] if self.devices else None)
        self.stopped = 0

    def stop_all_clips(self):
        self.stopped += 1


class SongView(object):
    def __init__(self, song):
        self.song = song
        self.selected_track = song.visible_tracks[0]
        self.selected_scene = song.scenes[0]

    def select_device(self, d):
        self.selected_track.view.selected_device = d


class Scene(object):
    def __init__(self, name):
        self.name = name
        self.fired = 0

    def fire(self):
        self.fired += 1


class Song(object):
    def __init__(self, ntracks=12, nscenes=4):
        self.visible_tracks = [
            Track('Track %d' % (i + 1), color=0x204060 + 0x10 * i,
                  scenes=nscenes, devices=[Device('Dev A', 40), Device('Dev B', 10)])
            for i in range(ntracks)]
        self.scenes = [Scene('Scene %d' % (k + 1)) for k in range(nscenes)]
        self.return_tracks = [Obj(name='A'), Obj(name='B')]
        self.view = SongView(self)
        self.is_playing = False

    def start_playing(self):
        self.is_playing = True

    def stop_playing(self):
        self.is_playing = False


class CInstance(object):
    def __init__(self, song):
        self._song = song
        self.sent = []
        self.logs = []
        self.forwarded = []
        self.highlight = None

    def song(self):
        return self._song

    def send_midi(self, msg):
        self.sent.append(tuple(msg))

    def log_message(self, s):
        self.logs.append(s)

    def show_message(self, s):
        pass

    def set_session_highlight(self, x, y, w, h, returns):
        self.highlight = (x, y, w, h, returns)

    def handle(self):
        return 1

    def request_rebuild_midi_map(self):
        pass


def install_fake_live_module(c_instance):
    """Put a fake `Live` module in sys.modules (MidiMap.forward_midi_cc only)."""
    live = types.ModuleType('Live')
    live.MidiMap = Obj(forward_midi_cc=lambda h, m, ch, cc: c_instance.forwarded.append((ch, cc)))
    sys.modules['Live'] = live
    return live
