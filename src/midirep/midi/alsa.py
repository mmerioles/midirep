"""Linux MIDI input by reading ALSA's raw MIDI device files, with nothing but Python.

Each hardware MIDI input is a file such as /dev/snd/midiC1D0 that yields the bytes the
device sends. This sees USB and other hardware devices. It does not see software ports
that exist only inside JACK or PipeWire.
"""

from __future__ import annotations

import os
import re
import select
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

from .devices import MidiError
from .watcher import POLL_SECONDS, DeviceWatcher

# Also tells the type checker that the POSIX-only calls below never run on Windows.
assert sys.platform != "win32", "the ALSA backend is for Linux"

_DEVICE_FILE = re.compile(r"midiC(\d+)D(\d+)$")
_READ_SIZE = 256


class AlsaRawBackend:
    def __init__(
        self,
        device_folder: Path = Path("/dev/snd"),
        card_names_folder: Path = Path("/proc/asound"),
        poll_seconds: float | None = None,
    ) -> None:
        self._device_folder = device_folder
        self._card_names_folder = card_names_folder
        self._poll_seconds = poll_seconds
        self._on_message: Callable[[bytes, float], None] | None = None
        self._on_devices_changed: Callable[[], None] | None = None
        self._watcher: DeviceWatcher | None = None
        self._reader: threading.Thread | None = None
        self._wake_read, self._wake_write = -1, -1
        # The file of a device that stopped answering. It is left out of the device list
        # until the manager disconnects, so that unplugging and replugging between two
        # looks of the watcher is still seen as a change.
        self._lost: Path | None = None

    def start(
        self,
        on_message: Callable[[bytes, float], None],
        on_devices_changed: Callable[[], None],
    ) -> None:
        self._on_message = on_message
        self._on_devices_changed = on_devices_changed
        self._watcher = DeviceWatcher(
            lambda: list(self._devices()),
            on_devices_changed,
            POLL_SECONDS if self._poll_seconds is None else self._poll_seconds,
        )
        self._watcher.start()

    def device_names(self) -> list[str]:
        names = list(self._devices())
        if self._watcher is not None:
            self._watcher.remember(names)
        return names

    def connect(self, name: str) -> None:
        path = self._devices().get(name)
        if path is None:
            raise MidiError(f"MIDI device '{name}' is not connected")
        try:
            device = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        except PermissionError as error:
            raise MidiError(
                f"no permission to read {path}. Your user may need to be in the 'audio' group."
            ) from error
        except OSError as error:
            raise MidiError(f"could not open '{name}': {error.strerror}") from error
        self._wake_read, self._wake_write = os.pipe()
        self._reader = threading.Thread(
            target=self._read,
            args=(device, self._wake_read, path),
            name="midirep-input",
            daemon=True,
        )
        self._reader.start()

    def disconnect(self) -> None:
        if self._reader is None:
            return
        os.write(self._wake_write, b"x")
        self._reader.join()
        os.close(self._wake_read)
        os.close(self._wake_write)
        self._reader = None
        self._lost = None

    def stop(self) -> None:
        if self._watcher is not None:
            self._watcher.stop()
            self._watcher = None
        self.disconnect()

    def _devices(self) -> dict[str, Path]:
        """Device files by display name, in a stable order."""
        if not self._device_folder.is_dir():
            return {}
        devices: dict[str, Path] = {}
        for path in sorted(self._device_folder.iterdir()):
            match = _DEVICE_FILE.match(path.name)
            if match is None or path == self._lost:
                continue
            card, device = match.groups()
            name = self._card_name(card)
            if device != "0":
                name = f"{name} ({device})"
            if name in devices:
                name = f"{name} [{path.name}]"
            devices[name] = path
        return devices

    def _card_name(self, card: str) -> str:
        name_file = self._card_names_folder / f"card{card}" / "id"
        try:
            return name_file.read_text().strip()
        except OSError:
            # The file is missing when the card went away a moment ago.
            return f"MIDI device {card}"

    def _read(self, device: int, wake: int, path: Path) -> None:
        """Runs on its own thread until told to stop or until the device goes away."""
        try:
            while True:
                readable, _, _ = select.select([device, wake], [], [])
                if wake in readable:
                    return
                try:
                    data = os.read(device, _READ_SIZE)
                except BlockingIOError:
                    continue
                except OSError:
                    data = b""
                if not data:
                    # The device was unplugged. Tell the manager now rather than
                    # waiting for the watcher to notice.
                    self._lost = path
                    if self._on_devices_changed is not None:
                        self._on_devices_changed()
                    select.select([wake], [], [])
                    return
                if self._on_message is not None:
                    self._on_message(data, time.monotonic() * 1000)
        finally:
            os.close(device)
