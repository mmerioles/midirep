from __future__ import annotations

import sys

import pytest

from midirep.midi.devices import MidiError
from midirep.midi.winmm import WinMmBackend, short_message_bytes

on_windows = pytest.mark.skipif(sys.platform != "win32", reason="needs winmm.dll")


def packed(status: int, first: int = 0, second: int = 0) -> int:
    return status | first << 8 | second << 16


def test_a_note_on_is_unpacked_in_order() -> None:
    assert short_message_bytes(packed(0x90, 60, 100)) == bytes([0x90, 60, 100])


def test_a_note_off_on_another_channel_is_unpacked() -> None:
    assert short_message_bytes(packed(0x83, 60, 0)) == bytes([0x83, 60, 0])


def test_messages_with_one_data_byte_keep_only_that_byte() -> None:
    assert short_message_bytes(packed(0xC0, 5, 99)) == bytes([0xC0, 5])
    assert short_message_bytes(packed(0xD2, 40, 99)) == bytes([0xD2, 40])


def test_clock_and_other_system_messages_are_dropped() -> None:
    assert short_message_bytes(packed(0xF8)) == b""
    assert short_message_bytes(packed(0xFE)) == b""


def test_high_bits_windows_may_set_are_ignored() -> None:
    assert short_message_bytes(0xAB000000 | packed(0x90, 60, 100)) == bytes([0x90, 60, 100])


@on_windows
def test_the_backend_loads_winmm_and_lists_devices() -> None:
    backend = WinMmBackend()
    backend.start(lambda _data, _time: None, lambda: None)
    try:
        assert isinstance(backend.device_names(), list)
        with pytest.raises(MidiError):
            backend.connect("a device that does not exist")
    finally:
        backend.stop()


@on_windows
def test_the_windows_callback_delivers_note_bytes() -> None:
    received: list[bytes] = []
    backend = WinMmBackend()
    backend.start(lambda data, _time: received.append(data), lambda: None)
    try:
        # Call it the way Windows does, through the C function pointer.
        backend._callback(None, 0x3C3, 0, packed(0x90, 60, 100), 0)
        backend._callback(None, 0x3C1, 0, 0, 0)
    finally:
        backend.stop()
    assert received == [bytes([0x90, 60, 100])]
