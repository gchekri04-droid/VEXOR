"""Speaking: sentence by sentence while the answer is written, without reading signs aloud."""
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import voice  # noqa: E402


def test_sentences_come_out_as_soon_as_they_end():
    s, out = voice.Sentences(), []
    for piece in ["A PLC is a small", " computer. It runs", " machines, e.g. pumps", ". Done"]:
        out.append(s.feed(piece))
    assert out == [[], ["A PLC is a small computer. "], [], ["It runs machines, e.g. pumps. "]]
    assert s.rest() == "Done"


def test_nothing_is_lost():
    text = "One sentence here. 1. First item\n2. Second item\nIs that all? Yes: it is."
    s = voice.Sentences()
    assert "".join(x for c in text for x in s.feed(c)) + s.rest() == text


def test_signs_are_not_read_aloud():
    assert voice.clean_for_speech("## Title\n- **Bold** `x` [1] [site](https://a.b)\n```py\nprint()\n```") == \
        "Title Bold x site"


@pytest.mark.skipif(not voice.IS_WINDOWS, reason="Windows speech engine")
def test_windows_speech_process_stays_open():
    v = voice.Voice()
    v._speak_windows("one", setup="$s.SetOutputToNull(); ")
    first = v._proc
    time.sleep(5)
    v._speak_windows("two")
    v.hush()
    time.sleep(1)
    assert v._proc is first and first.poll() is None, "the speech process closed by itself"
    v.close()
    first.wait(10)
