from __future__ import annotations

from midirep.messages import MidiParser, NoteEvent


def test_note_on_and_note_off() -> None:
    parser = MidiParser()
    assert parser.feed(bytes([0x90, 60, 100])) == [NoteEvent(60, True)]
    assert parser.feed(bytes([0x80, 60, 0])) == [NoteEvent(60, False)]


def test_note_on_with_velocity_zero_is_a_note_off() -> None:
    assert MidiParser().feed(bytes([0x90, 60, 0])) == [NoteEvent(60, False)]


def test_any_channel_is_accepted() -> None:
    assert MidiParser().feed(bytes([0x95, 60, 100, 0x8F, 60, 0])) == [
        NoteEvent(60, True),
        NoteEvent(60, False),
    ]


def test_several_messages_in_one_packet_keep_their_order() -> None:
    packet = bytes([0x90, 60, 90, 0x90, 64, 90, 0xB0, 64, 127, 0x80, 60, 0])
    assert MidiParser().feed(packet) == [
        NoteEvent(60, True),
        NoteEvent(64, True),
        NoteEvent(60, False),
    ]


def test_running_status_reuses_the_last_status_byte() -> None:
    assert MidiParser().feed(bytes([0x90, 60, 90, 64, 90, 60, 0])) == [
        NoteEvent(60, True),
        NoteEvent(64, True),
        NoteEvent(60, False),
    ]


def test_a_message_split_across_packets_is_joined() -> None:
    parser = MidiParser()
    assert parser.feed(bytes([0x90, 60])) == []
    assert parser.feed(bytes([100])) == [NoteEvent(60, True)]


def test_messages_that_are_not_notes_are_ignored() -> None:
    other = bytes(
        [0xB0, 64, 127]  # sustain pedal
        + [0xE0, 0, 64]  # pitch bend
        + [0xC0, 5]  # program change
        + [0xD0, 40]  # channel pressure
        + [0xA0, 60, 40]  # key pressure
        + [0xF0, 1, 2, 3, 0xF7]  # system exclusive
    )
    assert MidiParser().feed(other) == []


def test_clock_bytes_inside_a_message_do_not_break_it() -> None:
    assert MidiParser().feed(bytes([0x90, 0xF8, 60, 0xFE, 100])) == [NoteEvent(60, True)]


def test_data_after_system_exclusive_is_not_mistaken_for_notes() -> None:
    assert MidiParser().feed(bytes([0x90, 60, 90, 0xF0, 1, 2, 0xF7, 61, 90])) == [
        NoteEvent(60, True)
    ]


def test_the_force_of_a_key_press_is_kept() -> None:
    (event,) = MidiParser().feed(bytes([0x90, 60, 37]))
    assert event.velocity == 37
