from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "tools"))

from next_version import next_version  # noqa: E402


def test_the_first_release_uses_the_declared_version() -> None:
    assert next_version("0.1.0", []) == "0.1.0"


def test_a_declared_version_ahead_of_the_tags_is_used_as_it_is() -> None:
    assert next_version("0.4.0", ["v0.3.0", "v0.3.7"]) == "0.4.0"


def test_otherwise_the_last_number_of_the_newest_tag_goes_up() -> None:
    assert next_version("0.3.1", ["v0.3.0", "v0.3.1"]) == "0.3.2"
    assert next_version("0.3.0", ["v0.3.9", "v0.3.10", "v0.2.0"]) == "0.3.11"
