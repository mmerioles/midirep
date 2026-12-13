# Architecture

## What was decided, and why

### MIDI is read in Python, not in the card's web page

Anki draws cards in a QtWebEngine web view, and browsers have a Web MIDI API, so the
first idea was to read MIDI in the card with no Python at all. It does not work:
`navigator.requestMIDIAccess()` exists in Anki 26.11's web view (Qt 6.12) but is rejected
with `NotAllowedError`, and Qt never raises a permission request that the add-on could
grant. This was tried directly; it matches Qt's own bug tracker (QTBUG-78128).

So MIDI is read in Anki's Python process and the results are pushed into the card.

### The operating system's MIDI API is called with ctypes

An Anki add-on cannot install Python packages for its users. A compiled MIDI library such
as python-rtmidi would have to be bundled as a separate binary for every operating system,
processor and Python version Anki has shipped with.

Instead each backend uses what its operating system and Python already provide, so the
add-on has no dependencies and no install step. The cost is one backend to write per
system. A backend is five methods (`Backend` in `midi/devices.py`).

| System | Backend | How it hears about devices |
| --- | --- | --- |
| macOS | `midi/coremidi.py`: the CoreMIDI framework through `ctypes` | CoreMIDI calls back |
| Windows | `midi/winmm.py`: `winmm.dll` through `ctypes` | compares the list every 2 s |
| Linux | `midi/alsa.py`: reads the raw MIDI files `/dev/snd/midiC*D*` | compares the list every 2 s |

Windows and the Linux device files have no way to announce a change that the add-on can
reach without a window message loop or extra libraries, so `midi/watcher.py` compares the
device list on a background thread. That is the only polling in the add-on.

Known limits: on Windows a MIDI input can be opened by one program at a time. On Linux
only hardware ports are seen, not ports that exist only inside JACK or PipeWire, and a
port held by another program may be busy.

### Answers are judged in Python, and Python draws the notation

The card template contains only a placeholder, `<div id="midirep"></div>`. Anki's
`card_will_show` hook lets the add-on rewrite a card's HTML before it is shown, and there
the placeholder is replaced with an SVG staff and the feedback area. While the user plays,
the feedback area is replaced with one small `web.eval` call.

This keeps all logic in one language, where it is unit tested, and leaves no JavaScript to
maintain. The cost is that cards need the add-on to show notation: on a phone they show the
prompt, and the notes as text on the back.

The staff is drawn by `notation.py` rather than a notation library. Cards need one chord of
whole notes with clefs, accidentals and ledger lines, which is about 200 lines. The glyph
shapes come from the Bravura font (SIL Open Font License, `docs/licenses/`), copied into
`glyphs.py` as SVG paths by `tools/extract_glyphs.py`.

### Sound is recorded piano, played in the page

Pressed keys sound through Web Audio in the web view (`sound.py`), using recordings of a
real grand piano: the Salamander Grand Piano by Alexander Holm (CC-BY 3.0,
`docs/licenses/`). One recording every six semitones is shipped, about 1 MB in all; a key
between two recordings replays the nearer one slightly faster or slower. Anki serves the
files to the page from the add-on's folder. A released key fades over a few hundredths of
a second, like a damper, which is what keeps the release free of clicks.

An earlier version synthesized the tone, which needed no files but did not sound like a
piano and clicked on release.

### Anki does all the scheduling

The add-on never touches intervals or the review log. To grade, it calls the same reviewer
method as Anki's answer buttons, so FSRS, undo, leeches and sync behave as usual.

### Other projects looked at

No existing Anki add-on that takes MIDI input was found. Standalone sight-reading web apps
(for example ftrain/sightreading and huytd/sightread) use Web MIDI in a normal browser,
which is the route that is closed inside Anki.

## How a key press travels

```text
keyboard ─► system thread ───► Qt signal ─► Anki's main thread
                                              │
              midi/<backend>.py               ▼
                                    messages.MidiParser      bytes → note on / note off
                                              ▼
                                    controller.Controller    which card, which phase, timers
                                              ▼
                                    evaluator.Evaluator      right, wrong, partial
                                              ▼
                        render.live_html ─► reviewer web view    feedback
                        reviewer._showAnswer / _answerCard       reveal, grade
```

A backend's callback runs on a thread that is not Anki's. It only copies the bytes and emits a Qt
signal, which Qt delivers on Anki's main thread. Everything after that is single-threaded.

## Modules

| Module | Job | Needs Anki |
| --- | --- | --- |
| `pitch.py` | Note names ↔ MIDI numbers and staff positions | no |
| `messages.py` | MIDI bytes → note events; ignores everything else | no |
| `evaluator.py` | Judges the playing for one showing of one card | no |
| `card.py` | Reads a card's requirements from its note's fields | no |
| `settings.py` | Validates the add-on's settings | no |
| `controller.py` | One review at a time: reveal, grade, timers, exactly-once | no |
| `notation.py`, `glyphs.py` | Draws the staff as SVG | no |
| `render.py` | The HTML put into a card | no |
| `sound.py`, `sounds/` | The JavaScript that plays a key's sound, and the recordings | no |
| `free_play.py` | The free-play window | yes |
| `midi/devices.py` | Stays connected to one device as devices come and go | no |
| `midi/coremidi.py`, `midi/winmm.py`, `midi/alsa.py` | macOS, Windows and Linux backends | no |
| `midi/watcher.py` | Notices device changes where the system does not announce them | no |
| `midi/simulated.py` | A backend driven from code, for tests | no |
| `notetype.py` | The note type and the demo deck | collection only |
| `anki_addon.py` | Hooks, the reviewer, the menu, thread hand-off | yes |
| `settings_dialog.py` | The settings window | yes |

`controller.py` reaches Anki only through a four-method `ReviewerPort`, so the tests drive
it with a fake reviewer.

## Rules the evaluator follows

- An attempt starts with the first key pressed from silence and ends when all keys are up.
- An attempt is at most one mistake, however many wrong keys or repeated events it has.
- A chord is right when exactly the expected keys are down and the first and last were
  pressed within the chord tolerance. A single note is a chord of one.
- With pitch-class matching, octaves are ignored and notes may be doubled.
- Keys that were already down when the card appeared are ignored until released.
- If the device disappears, its held keys are forgotten without counting a mistake.

## Rules the controller follows

- Each showing of a card gets a number. Timers carry the number they were started with and
  do nothing if it is no longer current, so a late timer cannot reveal or grade another card.
- A showing is graded at most once, whether by a timer, a bound key or Anki's own buttons.
- Cards whose note type lacks the fields `Notes`, `Clef` and `Mode` are never touched.
- With automatic grading on, the answer side holds a pending grade: first try Good, second
  Hard, later or not answered Again. A fresh key press submits it, or a timer does. Keys
  still held from answering do not count as that press.
- New settings apply from the next card.

## Room for later

- **Inversions, scales, intervals, sequences, rhythm:** a new `Mode` value and a new
  evaluator class with the same `note_on` / `note_off` / `feedback` shape. Note times are
  already passed in.
- **Ear training:** the prompt is ordinary card HTML, so it can hold Anki audio.
- **MusicXML import, generated decks:** write notes with the fields above; `notetype.py`
  shows how.
- **Statistics:** `Feedback.mistakes` is known when a card is graded and could be stored.
