"""`make package`: build dist/midirep.ankiaddon, the file Anki installs."""

from __future__ import annotations

import json
import sys
import zipfile

from anki_dev import ADDON_SOURCE, REPOSITORY

# meta.json holds the user's own settings and must never be shipped.
EXCLUDED_NAMES = {"meta.json", ".DS_Store"}
LICENSES = {
    "LICENSE": REPOSITORY / "LICENSE",
    "Bravura-OFL.txt": REPOSITORY / "docs" / "licenses" / "Bravura-OFL.txt",
    "Salamander-Piano-README.txt": REPOSITORY / "docs" / "licenses" / "Salamander-Piano-README.txt",
}


PACKAGE = REPOSITORY / "dist" / "midirep.ankiaddon"


def build(version: str | None = None) -> None:
    """Write the package. `version` replaces the one in manifest.json, for releases."""
    target = PACKAGE
    target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(ADDON_SOURCE.rglob("*")):
            if path.is_dir() or "__pycache__" in path.parts or path.name in EXCLUDED_NAMES:
                continue
            if version is not None and path.name == "manifest.json":
                manifest = json.loads(path.read_text())
                manifest["human_version"] = version
                archive.writestr("manifest.json", json.dumps(manifest, indent=4) + "\n")
                continue
            # Anki expects the add-on's files at the top of the archive, not in a folder.
            archive.write(path, path.relative_to(ADDON_SOURCE).as_posix())
        for name, path in LICENSES.items():
            archive.write(path, name)
    print(f"wrote {target.relative_to(REPOSITORY)}")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else None)
