"""A MIDI backend with no hardware behind it, driven from code. Used by the tests."""

from __future__ import annotations

from collections.abc import Callable

from .devices import MidiError

_NOTE_ON = 0x90
_NOTE_OFF = 0x80


class SimulatedBackend:
    def __init__(self) -> None:
        self._names: list[str] = []
        self._connected: str | None = None
        self._on_message: Callable[[bytes, float], None] | None = None
        self._on_devices_changed: Callable[[], None] | None = None

    def start(
        self,
        on_message: Callable[[bytes, float], None],
        on_devices_changed: Callable[[], None],
    ) -> None:
        self._on_message = on_message
        self._on_devices_changed = on_devices_changed

    def device_names(self) -> list[str]:
        return list(self._names)

    def connect(self, name: str) -> None:
        if name not in self._names:
            raise MidiError(f"MIDI device '{name}' is not connected")
        self._connected = name

    def disconnect(self) -> None:
        self._connected = None

    def stop(self) -> None:
        self.disconnect()
        self._on_message = None
        self._on_devices_changed = None

    # What a test does to the pretend hardware.

    def plug_in(self, name: str) -> None:
        self._names.append(name)
        self._devices_changed()

    def unplug(self, name: str) -> None:
        self._names.remove(name)
        self._devices_changed()

    def send(self, device: str, data: bytes, time_ms: float = 0.0) -> None:
        """Deliver bytes as if `device` sent them. Only the connected device is heard."""
        if device == self._connected and self._on_message is not None:
            self._on_message(data, time_ms)

    def press(self, device: str, note: int, time_ms: float = 0.0) -> None:
        self.send(device, bytes([_NOTE_ON, note, 90]), time_ms)

    def release(self, device: str, note: int, time_ms: float = 0.0) -> None:
        self.send(device, bytes([_NOTE_OFF, note, 0]), time_ms)

    def _devices_changed(self) -> None:
        if self._on_devices_changed is not None:
            self._on_devices_changed()
