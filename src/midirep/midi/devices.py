"""Keeps the add-on connected to one MIDI input device as devices come and go."""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol


class MidiError(Exception):
    """The operating system refused a MIDI request."""


class Backend(Protocol):
    """Access to the operating system's MIDI inputs.

    A backend may call `on_message` and `on_devices_changed` from any thread.
    """

    def start(
        self,
        on_message: Callable[[bytes, float], None],
        on_devices_changed: Callable[[], None],
    ) -> None:
        """Begin watching devices. `on_message` gets raw bytes and a time in milliseconds."""

    def device_names(self) -> list[str]: ...

    def connect(self, name: str) -> None: ...

    def disconnect(self) -> None: ...

    def stop(self) -> None: ...


@dataclass(frozen=True)
class DeviceStatus:
    connected: str | None = None
    available: tuple[str, ...] = ()
    error: str | None = None


class DeviceManager:
    """Connects to the preferred device, or to the first one when there is no preference.

    Call `refresh` whenever the backend reports that the set of devices changed.
    """

    def __init__(
        self,
        backend: Backend,
        on_status: Callable[[DeviceStatus], None],
        preferred: str = "",
    ) -> None:
        self._backend = backend
        self._on_status = on_status
        self._preferred = preferred
        self._status = DeviceStatus()

    @property
    def status(self) -> DeviceStatus:
        return self._status

    def prefer(self, name: str) -> None:
        if name != self._preferred:
            self._preferred = name
            self.refresh()

    def refresh(self) -> None:
        try:
            status = self._reconcile()
        except MidiError as error:
            # Whatever was connected is in an unknown state now, so report nothing connected.
            status = DeviceStatus(error=str(error))
        if status != self._status:
            self._status = status
            self._on_status(status)

    def close(self) -> None:
        self._backend.disconnect()
        self._status = DeviceStatus()

    def _reconcile(self) -> DeviceStatus:
        available = self._backend.device_names()
        connected = self._status.connected
        if self._preferred:
            wanted = self._preferred if self._preferred in available else None
        elif connected in available:
            # With no preference, stay put rather than hop to a device that just appeared.
            wanted = connected
        else:
            wanted = next(iter(available), None)
        if connected is not None and (connected != wanted or connected not in available):
            self._backend.disconnect()
            connected = None
        if connected is None and wanted is not None:
            self._backend.connect(wanted)
            connected = wanted
        return DeviceStatus(connected=connected, available=tuple(available))


def system_backend() -> Backend | None:
    """The backend for this operating system, or None where none has been written yet."""
    if sys.platform == "darwin":
        from .coremidi import CoreMidiBackend

        return CoreMidiBackend()
    if sys.platform == "win32":
        from .winmm import WinMmBackend

        return WinMmBackend()
    if sys.platform.startswith("linux"):
        from .alsa import AlsaRawBackend

        return AlsaRawBackend()
    return None
