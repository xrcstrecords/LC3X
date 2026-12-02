"""LC3X: custom Novation Launch Control 3 surface for Ableton Live 12.4+.

Clean-room: written from Novation's public programmer's reference and from
MIDI observed on the hardware. Contains no code from Ableton's scripts.
"""

__version__ = '1.0.0'


def create_instance(c_instance):
    from .surface import LC3X
    return LC3X(c_instance)
