from __future__ import annotations

import threading

from midirep.midi.watcher import DeviceWatcher


def test_a_change_in_the_device_list_is_reported_once() -> None:
    names = ["Piano"]
    changed = threading.Event()
    reports: list[int] = []

    def report() -> None:
        reports.append(1)
        changed.set()

    watcher = DeviceWatcher(lambda: list(names), report, poll_seconds=0.01)
    watcher.start()
    names.append("Drum pad")
    assert changed.wait(2)
    threading.Event().wait(0.1)
    watcher.stop()
    assert len(reports) == 1


def test_an_unchanged_list_is_not_reported() -> None:
    reports: list[int] = []
    watcher = DeviceWatcher(lambda: ["Piano"], lambda: reports.append(1), poll_seconds=0.01)
    watcher.start()
    threading.Event().wait(0.1)
    watcher.stop()
    assert reports == []
