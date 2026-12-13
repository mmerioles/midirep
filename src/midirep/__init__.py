"""midirep: answer Anki flashcards by playing a MIDI keyboard."""

from __future__ import annotations

import sys

# Anki imports aqt and creates its main window before it loads add-ons. The tests
# import this package without Anki, and then there is nothing to hook into.
_main_window = getattr(sys.modules.get("aqt"), "mw", None)
if _main_window is not None:
    from .anki_addon import Addon

    Addon(_main_window, __name__).install()
