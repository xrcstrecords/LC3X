"""Live's control-surface entry object for LC3X (raw c_instance API, no framework)."""

import time

from . import protocol as P
from .core import Core
from .live_model import LiveModel


class LC3X(object):

    def __init__(self, c_instance):
        self._c = c_instance
        self._core = Core(LiveModel(c_instance.song(), c_instance), self._send, self._log)
        from . import __version__
        self._log('LC3X %s loaded' % __version__)
        self._safe(self._core.connect, time.time())

    # ---- helpers ----
    def _send(self, msg):
        self._c.send_midi(tuple(msg))

    def _log(self, s):
        self._c.log_message('LC3X: ' + s)

    def _safe(self, fn, *args):
        try:
            fn(*args)
        except Exception as e:      # never let an error kill Live's MIDI thread
            self._log('error: %r' % (e,))

    # ---- called by Live ----
    def disconnect(self):
        self._safe(self._core.disconnect)

    def application(self):
        import Live
        return Live.Application.get_application()

    def song(self):
        return self._c.song()

    def suggest_input_port(self):
        return 'DAW'

    def suggest_output_port(self):
        return 'DAW'

    def can_lock_to_devices(self):
        return False

    def connect_script_instances(self, instances):
        pass

    def request_rebuild_midi_map(self):
        self._c.request_rebuild_midi_map()

    def build_midi_map(self, midi_map_handle):
        import Live
        handle = self._c.handle()
        for ch, cc in P.FORWARD_CCS:
            Live.MidiMap.forward_midi_cc(handle, midi_map_handle, ch, cc)

    def refresh_state(self):
        self._safe(self._core.connect, time.time())

    def port_settings_changed(self):
        self._safe(self._core.connect, time.time())

    def receive_midi(self, midi_bytes):
        self._safe(self._core.midi, midi_bytes, time.time())

    def update_display(self):
        self._safe(self._core.tick, time.time())
