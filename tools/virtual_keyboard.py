"""A MIDI keyboard that exists only in software, for trying the add-on without hardware.

macOS only. Run it, start Anki, and type note names:

    uv run python tools/virtual_keyboard.py
    > C4            press and release middle C
    > C4 E4 G4      press the three keys together, then release them
    > +C4           press and hold
    > -C4           release
"""

from __future__ import annotations

import ctypes
import struct
import sys
import time
from ctypes import c_uint32, c_void_p
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from midirep.midi.coremidi import check, create_string, load_libraries  # noqa: E402
from midirep.pitch import PitchError, parse_pitch  # noqa: E402

NOTE_ON = 0x90
NOTE_OFF = 0x80
DEFAULT_NAME = "midirep virtual keyboard"


class VirtualKeyboard:
    """A CoreMIDI source that other programs see as a connected MIDI device."""

    def __init__(self, name: str = DEFAULT_NAME) -> None:
        self._midi, self._foundation = load_libraries()
        self._midi.MIDIClientCreate.argtypes = [
            c_void_p,
            c_void_p,
            c_void_p,
            ctypes.POINTER(c_uint32),
        ]
        self._midi.MIDISourceCreate.argtypes = [c_uint32, c_void_p, ctypes.POINTER(c_uint32)]
        self._midi.MIDIReceived.argtypes = [c_uint32, c_void_p]
        self._midi.MIDIEndpointDispose.argtypes = [c_uint32]
        self._client = c_uint32(0)
        self._source = c_uint32(0)
        label = create_string(self._foundation, name)
        try:
            check(
                self._midi.MIDIClientCreate(label, None, None, ctypes.byref(self._client)),
                "create a client",
            )
            check(
                self._midi.MIDISourceCreate(self._client, label, ctypes.byref(self._source)),
                "create a virtual source",
            )
        finally:
            self._foundation.CFRelease(label)

    def send(self, message: bytes) -> None:
        # A MIDIPacketList holding one packet: count, timestamp (0 = now), length, bytes.
        packet_list = struct.pack("<IQH", 1, 0, len(message)) + message
        buffer = ctypes.create_string_buffer(packet_list, len(packet_list) + 4)
        check(self._midi.MIDIReceived(self._source, buffer), "send")

    def press(self, *notes: int) -> None:
        for note in notes:
            self.send(bytes([NOTE_ON, note, 90]))

    def release(self, *notes: int) -> None:
        for note in notes:
            self.send(bytes([NOTE_OFF, note, 0]))

    def close(self) -> None:
        if self._source.value:
            self._midi.MIDIEndpointDispose(self._source)
            self._source = c_uint32(0)
        if self._client.value:
            self._midi.MIDIClientDispose(self._client)
            self._client = c_uint32(0)


def main() -> None:
    keyboard = VirtualKeyboard()
    print(f"'{DEFAULT_NAME}' is connected. Type notes such as C4 or C4 E4 G4. Ctrl-D quits.")
    try:
        for line in sys.stdin:
            try:
                play(keyboard, line.split())
            except PitchError as error:
                print(error)
    finally:
        keyboard.close()


def play(keyboard: VirtualKeyboard, words: list[str]) -> None:
    tapped = []
    for word in words:
        if word.startswith("+"):
            keyboard.press(parse_pitch(word[1:]).midi)
        elif word.startswith("-"):
            keyboard.release(parse_pitch(word[1:]).midi)
        else:
            tapped.append(parse_pitch(word).midi)
    keyboard.press(*tapped)
    time.sleep(0.2)
    keyboard.release(*tapped)


if __name__ == "__main__":
    main()
