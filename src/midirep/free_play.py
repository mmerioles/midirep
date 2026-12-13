"""The free-play window: shows the keys being held on a grand staff, with no card to answer."""

from __future__ import annotations

import json

from aqt.qt import QDialog, QVBoxLayout, QWidget
from aqt.webview import AnkiWebView

from .messages import NoteEvent
from .midi.devices import DeviceStatus
from .render import STYLE, free_play_html
from .sound import note_script, setup_script

_ELEMENT_ID = "midirep-free-play"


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
        self._web.stdHtml(
            f'{STYLE}<div id="{_ELEMENT_ID}" style="text-align: center; font-size: 20px">'
            f"{self._content()}</div>",
            context=self,
        )
        if sounds_url is not None:
            self._web.eval(setup_script(sounds_url))
        self.finished.connect(lambda _result: self._web.cleanup())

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

    def _content(self) -> str:
        return free_play_html(self._held, self._device, self._midi_supported)

    def _redraw(self) -> None:
        self._web.eval(
            f"document.getElementById({json.dumps(_ELEMENT_ID)}).innerHTML="
            f"{json.dumps(self._content())};"
        )
