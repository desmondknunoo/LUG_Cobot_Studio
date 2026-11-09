"""The spoken-line log behind the Robot chat panel. Voice engines and audio playback are faked."""
from mycobot_studio.speech.text_to_speech import Speech


def make(tmp_path):
    s = Speech(log=lambda m: None, config_path=tmp_path / "speech.json")
    s._play = lambda wav, wait: None
    s._piper_wav = lambda text: None
    s._mms_wav = lambda text: ("kuu kɔkɔɔ", None)            # what the Twi engine would say for "red cube"
    s._ghananlp_wav = lambda text, lang: (f"<{lang}> {text}", None)
    return s


def test_twi_line_keeps_both_the_twi_and_the_english(tmp_path):
    s = make(tmp_path)
    assert s.say("red cube", "tw") == "kuu kɔkɔɔ"
    (e,) = s.said_since(0)
    assert e["spoken"] == "kuu kɔkɔɔ" and e["text"] == "red cube"
    assert e["lang"] == "tw" and e["lang_name"] == "Twi" and e["n"] == 1


def test_said_since_returns_only_new_lines_in_order(tmp_path):
    s = make(tmp_path)
    s.say("hello", "en")
    s.say("blue cube", "ee")
    assert [e["n"] for e in s.said_since(0)] == [1, 2]
    (e,) = s.said_since(1)
    assert e["lang_name"] == "Ewe" and e["spoken"] == "<ee> blue cube"
    assert s.said_since(2) == []


def test_nothing_is_logged_when_speech_is_off(tmp_path):
    s = make(tmp_path)
    s.cfg["enabled"] = False
    s.say("red cube", "tw")
    assert s.said_since(0) == []


def test_missing_voice_still_shows_the_twi_words(tmp_path):
    s = make(tmp_path)

    def broken(text):
        raise RuntimeError("MMS Twi voice missing")
    s._mms_wav = broken
    s.cfg["twi_phrases"] = {"red cube": "kuu kɔkɔɔ"}
    assert s.say("red cube", "tw") == ""                  # nothing was spoken...
    (e,) = s.said_since(0)                                 # ...but the words are there to read
    assert e["spoken"] == "kuu kɔkɔɔ" and e["voice"] is False


def test_spoken_lines_are_marked_as_voiced(tmp_path):
    s = make(tmp_path)
    s.say("red cube", "tw")
    assert s.said_since(0)[0]["voice"] is True


def test_log_is_capped(tmp_path):
    s = make(tmp_path)
    for i in range(250):
        s.say(f"line {i}", "en")
    lines = s.said_since(0)
    assert len(lines) == 200 and lines[-1]["text"] == "line 249"
