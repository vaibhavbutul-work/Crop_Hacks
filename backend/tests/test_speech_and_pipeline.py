import io

import pytest

from paala import blobs, notify, speech, village


class FakePolly:
    calls = 0

    def synthesize_speech(self, **kw):
        FakePolly.calls += 1
        assert kw["VoiceId"] == "Kajal" and kw["LanguageCode"] == "hi-IN"
        return {"AudioStream": io.BytesIO(b"ID3fake-mp3")}


def test_speak_hindi_and_cache(tmp_path):
    blobs.set_blobs(blobs.LocalBlobs(tmp_path / "b"))
    try:
        FakePolly.calls = 0
        assert speech.speak("पाला आ रहा है", "hi", FakePolly()) == b"ID3fake-mp3"
        assert speech.speak("पाला आ रहा है", "hi", FakePolly()) == b"ID3fake-mp3"
        assert FakePolly.calls == 1  # second time comes from the cache
        with pytest.raises(speech.NoVoice):
            speech.speak("hello", "ta", FakePolly())
        with pytest.raises(ValueError):
            speech.speak("  ", "hi", FakePolly())
    finally:
        blobs.set_blobs(None)


def test_pipeline_steps(monkeypatch):
    g1 = village.create_group({"village": "A", "volunteer": "S", "lat": 27.6, "lon": 75.1, "lang": "hi"})
    g2 = village.create_group({"village": "B", "volunteer": "T", "lat": 29.1, "lon": 75.7, "lang": "hi"})
    listed = notify.list_groups()
    assert sorted(x["code"] for x in listed["groups"]) == sorted([g1["code"], g2["code"]])
    monkeypatch.setattr(notify, "notify_group", lambda code: {"night_of": "2027-01-10", "messages": [
        {"deliveries": [{"status": "sent"}]}, {"deliveries": []}]})
    assert notify.notify_one({"code": g1["code"]}) == {"group": g1["code"], "night_of": "2027-01-10", "messages": 2, "sent": 1}
