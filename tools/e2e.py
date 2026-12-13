"""`make e2e`: review the demo deck in a real Anki with a software MIDI keyboard. macOS only.

An Anki window opens for about a minute and closes by itself. It uses a temporary
folder, never your own collection.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import package
from anki_dev import REPOSITORY, prepare_base, run_anki

TIMEOUT_SECONDS = 240


def main() -> None:
    if sys.platform != "darwin":
        sys.exit("The end-to-end run needs the macOS MIDI backend.")
    screenshots = REPOSITORY / "dist" / "e2e"
    shutil.rmtree(screenshots, ignore_errors=True)
    screenshots.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="midirep-e2e-") as folder:
        base = Path(folder) / "anki"
        result_file = Path(folder) / "result.json"
        # Install the packaged add-on the way a user's Anki would hold it, so the run
        # tests the file that ships and leaves no settings behind in src/.
        package.build()
        with zipfile.ZipFile(package.PACKAGE) as archive:
            archive.extractall(base / "addons21" / "midirep")
        prepare_base(base, {"midirep_e2e": REPOSITORY / "tools" / "e2e_driver"})
        environment = {
            "MIDIREP_REPOSITORY": str(REPOSITORY),
            "MIDIREP_E2E_RESULT": str(result_file),
            "MIDIREP_E2E_SCREENSHOTS": str(screenshots),
            # Makes Anki print add-on errors instead of opening a dialog that would block the run.
            "DEBUG": "1",
            "PYTHONUNBUFFERED": "1",
        }
        exit_code = run_anki(base, environment, timeout=TIMEOUT_SECONDS)
        if not result_file.exists():
            sys.exit(f"Anki exited with {exit_code} without finishing the run.")
        result = json.loads(result_file.read_text())
    if not result["ok"]:
        sys.exit(f"END-TO-END RUN FAILED\n{result['error']}")
    print(f"end-to-end run passed: {len(result['revlog'])} reviews, screenshots in dist/e2e")


if __name__ == "__main__":
    main()
