"""الأصوات: النطق، والاختيار، وSSML، ومعالجة الصوت، وصفحة المقارنة. الصوت هنا مصنوع، والمزودين المدفوعين ما ينطلبون."""
import json

import numpy as np
import pytest
from xml.etree import ElementTree

from padel import config, voice, voices
from padel.clip import sound as S


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    for k in ("AZURE_SPEECH_KEY", "ELEVENLABS_API_KEY", "OPENAI_API_KEY", "PADEL_VOICE", "PADEL_VOICE_PROVIDER"):
        monkeypatch.delenv(k, raising=False)
    return tmp_path


def test_pronounce_only_changes_what_is_spoken(data):
    assert voices.sound("البانديخا والفولي") == "البَانْدِيخَا والفُولِي"
    assert voices.sound("مفلوبك") == "مفلوبك"                       # كلمة ثانية فيها نفس الحروف
    (data / "pronounce.json").write_text(json.dumps({"كروس": "كْرُوس", "azure": {"لوب": "لووب"}}), encoding="utf-8")
    assert voices.sound("كروس لوب", "azure") == "كْرُوس لووب"
    assert voices.sound("سماش، لوب.") == "سْمَاش، لُوب."             # الفاصلة العربية بعد الكلمة ما تمنع التبديل


def test_studio_gets_english_words_in_english_letters():
    from padel.studio.swap import swap

    w = voices.words("studio")
    assert swap("سوّ سبليت ستيب، والسماش ثم فولي باك هاند.", w) == "سوّ split step، وال smash ثم volley backhand."
    assert "بَانْدِيخَا" in swap("العبها بانديخا، وبلوب", w) and swap("العبها وبلوب", w) == "العبها وب lob"
    assert swap("مفلوبك وملوبه", w) == "مفلوبك وملوبه" and voices.sound("لوب", "studio") == "لوب"       # يتبدل داخل الاستوديو


def test_choice_is_saved_and_never_leaves_a_silent_film(data, monkeypatch):
    assert voices.chosen() == voices.LIGHT
    voices.choose("light-4")
    assert voices.chosen() == "light-4"
    with pytest.raises(RuntimeError):
        voices.choose("azure-hamed")                                  # بدون مفتاح
    with pytest.raises(KeyError):
        voices.choose("nope")
    (data / "voice.json").write_text('{"voice": "openai"}')
    assert voices.chosen() == voices.LIGHT


def test_paid_voices_need_the_owners_key(data, monkeypatch):
    monkeypatch.setattr(voices, "_post", lambda *a: pytest.fail("طلب مدفوع بدون مفتاح"))
    for i in ("azure-hamed", "eleven", "openai"):
        with pytest.raises(RuntimeError):
            voices.say("هلا", "ar", i)
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    with pytest.raises(ValueError):
        voices.say("ه" * 1300, "ar", "openai")


def test_ssml_is_valid_and_escaped():
    x = ElementTree.fromstring(voices.ssml("خفف، وجهز. <b> & بعدها", "ar-SA-HamedNeural"))
    assert len(list(x.iter("{http://www.w3.org/2001/10/synthesis}break"))) == 2 and "<b> &" in "".join(x.itertext())


def test_speak_uses_the_chosen_voice(data, monkeypatch):
    used = []
    monkeypatch.setitem(voices.HOW, "supertonic", lambda v, t, l: (used.append((v["voice"], t)) or np.zeros(4800, np.float32), 48000))
    voices.choose("light-4")
    assert len(voice.speak("لوب")) == 4410 and used == [("M4", "لُوب")]


def talk(n=2.0, rate=44100):
    t = np.arange(int(n * rate)) / rate
    return (0.1 * np.sin(2 * np.pi * 180 * t) * (np.sin(2 * np.pi * 3 * t) > -0.5)).astype(np.float32)


def test_polish_reaches_the_loudness_without_clipping():
    y = S.polish(np.r_[np.zeros(30000, np.float32), talk(), np.zeros(44100, np.float32), talk(), np.zeros(30000, np.float32)], 44100)
    m = S.loud(y)
    assert abs(float(m["input_i"]) - S.LUFS) < 0.7 and float(m["input_tp"]) < -1.4
    assert 4.0 < len(y) / S.RATE < 4.7                                # السكتة الطويلة قصرت، والكلام ما تسرع


def test_court_goes_down_under_the_voice_and_comes_back():
    r = S.RATE
    court = (np.random.default_rng(0).normal(size=6 * r) * 0.05).astype(np.float32)
    v = np.zeros(6 * r, np.float32)
    v[2 * r:4 * r] = S.polish(talk(2.4), 44100)[:2 * r]
    f = np.fft.rfftfreq(r // 2, 1 / r) > 4000                          # فوق صوت الكلام المصنوع، فما يبقى إلا الملعب
    hiss = lambda x: np.sqrt((np.abs(np.fft.rfft(x[:r // 2]))[f] ** 2).mean())
    y = S.mix(v, court)
    assert hiss(y[int(2.8 * r):]) < 0.6 * hiss(y[int(0.5 * r):]) and hiss(y[int(5.3 * r):]) > 0.8 * hiss(y[int(0.5 * r):])


def test_page_lets_the_owner_pick(data, monkeypatch):
    from fastapi.testclient import TestClient
    from web.app import create_app

    c = TestClient(create_app(start_worker=False, with_accounts=False))
    h = c.get("/voices").text
    assert "AZURE_SPEECH_KEY" in h and "ElevenLabs" in h and "/voices/choose" in h
    assert c.post("/voices/choose", data={"voice": "light-4"}, follow_redirects=False).status_code == 303 and voices.chosen() == "light-4"
    assert c.post("/voices/choose", data={"voice": "openai"}).status_code == 422
    assert c.get("/voices/light-4/script.wav").status_code == 404 and c.get("/voices/..%2F/script.wav").status_code == 404


def test_page_is_for_the_owner_only(data, monkeypatch):
    from fastapi.testclient import TestClient
    from web.app import create_app

    monkeypatch.setenv("PADEL_ADMIN", "")
    c = TestClient(create_app(start_worker=False, with_accounts=True))
    assert "/voices/choose" not in c.get("/voices").text
    c.post("/voices/choose", data={"voice": "light-4"})
    assert voices.chosen() == voices.LIGHT
