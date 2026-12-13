"""`make run`: open Anki with the add-on loaded from src/, using the folder .anki-dev."""

from __future__ import annotations

import sys

from anki_dev import ADDON_SOURCE, REPOSITORY, prepare_base, run_anki


def main() -> None:
    base = REPOSITORY / ".anki-dev"
    prepare_base(base, {"midirep": ADDON_SOURCE})
    sys.exit(run_anki(base, {}))


if __name__ == "__main__":
    main()
