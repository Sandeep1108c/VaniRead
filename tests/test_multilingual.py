import json
import httpx
import pytest
from fastapi.testclient import TestClient

from app import main as app_main
from vaniread.aligner import align_reading, normalize_word, tokenize_expected
from vaniread.elevenlabs_client import ElevenLabsClient, QuotaGuard
from vaniread.schemas import WordToken


def test_unicode_normalization_across_indic_and_european_scripts():
    assert normalize_word("¿Cómo?") == "cómo"
    assert normalize_word("«française»") == "française"
    assert normalize_word("Straße!") == "strasse"
    assert normalize_word("बनाई।") == "बनाई"
    assert normalize_word("కమ్ముకున్నాయి.") == "కమ్ముకున్నాయి"


def test_hindi_alignment_and_devanagari_purna_viram_pause():
    expected = "सुबह हवा चली। मीरा ने पाठ पढ़ा।"
    # Sentence pause after "चली।" is 1.9s (< 2.2s sentence threshold -> FLUENT)
    # Followed by substitution on "पढ़ा" -> "लिखा"
    spoken = [
        WordToken(word="सुबह", start=0.0, end=0.4),
        WordToken(word="हवा", start=0.5, end=0.9),
        WordToken(word="चली।", start=1.0, end=1.4),
        WordToken(word="मीरा", start=3.3, end=3.7),  # gap = 1.9s < 2.2s sentence boundary
        WordToken(word="ने", start=3.8, end=4.0),
        WordToken(word="पाठ", start=4.1, end=4.5),
        WordToken(word="लिखा", start=4.6, end=5.0),
    ]
    res = align_reading(expected, spoken, language="hi")
    assert res.language == "hi"
    assert res.aligned_words[3].boundary_before == "sentence"
    assert res.aligned_words[3].status == "FLUENT"
    assert res.aligned_words[-1].status == "SUBSTITUTED"
    assert res.words_correct == 6
    assert "दोहराइए" in res.coach_script


def test_telugu_script_matra_preservation_and_omission():
    expected = "చల్లని గాలి వీచింది చిన్న పిల్లలు నవ్వారు"
    spoken = [
        WordToken(word="చల్లని", start=0.1, end=0.5),
        WordToken(word="వీచింది", start=0.6, end=1.1),
        WordToken(word="చిన్న", start=1.2, end=1.6),
        WordToken(word="పిల్లలు", start=1.7, end=2.2),
        WordToken(word="నవ్వారు", start=2.3, end=2.8),
    ]
    res = align_reading(expected, spoken, language="te")
    assert res.words_correct == 5
    assert res.omitted_count == 1
    assert res.aligned_words[1].status == "OMITTED"
    assert "చెప్పండి" in res.coach_script


def test_spanish_inverted_punctuation_and_native_coach():
    expected = "¿Cuántos libros nuevos llegaron hoy en la plaza?"
    spoken = [
        WordToken(word="Cuántos", start=0.0, end=0.4),
        WordToken(word="libros", start=0.5, end=0.9),
        WordToken(word="viejos", start=1.0, end=1.4),  # sub for nuevos
        WordToken(word="llegaron", start=1.5, end=1.9),
        WordToken(word="hoy", start=2.0, end=2.3),
        WordToken(word="en", start=2.4, end=2.6),
        WordToken(word="la", start=2.7, end=2.9),
        WordToken(word="plaza", start=3.0, end=3.5),
    ]
    res = align_reading(expected, spoken, language="es")
    assert res.words_correct == 7
    assert res.substituted_count == 1
    assert "repite conmigo" in res.coach_script.lower()


def test_french_and_german_accents_and_guillemets():
    toks_fr = tokenize_expected("«Bonjour!» Paul écoute la radio française.")
    assert [t.norm for t in toks_fr] == ["bonjour", "paul", "écoute", "la", "radio", "française"]
    assert toks_fr[0].trailing_boundary == "sentence"

    toks_de = tokenize_expected("Pünktlich fährt Lukas über die Straße.")
    assert [t.norm for t in toks_de] == ["pünktlich", "fährt", "lukas", "über", "die", "strasse"]


@pytest.mark.anyio
async def test_auto_detect_omits_language_code_field():
    captured: list[bytes] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request.content)
        return httpx.Response(
            200,
            json={
                "language_code": "spa",
                "text": "Hola amigos hoy",
                "words": [{"text": "Hola", "start": 0.1, "end": 0.4, "type": "word"}],
            },
        )

    client = ElevenLabsClient(api_key="test-key", transport=httpx.MockTransport(handler))
    _, _, _, _, payload = await client.transcribe_audio(b"audio", language_code=None, keyterms=None)
    raw = captured[0].decode("latin1")
    assert 'name="language_code"' not in raw
    assert payload["language_code"] == "spa"


class _FakeMultiElevenClient:
    is_configured = True

    async def transcribe_audio(self, **kwargs):
        words = [
            WordToken(word="Cada", start=0.0, end=0.3),
            WordToken(word="mañana,", start=0.4, end=0.8),
            WordToken(word="Lucía", start=0.9, end=1.3),
            WordToken(word="camina", start=1.4, end=1.8),
            WordToken(word="plaza", start=1.9, end=2.4),
        ]
        return words, [], "Cada mañana Lucía camina plaza", "scribe_v2", {"language_code": "spa"}

    async def synthesize_speech(self, **kwargs):
        return b"ID3REFMP3", "eleven_flash_v2_5"


def test_multilingual_endpoints_and_reference_audio(monkeypatch):
    monkeypatch.setattr(app_main, "get_elevenlabs_client", lambda: _FakeMultiElevenClient())
    monkeypatch.setattr(app_main, "_quota_guard", QuotaGuard(per_ip_hourly=50, daily_cap=50))

    with TestClient(app_main.app) as client:
        langs = client.get("/api/languages").json()
        codes = {x["code"] for x in langs}
        assert {"en", "hi", "te", "es", "fr", "de", "auto"} <= codes

        es_pass = client.get("/api/passages?language=es").json()
        assert len(es_pass) == 1 and es_pass[0]["language"] == "es"

        ref = client.post(
            "/api/reference-audio",
            json={"text": "Cada mañana, Lucía camina por la plaza.", "language": "es", "speed": 0.92},
        )
        assert ref.status_code == 200
        assert ref.headers["content-type"] == "audio/mpeg"
        assert ref.content == b"ID3REFMP3"

        ev = client.post(
            "/api/evaluate",
            data={"custom_text": "Cada mañana, Lucía camina por la plaza", "language": "auto"},
            files={"audio": ("es.webm", b"fake", "audio/webm")},
        )
        assert ev.status_code == 200
        data = ev.json()
        assert data["detected_language"] == "spa"
        assert data["words_correct"] == 5
        assert "repite conmigo" in data["coach_script"].lower()
