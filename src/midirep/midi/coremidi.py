"""macOS MIDI input through the CoreMIDI framework, called with ctypes.

ctypes keeps the add-on free of compiled dependencies, which Anki add-ons cannot
install for their users.
"""

from __future__ import annotations

import ctypes
import platform
import time
from collections.abc import Callable
from ctypes import c_char_p, c_int32, c_long, c_uint32, c_ulong, c_void_p

from .devices import MidiError

_UTF8 = 0x08000100
_SETUP_CHANGED = 1
_PACKET_LIST_HEADER = 4
_PACKET_HEADER = 10
# Apple packs MIDIPacket to 4 bytes on ARM and leaves it unaligned on Intel.
_PACKET_ALIGNMENT = 4 if platform.machine() == "arm64" else 1

_NotifyProc = ctypes.CFUNCTYPE(None, c_void_p, c_void_p)
_ReadProc = ctypes.CFUNCTYPE(None, c_void_p, c_void_p, c_void_p)


def load_libraries() -> tuple[ctypes.CDLL, ctypes.CDLL]:
    """Load CoreMIDI and CoreFoundation with the argument types this module relies on."""
    midi = ctypes.CDLL("/System/Library/Frameworks/CoreMIDI.framework/CoreMIDI")
    foundation = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")

    foundation.CFStringCreateWithCString.restype = c_void_p
    foundation.CFStringCreateWithCString.argtypes = [c_void_p, c_char_p, c_uint32]
    foundation.CFStringGetCString.restype = ctypes.c_bool
    foundation.CFStringGetCString.argtypes = [c_void_p, c_char_p, c_long, c_uint32]
    foundation.CFRelease.restype = None
    foundation.CFRelease.argtypes = [c_void_p]

    status = c_int32
    reference = c_uint32
    out_reference = ctypes.POINTER(c_uint32)
    signatures: dict[str, tuple[type, list[type]]] = {
        "MIDIClientCreate": (status, [c_void_p, _NotifyProc, c_void_p, out_reference]),
        "MIDIClientDispose": (status, [reference]),
        "MIDIInputPortCreate": (status, [reference, c_void_p, _ReadProc, c_void_p, out_reference]),
        "MIDIPortConnectSource": (status, [reference, reference, c_void_p]),
        "MIDIPortDisconnectSource": (status, [reference, reference]),
        "MIDIGetNumberOfSources": (c_ulong, []),
        "MIDIGetSource": (reference, [c_ulong]),
        "MIDIObjectGetStringProperty": (
            status,
            [reference, c_void_p, ctypes.POINTER(c_void_p)],
        ),
    }
    for name, (result_type, argument_types) in signatures.items():
        function = getattr(midi, name)
        function.restype = result_type
        function.argtypes = argument_types
    return midi, foundation


def check(status: int, action: str) -> None:
    if status != 0:
        raise MidiError(f"CoreMIDI could not {action} (error {status})")


def create_string(foundation: ctypes.CDLL, text: str) -> c_void_p:
    """Make a CFString. The caller releases it with CFRelease."""
    return c_void_p(foundation.CFStringCreateWithCString(None, text.encode("utf-8"), _UTF8))


class CoreMidiBackend:
    def __init__(self) -> None:
        self._midi, self._foundation = load_libraries()
        self._client = c_uint32(0)
        self._port = c_uint32(0)
        self._source: int | None = None
        self._on_message: Callable[[bytes, float], None] | None = None
        self._on_devices_changed: Callable[[], None] | None = None
        # CoreMIDI keeps calling these, so they must live as long as the client does.
        self._notify_proc = _NotifyProc(self._notified)
        self._read_proc = _ReadProc(self._packets_arrived)

    def start(
        self,
        on_message: Callable[[bytes, float], None],
        on_devices_changed: Callable[[], None],
    ) -> None:
        """Must be called on the main thread: CoreMIDI reports device changes on its run loop."""
        self._on_message = on_message
        self._on_devices_changed = on_devices_changed
        name = create_string(self._foundation, "midirep")
        try:
            check(
                self._midi.MIDIClientCreate(
                    name, self._notify_proc, None, ctypes.byref(self._client)
                ),
                "start",
            )
            check(
                self._midi.MIDIInputPortCreate(
                    self._client, name, self._read_proc, None, ctypes.byref(self._port)
                ),
                "open an input port",
            )
        finally:
            self._foundation.CFRelease(name)

    def device_names(self) -> list[str]:
        return [name for name, _ in self._sources()]

    def connect(self, name: str) -> None:
        for source_name, source in self._sources():
            if source_name == name:
                check(
                    self._midi.MIDIPortConnectSource(self._port, source, None),
                    f"connect to {name}",
                )
                self._source = source
                return
        raise MidiError(f"MIDI device '{name}' is not connected")

    def disconnect(self) -> None:
        if self._source is not None:
            # No status check: this fails when the device was unplugged, which is
            # the usual reason for disconnecting and leaves nothing to undo.
            self._midi.MIDIPortDisconnectSource(self._port, self._source)
            self._source = None

    def stop(self) -> None:
        self.disconnect()
        if self._client.value:
            # Disposing the client also disposes its port.
            self._midi.MIDIClientDispose(self._client)
            self._client = c_uint32(0)
            self._port = c_uint32(0)

    def _sources(self) -> list[tuple[str, int]]:
        sources = []
        for index in range(self._midi.MIDIGetNumberOfSources()):
            source = self._midi.MIDIGetSource(index)
            if source:
                sources.append((self._display_name(source), source))
        return sources

    def _display_name(self, source: int) -> str:
        property_name = c_void_p.in_dll(self._midi, "kMIDIPropertyDisplayName")
        value = c_void_p()
        check(
            self._midi.MIDIObjectGetStringProperty(source, property_name, ctypes.byref(value)),
            "read a device name",
        )
        buffer = ctypes.create_string_buffer(512)
        try:
            if not self._foundation.CFStringGetCString(value, buffer, len(buffer), _UTF8):
                raise MidiError("CoreMIDI returned a device name that is too long")
        finally:
            self._foundation.CFRelease(value)
        return buffer.value.decode("utf-8")

    def _notified(self, notification: int | None, _context: int | None) -> None:
        if notification is None or self._on_devices_changed is None:
            return
        message_id = c_int32.from_address(notification).value
        if message_id == _SETUP_CHANGED:
            self._on_devices_changed()

    def _packets_arrived(
        self, packet_list: int | None, _context: int | None, _source: int | None
    ) -> None:
        """Runs on CoreMIDI's own thread, so it only copies the bytes and hands them on."""
        if packet_list is None or self._on_message is None:
            return
        now_ms = time.monotonic() * 1000
        packet_count = c_uint32.from_address(packet_list).value
        packet = packet_list + _PACKET_LIST_HEADER
        for _ in range(packet_count):
            length = ctypes.c_uint16.from_address(packet + 8).value
            self._on_message(ctypes.string_at(packet + _PACKET_HEADER, length), now_ms)
            end = packet + _PACKET_HEADER + length
            packet = (end + _PACKET_ALIGNMENT - 1) & ~(_PACKET_ALIGNMENT - 1)
