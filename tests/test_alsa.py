"""The Linux backend reads device files, so a pseudo-terminal stands in for the device."""

from __future__ import annotations

import os
import sys
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

if sys.platform == "win32":
    pytest.skip("needs POSIX device files", allow_module_level=True)
# The skip above stops pytest; this tells the type checker the same thing.
assert sys.platform != "win32"

import tty  # noqa: E402

from midirep.midi.alsa import AlsaRawBackend  # noqa: E402
from midirep.midi.devices import DeviceManager, DeviceStatus, MidiError  # noqa: E402


class FakeSoundCards:
    """A folder laid out like /dev/snd and /proc/asound, with pretend devices."""

    def __init__(self, folder: Path) -> None:
        self.devices = folder / "dev"
        self.names = folder / "asound"
        self.devices.mkdir()
        self.names.mkdir()
        self._writers: dict[str, int] = {}
        self._readers: dict[str, int] = {}

    def plug_in(self, file_name: str, card: int, name: str) -> None:
        writer, reader = os.openpty()
        # Raw mode, so the terminal passes bytes through untouched like a device does.
        tty.setraw(reader)
        (self.devices / file_name).symlink_to(os.ttyname(reader))
        (self.names / f"card{card}").mkdir(exist_ok=True)
        (self.names / f"card{card}" / "id").write_text(name + "\n")
        self._writers[file_name], self._readers[file_name] = writer, reader

    def send(self, file_name: str, data: bytes) -> None:
        os.write(self._writers[file_name], data)

    def unplug(self, file_name: str) -> None:
        (self.devices / file_name).unlink()
        os.close(self._readers.pop(file_name))
        os.close(self._writers.pop(file_name))

    def close(self) -> None:
        for file_name in list(self._writers):
            self.unplug(file_name)


class Rig:
    def __init__(self, cards: FakeSoundCards) -> None:
        self.backend = AlsaRawBackend(cards.devices, cards.names, poll_seconds=0.02)
        self.received = bytearray()
        self.arrived = threading.Event()
        self.changed = threading.Event()
        self.statuses: list[DeviceStatus] = []
        self.manager = DeviceManager(self.backend, self.statuses.append)
        self.backend.start(self._on_message, self.changed.set)

    def _on_message(self, data: bytes, _time_ms: float) -> None:
        self.received.extend(data)
        self.arrived.set()

    def wait_for_change(self) -> None:
        assert self.changed.wait(2)
        self.changed.clear()
        self.manager.refresh()


@pytest.fixture
def cards(tmp_path: Path) -> Iterator[FakeSoundCards]:
    fake = FakeSoundCards(tmp_path)
    yield fake
    fake.close()


@pytest.fixture
def rig(cards: FakeSoundCards) -> Iterator[Rig]:
    rig = Rig(cards)
    yield rig
    rig.backend.stop()


def test_devices_are_listed_by_card_name(cards: FakeSoundCards, rig: Rig) -> None:
    cards.plug_in("midiC1D0", 1, "Piano")
    cards.plug_in("midiC2D0", 2, "Pad")
    (cards.devices / "pcmC0D0p").write_text("")
    assert rig.backend.device_names() == ["Piano", "Pad"]


def test_a_missing_device_folder_means_no_devices(tmp_path: Path) -> None:
    backend = AlsaRawBackend(tmp_path / "nowhere", tmp_path / "nowhere")
    assert backend.device_names() == []
    with pytest.raises(MidiError):
        backend.connect("Piano")


def test_bytes_written_by_the_device_are_delivered(cards: FakeSoundCards, rig: Rig) -> None:
    cards.plug_in("midiC1D0", 1, "Piano")
    rig.wait_for_change()
    assert rig.manager.status.connected == "Piano"
    cards.send("midiC1D0", bytes([0x90, 60, 100]))
    assert rig.arrived.wait(2)
    assert bytes(rig.received) == bytes([0x90, 60, 100])


def test_unplugging_and_replugging_recovers(cards: FakeSoundCards, rig: Rig) -> None:
    cards.plug_in("midiC1D0", 1, "Piano")
    rig.wait_for_change()
    cards.unplug("midiC1D0")
    rig.wait_for_change()
    assert rig.manager.status.connected is None

    cards.plug_in("midiC1D0", 1, "Piano")
    rig.wait_for_change()
    assert rig.manager.status.connected == "Piano"
    cards.send("midiC1D0", bytes([0x80, 60, 0]))
    assert rig.arrived.wait(2)
    assert bytes(rig.received) == bytes([0x80, 60, 0])


def test_disconnecting_stops_the_reader(cards: FakeSoundCards, rig: Rig) -> None:
    cards.plug_in("midiC1D0", 1, "Piano")
    rig.wait_for_change()
    rig.backend.disconnect()
    cards.send("midiC1D0", bytes([0x90, 60, 100]))
    assert not rig.arrived.wait(0.2)
