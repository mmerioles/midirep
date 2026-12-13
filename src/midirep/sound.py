"""Piano sound for pressed keys, played in a web page with Web Audio.

The sound is recordings of a Yamaha C5 grand: the Salamander Grand Piano by Alexander
Holm, CC-BY 3.0 (docs/licenses/Salamander-Piano-README.txt). One recording every six
semitones is shipped; the keys in between replay the nearest one slightly faster or slower.
"""

from __future__ import annotations

import json

# MIDI numbers of the keys that have a recording, which are also the file names.
SAMPLED_KEYS = (21, 27, 33, 39, 45, 51, 57, 63, 69, 75, 81, 87, 93, 99, 105, 108)

# `midirepPiano(context)` builds the instrument on any audio context, so that the same
# code can be run on an offline context and its output inspected.
_PIANO = """
window.midirepPiano = window.midirepPiano || function (context, buffers) {
  // The recordings are quiet, so they are turned up, and a limiter catches the
  // peaks of a loud chord before they can distort.
  var output = context.createGain();
  output.gain.value = 2;
  var limiter = context.createDynamicsCompressor();
  limiter.threshold.value = -8;
  limiter.knee.value = 6;
  limiter.ratio.value = 12;
  limiter.attack.value = 0.003;
  limiter.release.value = 0.25;
  output.connect(limiter);
  limiter.connect(context.destination);
  var voices = {};
  function nearest(note) {
    var best = null;
    Object.keys(buffers).forEach(function (key) {
      if (best === null || Math.abs(key - note) < Math.abs(best - note)) { best = Number(key); }
    });
    return best;
  }
  function off(note, when) {
    var voice = voices[note];
    if (!voice) { return; }
    delete voices[note];
    // Like a damper landing on the string: a quick, smooth fade. Nothing else is
    // scheduled on this gain, so the fade starts from where the sound is and cannot click.
    voice.gain.gain.setTargetAtTime(0, when, 0.07);
    voice.source.stop(when + 0.7);
  }
  function on(note, velocity, when) {
    off(note, when);
    var sample = nearest(note);
    if (sample === null) { return; }
    var source = context.createBufferSource();
    source.buffer = buffers[sample];
    source.playbackRate.value = Math.pow(2, (note - sample) / 12);
    var gain = context.createGain();
    gain.gain.value = 0.15 + 0.85 * Math.pow(velocity / 127, 1.5);
    source.connect(gain);
    gain.connect(output);
    source.start(when);
    voices[note] = {source: source, gain: gain};
  }
  return {on: on, off: off};
};
window.midirepSound = window.midirepSound || (function (folder, keys) {
  var context = new (window.AudioContext || window.webkitAudioContext)();
  var buffers = {};
  var piano = window.midirepPiano(context, buffers);
  var failed = [];
  keys.forEach(function (key) {
    fetch(folder + key + ".mp3")
      .then(function (response) {
        if (!response.ok) { throw new Error("HTTP " + response.status); }
        return response.arrayBuffer();
      })
      .then(function (data) { return context.decodeAudioData(data); })
      .then(function (buffer) { buffers[key] = buffer; })
      .catch(function (error) {
        failed.push(key);
        console.error("midirep: could not load the piano recording for key " + key, error);
      });
  });
  return {
    on: function (note, velocity) {
      context.resume();
      piano.on(note, velocity, context.currentTime);
    },
    off: function (note) { piano.off(note, context.currentTime); },
    buffers: buffers,
    status: function () {
      return {state: context.state, loaded: Object.keys(buffers).length, failed: failed.length};
    }
  };
})(%(folder)s, %(keys)s);
"""


def setup_script(sounds_url: str) -> str:
    """JavaScript that loads the piano once per page. `sounds_url` ends with a slash."""
    return _PIANO % {"folder": json.dumps(sounds_url), "keys": json.dumps(list(SAMPLED_KEYS))}


def note_script(sounds_url: str, note: int, is_on: bool, velocity: int) -> str:
    """JavaScript that starts or stops the sound of one key."""
    call = f"on({int(note)}, {int(velocity)})" if is_on else f"off({int(note)})"
    return f"{setup_script(sounds_url)}window.midirepSound.{call};"
