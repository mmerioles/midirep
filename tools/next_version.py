"""Print the version the next release should have.

Every push to main is released. The version in manifest.json is used when it is ahead
of the newest release tag, which is how a new major or minor version starts. Otherwise
the newest tag's last number goes up by one.
"""

from __future__ import annotations

import json
import subprocess

from anki_dev import ADDON_SOURCE, REPOSITORY

Version = tuple[int, int, int]


def parse(text: str) -> Version:
    major, minor, patch = text.removeprefix("v").split(".")
    return int(major), int(minor), int(patch)


def next_version(declared: str, tags: list[str]) -> str:
    """`declared` is the version in the manifest; `tags` are the release tags so far."""
    released = [parse(tag) for tag in tags]
    wanted = parse(declared)
    if not released or wanted > max(released):
        major, minor, patch = wanted
    else:
        major, minor, patch = max(released)
        patch += 1
    return f"{major}.{minor}.{patch}"


def main() -> None:
    manifest = json.loads((ADDON_SOURCE / "manifest.json").read_text())
    tags = subprocess.run(
        ["git", "tag", "--list", "v[0-9]*.[0-9]*.[0-9]*"],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    print(next_version(manifest["human_version"], tags))


if __name__ == "__main__":
    main()
