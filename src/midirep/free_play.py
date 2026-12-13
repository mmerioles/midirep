"""The free-play window: shows the keys being held on a grand staff, with no card to answer."""

from __future__ import annotations

from aqt.qt import QDialog, QVBoxLayout, QWidget
from aqt.webview import AnkiWebView

from .messages import NoteEvent
from .midi.devices import DeviceStatus
from .render import STYLE, free_play_html, free_play_parts, update_script
from .sound import note_script, setup_script


class FreePlayWindow(QDialog):
    def __init__(
        self,
        parent: QWidget,
        sounds_url: str | None,
        device: DeviceStatus,
        midi_supported: bool,
    ) -> None:
        """`sounds_url` is None when the user has turned the piano sound off."""
        super().__init__(parent)
        self.setWindowTitle("midirep free play")
        self.resize(520, 640)
        self._sounds_url = sounds_url
        self._device = device
        self._midi_supported = midi_supported
        self._held: set[int] = set()
        self._web = AnkiWebView(parent=self, title="midirep free play")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._web)
        self._shown = self._parts()
        self._web.stdHtml(
            STYLE + free_play_html(self._held, device, midi_supported),
            context=self,
        )
        if sounds_url is not None:
            self._web.eval(setup_script(sounds_url))
        self._is_open = True
        self.finished.connect(lambda _result: self._closed())

    def note_event(self, event: NoteEvent) -> None:
        if event.is_on:
            self._held.add(event.note)
        else:
            self._held.discard(event.note)
        if self._sounds_url is not None:
            self._web.eval(note_script(self._sounds_url, event.note, event.is_on, event.velocity))
        self._redraw()

    def show_devices(self, device: DeviceStatus) -> None:
        self._device = device
        if device.connected is None:
            # The releases of the keys it was holding will never arrive.
            self._held.clear()
        self._redraw()

    def _closed(self) -> None:
        self._is_open = False
        self._web.cleanup()

    def _parts(self) -> dict[str, str]:
        return free_play_parts(self._held, self._device, self._midi_supported)

    def _redraw(self) -> None:
        parts = self._parts()
        changed = {
            selector: content
            for selector, content in parts.items()
            if content != self._shown[selector]
        }
        self._shown = parts
        if changed:
            self._web.evalWithCallback(update_script(changed), self._repaint)

    def _repaint(self, _result: object) -> None:
        # Qt's web view can leave a stale or garbled frame on screen after a page
        # changes; Anki's own reviewer asks for a repaint for the same reason.
        if self._is_open:
            self._web.update()
