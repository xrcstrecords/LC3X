"""The core's model interface over Live's Python API (Live 12.4+).

Only public Live Object Model calls. Everything is polled by the core's tick,
so no listeners need to be added or removed.
"""


class LiveParam(object):

    def __init__(self, p):
        self._p = p
        self.name = p.name
        self.quantized = bool(p.is_quantized)
        span = p.max - p.min
        if self.quantized:
            items = list(getattr(p, 'value_items', []) or [])
            self.steps = len(items) if items else int(round(span)) + 1
        else:
            self.steps = 0
        self._min = p.min
        self._span = span if span else 1.0

    def norm(self):
        return (self._p.value - self._min) / self._span

    def set_norm(self, x):
        if not self._p.is_enabled:
            return
        v = self._min + max(0.0, min(1.0, x)) * self._span
        if self.quantized:
            v = round(v)
        self._p.value = v

    def display(self):
        try:
            return self._p.str_for_value(self._p.value)
        except Exception:
            return str(self._p)


class LiveModel(object):

    def __init__(self, song, c_instance=None):
        self.song = song
        self._c = c_instance

    def set_highlight(self, track_offset, scene, width, height):
        """The session ring (Live's coloured rectangle)."""
        fn = getattr(self._c, 'set_session_highlight', None)
        if fn is None:
            return
        if track_offset is None:
            fn(-1, -1, -1, -1, False)
        else:
            fn(track_offset, scene, width, height, False)

    # transport
    def is_playing(self):
        return bool(self.song.is_playing)

    def set_playing(self, on):
        if on and not self.song.is_playing:
            self.song.start_playing()
        elif not on and self.song.is_playing:
            self.song.stop_playing()

    # tracks
    def _tracks(self):
        return list(self.song.visible_tracks)

    def _track(self, i):
        t = self._tracks()
        return t[i] if 0 <= i < len(t) else None

    def track_count(self):
        return len(self.song.visible_tracks)

    def track_name(self, i):
        t = self._track(i)
        return t.name if t else ''

    def track_color(self, i):
        t = self._track(i)
        if t is None:
            return None
        c = t.color
        return ((c >> 16) & 0xFF, (c >> 8) & 0xFF, c & 0xFF)

    def volume_param(self, i):
        t = self._track(i)
        return LiveParam(t.mixer_device.volume) if t is not None else None

    def send_param(self, i, k):
        t = self._track(i)
        if t is None:
            return None
        sends = list(t.mixer_device.sends)
        return LiveParam(sends[k]) if 0 <= k < len(sends) else None

    def send_count(self):
        return len(self.song.return_tracks)

    def is_muted(self, i):
        t = self._track(i)
        return bool(t and t.mute)

    def set_muted(self, i, on):
        t = self._track(i)
        if t is not None:
            t.mute = bool(on)

    def is_soloed(self, i):
        t = self._track(i)
        return bool(t and t.solo)

    def set_soloed(self, i, on):
        t = self._track(i)
        if t is not None:
            t.solo = bool(on)

    def can_arm(self, i):
        t = self._track(i)
        return bool(t and t.can_be_armed)

    def is_armed(self, i):
        t = self._track(i)
        return bool(t and t.can_be_armed and t.arm)

    def set_armed(self, i, on):
        t = self._track(i)
        if t is not None and t.can_be_armed:
            t.arm = bool(on)

    def meter(self, i):
        t = self._track(i)
        if t is None or not t.has_audio_output:
            return 0.0
        return float(t.output_meter_level)

    def selected_track(self):
        sel = self.song.view.selected_track
        for i, t in enumerate(self._tracks()):
            if t == sel:
                return i
        return None

    def select_track(self, i):
        t = self._track(i)
        if t is not None:
            self.song.view.selected_track = t

    # devices of the selected track
    def _devices(self):
        return list(self.song.view.selected_track.devices)

    def device_count(self):
        return len(self._devices())

    def _device(self):
        return self.song.view.selected_track.view.selected_device

    def selected_device(self):
        d = self._device()
        for j, x in enumerate(self._devices()):
            if x == d:
                return j
        return None

    def select_device(self, j):
        devs = self._devices()
        if 0 <= j < len(devs):
            self.song.view.select_device(devs[j])

    def device_name(self):
        d = self._device()
        return d.name if d else None

    def device_params(self):
        d = self._device()
        if d is None:
            return []
        raw = list(d.parameters)[1:]                            # skip Device On
        key = (d, len(raw))
        if getattr(self, '_pcache_key', None) != key:
            self._pcache_key = key
            self._pcache = [LiveParam(p) for p in raw]
        return self._pcache

    # scenes and clips
    def scene_count(self):
        return len(self.song.scenes)

    def selected_scene(self):
        sel = self.song.view.selected_scene
        for k, s in enumerate(self.song.scenes):
            if s == sel:
                return k
        return None

    def select_scene(self, k):
        scenes = list(self.song.scenes)
        if 0 <= k < len(scenes):
            self.song.view.selected_scene = scenes[k]

    def scene_name(self, k):
        scenes = list(self.song.scenes)
        return scenes[k].name if 0 <= k < len(scenes) else ''

    def _slot(self, i, k):
        t = self._track(i)
        if t is None:
            return None
        slots = list(t.clip_slots)
        return slots[k] if 0 <= k < len(slots) else None

    def slot_state(self, i, k):
        s = self._slot(i, k)
        if s is None:
            return 'none'
        if not s.has_clip:
            return 'triggered' if s.is_triggered else 'empty'
        c = s.clip
        if c.is_triggered:
            return 'triggered_rec' if s.will_record_on_start else 'triggered'
        if c.is_recording:
            return 'recording'
        if c.is_playing:
            return 'playing'
        return 'stopped'

    def clip_name(self, i, k):
        s = self._slot(i, k)
        return s.clip.name if s is not None and s.has_clip else ''

    def launch_scene(self, k):
        scenes = list(self.song.scenes)
        if 0 <= k < len(scenes):
            scenes[k].fire()

    def stop_slot(self, i, k):
        s = self._slot(i, k)
        if s is not None:
            s.stop()

    def launch(self, i, k):
        s = self._slot(i, k)
        if s is not None:
            s.fire()

