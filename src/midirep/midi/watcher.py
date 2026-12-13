"""Notices devices coming and going on systems that do not announce it.

macOS tells the add-on when the set of MIDI devices changes. Windows and the Linux
device files do not, so there the list is compared every couple of seconds.
"""

from __future__ import annotations

import threading
from collections.abc import Callable

POLL_SECONDS = 2.0


class DeviceWatcher:
    def __init__(
        self,
        device_names: Callable[[], list[str]],
        on_devices_changed: Callable[[], None],
        poll_seconds: float = POLL_SECONDS,
    ) -> None:
        self._device_names = device_names
        self._on_devices_changed = on_devices_changed
        self._poll_seconds = poll_seconds
        self._stopped = threading.Event()
        self._known: list[str] = []
        self._thread = threading.Thread(target=self._watch, name="midirep-devices", daemon=True)

    def start(self) -> None:
        self._known = self._device_names()
        self._thread.start()

    def stop(self) -> None:
        self._stopped.set()
        self._thread.join()

    def remember(self, names: list[str]) -> None:
        """Record the list the device manager last saw, so only news to it is reported."""
        self._known = names

    def _watch(self) -> None:
        while not self._stopped.wait(self._poll_seconds):
            current = self._device_names()
            if current != self._known:
                self._known = current
                self._on_devices_changed()
