from __future__ import annotations

from midirep.midi.devices import DeviceManager, DeviceStatus, MidiError
from midirep.midi.simulated import SimulatedBackend


class Rig:
    """A simulated backend wired to a device manager the way the add-on wires them."""

    def __init__(self, preferred: str = "", backend: SimulatedBackend | None = None) -> None:
        self.backend = backend or SimulatedBackend()
        self.statuses: list[DeviceStatus] = []
        self.messages: list[bytes] = []
        self.manager = DeviceManager(self.backend, self.statuses.append, preferred)
        self.backend.start(lambda data, _time: self.messages.append(data), self.manager.refresh)
        self.manager.refresh()


def test_no_devices_means_not_connected() -> None:
    rig = Rig()
    assert rig.manager.status == DeviceStatus()


def test_a_device_plugged_in_later_is_connected_automatically() -> None:
    rig = Rig()
    rig.backend.plug_in("Piano")
    assert rig.manager.status.connected == "Piano"
    rig.backend.press("Piano", 60)
    assert rig.messages == [bytes([0x90, 60, 90])]


def test_unplugging_reports_the_disconnection() -> None:
    rig = Rig()
    rig.backend.plug_in("Piano")
    rig.backend.unplug("Piano")
    assert rig.manager.status == DeviceStatus(connected=None, available=())
    assert [status.connected for status in rig.statuses] == ["Piano", None]


def test_replugging_reconnects_and_messages_flow_again() -> None:
    rig = Rig()
    rig.backend.plug_in("Piano")
    rig.backend.unplug("Piano")
    rig.backend.press("Piano", 60)
    assert rig.messages == []
    rig.backend.plug_in("Piano")
    rig.backend.press("Piano", 62)
    assert rig.manager.status.connected == "Piano"
    assert rig.messages == [bytes([0x90, 62, 90])]


def test_the_preferred_device_wins_over_the_first_one() -> None:
    rig = Rig(preferred="Piano")
    rig.backend.plug_in("Drum pad")
    assert rig.manager.status.connected is None
    assert rig.manager.status.available == ("Drum pad",)
    rig.backend.plug_in("Piano")
    assert rig.manager.status.connected == "Piano"
    rig.backend.press("Drum pad", 36)
    assert rig.messages == []


def test_without_a_preference_another_device_takes_over_when_one_is_unplugged() -> None:
    rig = Rig()
    rig.backend.plug_in("Piano")
    rig.backend.plug_in("Drum pad")
    assert rig.manager.status.connected == "Piano"
    rig.backend.unplug("Piano")
    assert rig.manager.status.connected == "Drum pad"


def test_changing_the_preference_switches_device() -> None:
    rig = Rig()
    rig.backend.plug_in("Piano")
    rig.backend.plug_in("Drum pad")
    rig.manager.prefer("Drum pad")
    assert rig.manager.status.connected == "Drum pad"
    rig.manager.prefer("")
    assert rig.manager.status.connected == "Drum pad"


def test_status_is_only_reported_when_it_changes() -> None:
    rig = Rig()
    rig.backend.plug_in("Piano")
    rig.manager.refresh()
    rig.manager.refresh()
    assert len(rig.statuses) == 1


class BusyBackend(SimulatedBackend):
    def connect(self, name: str) -> None:
        raise MidiError("the device is busy")


def test_a_backend_error_is_reported_instead_of_raised() -> None:
    rig = Rig(backend=BusyBackend())
    rig.backend.plug_in("Piano")
    assert rig.manager.status == DeviceStatus(error="the device is busy")
