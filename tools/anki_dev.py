"""Start a real Anki that uses a folder inside this repository instead of your own collection."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parent.parent
ADDON_SOURCE = REPOSITORY / "src" / "midirep"
PROFILE = "dev"


def prepare_base(base: Path, addons: dict[str, Path]) -> None:
    """Create Anki's data folder with one profile and the given add-ons linked into it."""
    from aqt.profiles import ProfileManager

    manager = ProfileManager(ProfileManager.get_created_base_folder(str(base)))
    if manager.setupMeta().firstTime:
        # Without these Anki opens a language chooser and checks for updates on first run.
        manager.meta["defaultLang"] = "en_US"
        manager.meta["updates"] = False
        manager.create(PROFILE)
        manager.load(PROFILE)
        assert manager.profile is not None
        manager.profile["autoSync"] = False
        manager.save()
    addon_folder = base / "addons21"
    addon_folder.mkdir(parents=True, exist_ok=True)
    for name, source in addons.items():
        link = addon_folder / name
        if link.exists():
            continue
        try:
            link.symlink_to(source, target_is_directory=True)
        except OSError:
            # Windows only lets administrators and developer-mode users make links.
            shutil.copytree(source, link)


def run_anki(base: Path, environment: dict[str, str], timeout: float | None = None) -> int:
    command = [sys.executable, "-c", "import aqt; aqt.run()", "-b", str(base), "-p", PROFILE]
    # Its own key keeps this Anki separate from one you may already have open; otherwise
    # Anki would hand the launch over to that one and exit.
    separate = {"ANKI_SINGLE_INSTANCE_KEY": f"midirep-{base.name}-{os.getpid()}"}
    completed = subprocess.run(
        command, env={**os.environ, **separate, **environment}, timeout=timeout, check=False
    )
    return completed.returncode
