"""`make e2e` and `make smoke`: review the demo deck in a real Anki, by script.

    e2e     plays a software MIDI keyboard through the real macOS MIDI system. macOS only.
    smoke   hands note bytes straight to the add-on. Works on macOS, Windows and Linux.

An Anki window opens for up to a minute and closes by itself. It uses a temporary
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


def main(kind: str) -> None:
    if kind == "e2e" and sys.platform != "darwin":
        sys.exit("The end-to-end run needs the macOS MIDI system. Use `make smoke` here.")
    screenshots = REPOSITORY / "dist" / kind
    shutil.rmtree(screenshots, ignore_errors=True)
    screenshots.mkdir(parents=True)
    # Windows cannot delete the folder while Anki's last files are still closing.
    with tempfile.TemporaryDirectory(prefix="midirep-", ignore_cleanup_errors=True) as folder:
        base = Path(folder) / "anki"
        result_file = Path(folder) / "result.json"
        # Install the packaged add-on the way a user's Anki would hold it, so the run
        # tests the file that ships and leaves no settings behind in src/.
        package.build()
        with zipfile.ZipFile(package.PACKAGE) as archive:
            archive.extractall(base / "addons21" / "midirep")
        prepare_base(base, {f"midirep_{kind}": REPOSITORY / "tools" / f"{kind}_driver"})
        environment = {
            "MIDIREP_REPOSITORY": str(REPOSITORY),
            "MIDIREP_RESULT": str(result_file),
            "MIDIREP_SCREENSHOTS": str(screenshots),
            # Makes Anki print add-on errors instead of opening a dialog that would block the run.
            "DEBUG": "1",
            "PYTHONUNBUFFERED": "1",
        }
        exit_code = run_anki(base, environment, timeout=TIMEOUT_SECONDS)
        if not result_file.exists():
            sys.exit(f"Anki exited with {exit_code} without finishing the run.")
        result = json.loads(result_file.read_text())
    if not result["ok"]:
        sys.exit(f"RUN FAILED\n{result['error']}")
    print(f"{kind} run passed: {len(result['revlog'])} reviews, screenshots in dist/{kind}")


if __name__ == "__main__":
    main(sys.argv[1])
