"""Connects the add-on to Anki: hooks, the reviewer, the menu and the MIDI thread hand-off."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from anki.cards import Card
from anki.collection import Collection, OpChanges
from aqt import gui_hooks
from aqt.main import AnkiQt
from aqt.operations import CollectionOp
from aqt.qt import QAction, QMenu, QObject, pyqtSignal
from aqt.utils import showWarning, tooltip

from .card import CardError, CardSpec, card_spec, is_music_note
from .controller import Controller
from .free_play import FreePlayWindow
from .messages import MidiParser
from .midi.devices import Backend, DeviceManager, DeviceStatus, system_backend
from .notetype import DEMO_DECK_NAME, add_demo_deck
from .render import (
    LIVE_ELEMENT_ID,
    card_block,
    error_block,
    insert_block,
    live_html,
    update_script,
    without_answer_anchor,
)
from .settings import Settings, SettingsError, settings_from_config
from .settings_dialog import SettingsDialog
from .sound import note_script, setup_script


class _MainThreadBridge(QObject):
    """MIDI arrives on a system thread. Emitting a Qt signal from there queues the
    call onto the thread this object lives on, which is Anki's main thread."""

    # PyQt's type stubs wrongly make the optional `arguments` keyword mandatory.
    message = pyqtSignal(bytes, float)  # type: ignore[call-arg]
    devices_changed = pyqtSignal()  # type: ignore[call-arg]


class _ReviewerPort:
    """What the controller may do to Anki's reviewer."""

    def __init__(self, main_window: AnkiQt, refresh: Callable[[], None]) -> None:
        self._main_window = main_window
        self._refresh = refresh

    def show_answer(self) -> None:
        reviewer = self._main_window.reviewer
        if self._main_window.state == "review" and reviewer.state == "question":
            reviewer._showAnswer()

    def answer(self, ease: int) -> None:
        reviewer = self._main_window.reviewer
        if self._main_window.state == "review" and reviewer.state == "answer":
            reviewer._answerCard(ease)  # type: ignore[arg-type]

    def refresh(self) -> None:
        self._refresh()

    def call_later(self, delay_ms: int, callback: Callable[[], None]) -> None:
        self._main_window.progress.single_shot(delay_ms, callback)


class Addon:
    def __init__(self, main_window: AnkiQt, module_name: str) -> None:
        self._main_window = main_window
        self._module_name = module_name
        self._settings = Settings()
        self._controller = Controller(_ReviewerPort(main_window, self._refresh_live), Settings())
        self._parser = MidiParser()
        self._bridge = _MainThreadBridge(main_window)
        self._bridge.message.connect(self._on_message)
        self._bridge.devices_changed.connect(self._on_devices_changed)
        self._backend: Backend | None = None
        self._devices: DeviceManager | None = None
        self._spec: CardSpec | None = None
        self._dialog: SettingsDialog | None = None
        self._free_play: FreePlayWindow | None = None
        # The live feedback the reviewer's page currently holds, to skip needless redraws.
        self._shown_live: str | None = None
        folder = main_window.addonManager.addonFromModule(module_name)
        self._sounds_url = f"/_addons/{folder}/sounds/"

    def install(self) -> None:
        gui_hooks.profile_did_open.append(self._start)
        gui_hooks.profile_will_close.append(self._stop)
        gui_hooks.card_will_show.append(self._on_card_will_show)
        gui_hooks.reviewer_did_show_question.append(self._on_question_shown)
        gui_hooks.reviewer_did_show_answer.append(self._on_answer_shown)
        gui_hooks.reviewer_did_answer_card.append(self._on_card_answered)
        gui_hooks.reviewer_will_end.append(self._controller.review_ended)

        menu = QMenu("midirep", self._main_window.form.menuTools)
        settings_action = QAction("Settings…", menu)
        settings_action.triggered.connect(lambda: self._open_settings())
        free_play_action = QAction("Free play…", menu)
        free_play_action.triggered.connect(lambda: self._open_free_play())
        demo_action = QAction("Add demo deck", menu)
        demo_action.triggered.connect(lambda: self._add_demo_deck())
        menu.addActions([free_play_action, settings_action, demo_action])
        self._main_window.form.menuTools.addMenu(menu)

        manager = self._main_window.addonManager
        manager.setConfigAction(self._module_name, self._open_settings)
        # Lets web pages inside Anki fetch the piano recordings.
        manager.setWebExports(self._module_name, r"sounds/.*\.mp3")

    # MIDI lifecycle

    def _start(self) -> None:
        self._load_settings()
        self._backend = system_backend()
        if self._backend is None:
            return
        self._devices = DeviceManager(self._backend, self._on_status, self._settings.device)
        self._backend.start(self._bridge.message.emit, self._bridge.devices_changed.emit)
        self._devices.refresh()

    def _stop(self) -> None:
        if self._backend is not None:
            self._backend.stop()
        self._backend = None
        self._devices = None

    def _on_message(self, data: bytes, time_ms: float) -> None:
        for event in self._parser.feed(data):
            if self._dialog is not None and event.is_on:
                self._dialog.show_played_key(event.note)
            if self._free_play is not None:
                # Free play takes the keyboard for itself; cards do not hear it.
                self._free_play.note_event(event)
                continue
            if self._settings.play_sound and self._is_showing_music_card():
                self._main_window.reviewer.web.eval(
                    note_script(self._sounds_url, event.note, event.is_on, event.velocity)
                )
            self._controller.note_event(event, time_ms)

    def _on_devices_changed(self) -> None:
        if self._devices is not None:
            self._devices.refresh()

    def _on_status(self, status: DeviceStatus) -> None:
        if status.connected is None:
            self._controller.device_lost()
            self._parser = MidiParser()
        if self._dialog is not None:
            self._dialog.show_devices(status)
        if self._free_play is not None:
            self._free_play.show_devices(status)
        self._refresh_live()

    @property
    def _device_status(self) -> DeviceStatus:
        return self._devices.status if self._devices is not None else DeviceStatus()

    # Settings

    def _load_settings(self) -> None:
        config = self._main_window.addonManager.getConfig(self._module_name) or {}
        try:
            settings = settings_from_config(config)
        except SettingsError as error:
            showWarning(
                f"midirep is using its default settings because a saved one is wrong: {error}"
            )
            settings = Settings()
        self._apply_settings(settings)

    def _apply_settings(self, settings: Settings) -> None:
        self._settings = settings
        self._controller.use_settings(settings)
        if self._devices is not None:
            self._devices.prefer(settings.device)

    def _save_settings(self, config: dict[str, Any]) -> None:
        self._main_window.addonManager.writeConfig(self._module_name, config)
        self._apply_settings(settings_from_config(config))
        self._refresh_live()

    def _open_settings(self) -> None:
        config = self._main_window.addonManager.getConfig(self._module_name) or {}
        dialog = SettingsDialog(self._main_window, config, self._device_status, self._save_settings)
        self._dialog = dialog
        dialog.finished.connect(lambda _result: setattr(self, "_dialog", None))
        dialog.open()

    # Cards

    def _on_card_will_show(self, text: str, card: Card, kind: str) -> str:
        note = card.note()
        if not is_music_note(note.keys()):
            return text
        try:
            spec = card_spec(dict(note.items()))
        except CardError as error:
            return insert_block(text, error_block(str(error)))
        is_answer = kind.endswith("Answer")
        if is_answer:
            text = without_answer_anchor(text)
        live = ""
        if kind.startswith("review"):
            live = self._live_html(spec, is_review_answer=kind == "reviewAnswer")
            self._shown_live = live
        return insert_block(text, card_block(spec, is_answer, live))

    def _on_question_shown(self, card: Card) -> None:
        note = card.note()
        self._spec = None
        if is_music_note(note.keys()):
            try:
                self._spec = card_spec(dict(note.items()))
            except CardError:
                # The card itself shows the error; see _on_card_will_show.
                self._spec = None
        self._controller.question_shown(self._spec)
        if self._spec is not None and self._settings.play_sound:
            # Start loading the recordings now so the first key already sounds.
            self._main_window.reviewer.web.eval(setup_script(self._sounds_url))

    def _on_answer_shown(self, _card: Card) -> None:
        self._controller.answer_shown()
        self._refresh_live()

    def _on_card_answered(self, _reviewer: Any, _card: Card, _ease: int) -> None:
        self._spec = None
        self._controller.card_answered()

    def _live_html(self, spec: CardSpec, is_review_answer: bool) -> str:
        # A question is drawn before the controller hears about the new card, so its
        # view still belongs to the previous card and must not be shown.
        view = self._controller.view if is_review_answer or spec is self._spec else None
        return live_html(spec, view, self._device_status, self._settings, self._backend is not None)

    def _is_showing_music_card(self) -> bool:
        return self._spec is not None and self._main_window.state == "review"

    def _refresh_live(self) -> None:
        if self._spec is None or not self._is_showing_music_card():
            return
        live = self._live_html(self._spec, is_review_answer=True)
        if live == self._shown_live:
            return
        self._shown_live = live
        web = self._main_window.reviewer.web
        # Qt's web view can leave a stale or garbled frame on screen after a page
        # changes; Anki's own reviewer asks for a repaint for the same reason.
        web.evalWithCallback(
            update_script({f"#{LIVE_ELEMENT_ID}": live}), lambda _result: web.update()
        )

    # Free play

    def _open_free_play(self) -> None:
        if self._free_play is not None:
            self._free_play.activateWindow()
            return
        window = FreePlayWindow(
            self._main_window,
            self._sounds_url if self._settings.play_sound else None,
            self._device_status,
            self._backend is not None,
        )
        # Keys held right now will be released into the free-play window, not the card.
        self._controller.device_lost()
        self._free_play = window
        window.finished.connect(lambda _result: self._close_free_play())
        window.show()

    def _close_free_play(self) -> None:
        self._free_play = None
        self._controller.device_lost()

    # Demo deck

    def _add_demo_deck(self) -> None:
        def add(col: Collection) -> OpChanges:
            undo_entry = col.add_custom_undo_entry("Add midirep demo deck")
            add.count = add_demo_deck(col)  # type: ignore[attr-defined]
            return col.merge_undo_entries(undo_entry)

        def report(_changes: OpChanges) -> None:
            count = add.count  # type: ignore[attr-defined]
            if count:
                tooltip(f"Added {count} cards to the deck '{DEMO_DECK_NAME}'.")
            else:
                tooltip(f"The deck '{DEMO_DECK_NAME}' already has cards, so nothing was added.")

        CollectionOp(self._main_window, add).success(report).run_in_background()
