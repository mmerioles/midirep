.PHONY: setup run test lint package deck e2e smoke

setup:
	uv sync

run:
	uv run python tools/run_anki.py

test:
	uv run pytest

lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy

package:
	uv run python tools/package.py

deck:
	uv run python tools/demo_deck.py

e2e:
	uv run python tools/e2e.py e2e

smoke:
	uv run python tools/e2e.py smoke
