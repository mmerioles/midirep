"""Turn raw MIDI bytes into note events, ignoring every other kind of message."""

from __future__ import annotations

from dataclasses import dataclass, field

_NOTE_OFF = 0x80
_NOTE_ON = 0x90
_PROGRAM_CHANGE = 0xC0
_CHANNEL_PRESSURE = 0xD0
_SYSTEM = 0xF0
_REALTIME = 0xF8


@dataclass(frozen=True)
class NoteEvent:
    note: int
    is_on: bool
    # How hard the key was struck, 1-127. Two events for the same key are the same event
    # to the evaluator whatever their force, so it is left out of comparisons.
    velocity: int = field(default=0, compare=False)


class MidiParser:
    """Stateful because a stream may omit a repeated status byte ("running status")."""

    def __init__(self) -> None:
        self._status: int | None = None
        self._data: list[int] = []

    def feed(self, data: bytes) -> list[NoteEvent]:
        events: list[NoteEvent] = []
        for byte in data:
            if byte >= _REALTIME:
                # Clock and active-sensing bytes may arrive in the middle of another message.
                continue
            if byte >= _SYSTEM:
                self._status = None
                self._data = []
            elif byte >= 0x80:
                self._status = byte
                self._data = []
            elif self._status is not None:
                self._data.append(byte)
                if len(self._data) == _data_length(self._status):
                    event = _note_event(self._status, self._data)
                    if event is not None:
                        events.append(event)
                    self._data = []
        return events


def _data_length(status: int) -> int:
    return 1 if status & 0xF0 in (_PROGRAM_CHANGE, _CHANNEL_PRESSURE) else 2


def _note_event(status: int, data: list[int]) -> NoteEvent | None:
    kind = status & 0xF0
    if kind == _NOTE_ON:
        # Many keyboards send note-on with velocity 0 instead of note-off.
        return NoteEvent(note=data[0], is_on=data[1] > 0, velocity=data[1])
    if kind == _NOTE_OFF:
        return NoteEvent(note=data[0], is_on=False)
    return None
