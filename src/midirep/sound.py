"""A piano-like sound for pressed keys, made in the card's web page with Web Audio.

The tone is synthesized, not sampled: a struck-string shape (bright attack, harmonics
that fade, long decay) is close enough to hear which note was played and keeps the
add-on free of sound files.
"""

from __future__ import annotations

# Defined once per page; every later call finds it in place.
_SYNTH = """
window.midirepSound = window.midirepSound || (function () {
  var context = new (window.AudioContext || window.webkitAudioContext)();
  var output = context.createDynamicsCompressor();
  output.connect(context.destination);
  var wave = context.createPeriodicWave(
    new Float32Array([0, 1, 0.55, 0.3, 0.18, 0.1, 0.06, 0.03]),
    new Float32Array(8)
  );
  var voices = {};
  function off(note) {
    var voice = voices[note];
    if (!voice) { return; }
    delete voices[note];
    var now = context.currentTime;
    voice.gain.gain.cancelScheduledValues(now);
    voice.gain.gain.setTargetAtTime(0, now, 0.06);
    voice.oscillator.stop(now + 0.5);
  }
  function on(note) {
    off(note);
    context.resume();
    var now = context.currentTime;
    var frequency = 440 * Math.pow(2, (note - 69) / 12);
    // Low strings ring for seconds, high ones die quickly.
    var ring = Math.max(0.8, 5 - (note - 21) / 18);
    var oscillator = context.createOscillator();
    oscillator.setPeriodicWave(wave);
    oscillator.frequency.value = frequency;
    var filter = context.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.setValueAtTime(Math.min(frequency * 10, 14000), now);
    filter.frequency.exponentialRampToValueAtTime(Math.min(frequency * 2.5, 14000), now + ring / 2);
    var gain = context.createGain();
    gain.gain.setValueAtTime(0, now);
    gain.gain.linearRampToValueAtTime(0.5, now + 0.004);
    gain.gain.exponentialRampToValueAtTime(0.15, now + 0.25);
    gain.gain.exponentialRampToValueAtTime(0.001, now + ring);
    oscillator.connect(filter);
    filter.connect(gain);
    gain.connect(output);
    oscillator.start(now);
    oscillator.stop(now + ring + 0.1);
    voices[note] = {oscillator: oscillator, gain: gain};
  }
  return {on: on, off: off, state: function () { return context.state; }};
})();
"""


def note_script(note: int, is_on: bool) -> str:
    """JavaScript that starts or stops the sound of one key."""
    return f"{_SYNTH}window.midirepSound.{'on' if is_on else 'off'}({int(note)});"
