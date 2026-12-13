# Contributing

Thank you for helping. Small, focused changes are easiest to review.

## Getting started

You need [uv](https://docs.astral.sh/uv/) and `make`. uv installs the right Python and a
real Anki into `.venv`; nothing touches your own Anki.

```sh
make setup
make test
make lint
make run      # Anki with the add-on loaded from src/, data in .anki-dev/
```

On macOS, `uv run python tools/virtual_keyboard.py` gives you a software MIDI keyboard to
type notes into, and `make e2e` reviews the demo deck in a real Anki by itself.

## Where things go

Read [ARCHITECTURE.md](ARCHITECTURE.md) first. The short version:

- Anything that can be decided without Anki goes in a module that does not import Anki, with
  unit tests. Only `anki_addon.py` and `settings_dialog.py` import `aqt`.
- The add-on has no runtime dependencies. Please open an issue before proposing one.
- The add-on must run on the Python inside older Anki releases, so `src/` keeps to
  Python 3.9 syntax. ruff checks this.

## Before you open a pull request

- `make test` and `make lint` pass.
- A bug fix comes with a test that fails without it.
- If you changed how reviews are revealed or graded, run `make e2e` on a Mac, or say that
  you could not.
- If you tried something with a physical keyboard, say which one and on which system, and
  tick it off in [TESTING.md](TESTING.md).
- Commits follow [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/):
  `fix(midi): ignore active sensing`.

## Adding a MIDI backend for Windows or Linux

Implement the `Backend` protocol in `src/midirep/midi/devices.py` and return it from
`system_backend`. Use what the operating system and Python already provide (`ctypes`), so
that users still install nothing. Callbacks may arrive on any thread: the add-on moves them
to Anki's main thread for you.

## Reporting a bug

Include your operating system, Anki version (Help → About), keyboard model, and what the
connection line on the card says.
