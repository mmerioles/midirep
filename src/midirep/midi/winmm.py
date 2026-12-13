"""Windows MIDI input through winmm.dll, the multimedia API every Windows has, with ctypes."""

from __future__ import annotations

import ctypes
import time
from collections.abc import Callable
from ctypes import c_size_t, c_uint, c_void_p, c_wchar

from .devices import MidiError
from .watcher import DeviceWatcher

_CALLBACK_FUNCTION = 0x30000
_MIM_DATA = 0x3C3
_NO_ERROR = 0
_ALREADY_IN_USE = 4
_SYSTEM = 0xF0
_ONE_DATA_BYTE = (0xC0, 0xD0)


class _InputCapabilities(ctypes.Structure):
    _fields_ = [
        ("manufacturer", ctypes.c_ushort),
        ("product", ctypes.c_ushort),
        ("driver_version", c_uint),
        ("name", c_wchar * 32),
        ("support", ctypes.c_ulong),
    ]


def short_message_bytes(packed: int) -> bytes:
    """Unpack the number winmm delivers a channel message as. Other messages give no bytes."""
    status = packed & 0xFF
    if status < 0x80 or status >= _SYSTEM:
        return b""
    first = (packed >> 8) & 0xFF
    if status & 0xF0 in _ONE_DATA_BYTE:
        return bytes([status, first])
    return bytes([status, first, (packed >> 16) & 0xFF])


class WinMmBackend:
    def __init__(self) -> None:
        # WinDLL and WINFUNCTYPE exist only on Windows, where this module is imported.
        self._winmm = ctypes.WinDLL("winmm")  # type: ignore[attr-defined,unused-ignore]
        callback_type = ctypes.WINFUNCTYPE(  # type: ignore[attr-defined,unused-ignore]
            None, c_void_p, c_uint, c_size_t, c_size_t, c_size_t
        )
        self._winmm.midiInGetNumDevs.restype = c_uint
        self._winmm.midiInGetDevCapsW.argtypes = [c_size_t, c_void_p, c_uint]
        self._winmm.midiInOpen.argtypes = [c_void_p, c_uint, c_void_p, c_size_t, c_uint]
        for name in ("midiInStart", "midiInStop", "midiInReset", "midiInClose"):
            getattr(self._winmm, name).argtypes = [c_void_p]
        self._handle: c_void_p | None = None
        self._on_message: Callable[[bytes, float], None] | None = None
        self._watcher: DeviceWatcher | None = None
        # Windows keeps calling this, so it must live as long as a device is open.
        self._callback = callback_type(self._message_arrived)

    def start(
        self,
        on_message: Callable[[bytes, float], None],
        on_devices_changed: Callable[[], None],
    ) -> None:
        self._on_message = on_message
        self._watcher = DeviceWatcher(self._list_devices, on_devices_changed)
        self._watcher.start()

    def device_names(self) -> list[str]:
        names = self._list_devices()
        if self._watcher is not None:
            self._watcher.remember(names)
        return names

    def _list_devices(self) -> list[str]:
        names = []
        for index in range(self._winmm.midiInGetNumDevs()):
            capabilities = _InputCapabilities()
            status = self._winmm.midiInGetDevCapsW(
                index, ctypes.byref(capabilities), ctypes.sizeof(capabilities)
            )
            # A device can vanish between being counted and being asked for its name.
            if status == _NO_ERROR:
                names.append(str(capabilities.name))
        return names

    def connect(self, name: str) -> None:
        names = self.device_names()
        if name not in names:
            raise MidiError(f"MIDI device '{name}' is not connected")
        handle = c_void_p()
        status = self._winmm.midiInOpen(
            ctypes.byref(handle), names.index(name), self._callback, 0, _CALLBACK_FUNCTION
        )
        if status == _ALREADY_IN_USE:
            raise MidiError(f"'{name}' is in use by another program")
        _check(status, f"open {name}")
        self._handle = handle
        _check(self._winmm.midiInStart(handle), f"listen to {name}")

    def disconnect(self) -> None:
        if self._handle is not None:
            # No status checks: these fail when the device was unplugged, which is the
            # usual reason for disconnecting and leaves nothing to undo.
            self._winmm.midiInStop(self._handle)
            self._winmm.midiInReset(self._handle)
            self._winmm.midiInClose(self._handle)
            self._handle = None

    def stop(self) -> None:
        if self._watcher is not None:
            self._watcher.stop()
            self._watcher = None
        self.disconnect()

    def _message_arrived(
        self, _handle: int, message: int, _instance: int, packed: int, _timestamp: int
    ) -> None:
        """Runs on a Windows thread, so it only unpacks the bytes and hands them on."""
        if message != _MIM_DATA or self._on_message is None:
            return
        data = short_message_bytes(packed)
        if data:
            self._on_message(data, time.monotonic() * 1000)


def _check(status: int, action: str) -> None:
    if status != _NO_ERROR:
        raise MidiError(f"Windows could not {action} (error {status})")
