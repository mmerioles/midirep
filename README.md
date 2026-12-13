<h1 align="center">midirep</h1>

<p align="center">answer anki flashcards by playing a midi keyboard</p>

midirep is an Anki add-on that shows a note or chord on a staff, listens to your MIDI keyboard, and tells you whether you played it right.

## Setup

```sh
make setup
make run
```

## Usage

Open the demo deck from Tools → midirep → Add demo deck, start reviewing, and play what the card shows.

```text
card shows a note on the staff  →  you play it  →  green or red feedback  →  answer is revealed  →  you grade it
```

## Publishing

Create an AnkiWeb account at ankiweb.net well ahead of time: new accounts cannot upload add-ons for an unpublished waiting period. Until then, share the file from a GitHub release.

```text
1. check      make test && make lint && make e2e
2. version    set human_version in src/midirep/manifest.json and version in pyproject.toml, commit
3. tag        git tag v0.1.0 && git push origin main v0.1.0
4. download   GitHub builds midirep.ankiaddon and attaches it to the v0.1.0 release
5. try it     in a fresh Anki profile: Tools → Add-ons → Install from file, then restart
6. ankiweb    ankiweb.net/shared/addons → Upload
                title         one line, under 80 characters
                support page  https://github.com/mmerioles/midirep/issues
                description   Markdown: what it does, which systems it works on, "License: MIT"
                branch        min version 23.10, max version empty, the downloaded file
7. code       AnkiWeb shows a numeric code for the add-on; add it to this README
```

People install it from Tools → Add-ons → Get Add-ons with the code, or by opening the `.ankiaddon` file from the release. To publish an update, repeat steps 1 to 5 with the next version, then upload the new file at ankiweb.net/shared/mine → Update; users keep their settings.
