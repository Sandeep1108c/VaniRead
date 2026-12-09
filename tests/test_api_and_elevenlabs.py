import json
import pytest
import httpx
from fastapi.testclient import TestClient

from app import main as app_main
from vaniread.elevenlabs_client import ElevenLabsClient, ElevenLabsError, QuotaGuard
from vaniread.schemas import AudioEvent, WordToken


@pytest.mark.anyio
async def test_transcribe_defaults_keyterms_to_none():
    captured_bodies: list[bytes] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_bodies.append(request.content)
        return httpx.Response(
            200,
            json={
                "text": "Hello green earth today",
                "words": [
                    {"text": "Hello", "start": 0.1, "end": 0.4, "type": "word"},
                    {"text": "green", "start": 0.5, "end": 0.8, "type": "word"},
                ],
            },
        )

    client = ElevenLabsClient(api_key="test-key", transport=httpx.MockTransport(handler))
    words, _, _, model_used, _ = await client.transcribe_audio(b"RIFFfake", filename="a.wav")
    assert model_used == "scribe_v2"
    assert len(words) == 2
    raw_body = captured_bodies[0].decode("latin1")
    assert 'name="keyterms"' not in raw_body
    assert "scribe_v2" in raw_body


@pytest.mark.anyio
async def test_transcribe_falls_back_from_scribe_v2_to_scribe_v1():
    seen_models: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = request.content.decode("latin1")
        if "scribe_v2" in body:
            seen_models.append("scribe_v2")
            return httpx.Response(422, json={"detail": "model scribe_v2 unavailable"})
        seen_models.append("scribe_v1")
        return httpx.Response(
            200,
            json={
                "text": "Fallback ok",
                "words": [{"text": "Fallback", "start": 0.0, "end": 0.4, "type": "word"}],
            },
        )

    client = ElevenLabsClient(api_key="test-key", transport=httpx.MockTransport(handler))
    words, _, _, model_used, _ = await client.transcribe_audio(b"audio")
    assert seen_models == ["scribe_v2", "scribe_v1"]
    assert model_used == "scribe_v1"
    assert words[0].word == "Fallback"


@pytest.mark.anyio
async def test_synthesize_falls_back_to_multilingual_v2():
    models_seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content.decode("utf-8"))
        models_seen.append(payload["model_id"])
        if payload["model_id"] == "eleven_flash_v2_5":
            return httpx.Response(404, json={"detail": "not found"})
        return httpx.Response(200, content=b"ID3fakemp3bytes")

    client = ElevenLabsClient(api_key="test-key", transport=httpx.MockTransport(handler))
    mp3, model_used = await client.synthesize_speech("Repeat after me: green valley.")
    assert model_used == "eleven_multilingual_v2"
    assert mp3 == b"ID3fakemp3bytes"
    assert "eleven_flash_v2_5" in models_seen


def test_quota_guard_enforces_ip_and_daily_caps():
    guard = QuotaGuard(per_ip_hourly=2, daily_cap=3)
    guard.check_and_record("1.2.3.4", now_ts=1000.0)
    guard.check_and_record("1.2.3.4", now_ts=1001.0)
    with pytest.raises(ElevenLabsError) as exc_ip:
        guard.check_and_record("1.2.3.4", now_ts=1002.0)
    assert exc_ip.value.status_code == 429

    # Different IP hits daily cap (2 used + 1 = 3, 4th fails)
    guard.check_and_record("5.6.7.8", now_ts=1003.0)
    with pytest.raises(ElevenLabsError) as exc_daily:
        guard.check_and_record("9.9.9.9", now_ts=1004.0)
    assert exc_daily.value.status_code == 429


def test_health_passages_and_samples_endpoints():
    with TestClient(app_main.app) as client:
        r_home = client.get("/")
        assert r_home.status_code == 200
        assert "VaniRead" in r_home.text

        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        h = r_health.json()
        assert h["team"] == "Zero"
        assert h["project"] == "VaniRead"

        r_pass = client.get("/api/passages")
        assert r_pass.status_code == 200
        passages = r_pass.json()
        assert len(passages) == 8
        assert len(client.get("/api/passages?language=en").json()) == 3

        r_samp = client.get("/api/samples")
        assert r_samp.status_code == 200


class _FakeElevenLabsClient:
    is_configured = True

    async def transcribe_audio(self, **kwargs):
        words = [
            WordToken(word="The", start=0.1, end=0.3),
            WordToken(word="bright", start=0.4, end=0.7),
            WordToken(word="river", start=2.1, end=2.5),  # > 1.2s gap
            WordToken(word="flows", start=2.6, end=3.0),
            WordToken(word="far", start=3.1, end=3.5),  # sub for near
        ]
        return words, [AudioEvent(text="[breath]", start=1.5, end=1.8)], "The bright river flows far", "scribe_v2", {}

    async def synthesize_speech(self, **kwargs):
        return b"ID3MOCKMP3", "eleven_flash_v2_5"


def test_evaluate_custom_passage_and_coach_audio(monkeypatch):
    monkeypatch.setattr(app_main, "get_elevenlabs_client", lambda: _FakeElevenLabsClient())
    monkeypatch.setattr(app_main, "_quota_guard", QuotaGuard(per_ip_hourly=50, daily_cap=50))

    with TestClient(app_main.app) as client:
        res = client.post(
            "/api/evaluate",
            data={"custom_text": "The bright river flows near", "custom_title": "Test Poem"},
            files={"audio": ("clip.webm", b"fake-audio-bytes", "audio/webm")},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["passage_id"] == "custom"
        assert body["stt_model_used"] == "scribe_v2"
        assert body["keyterms_used"] is None
        assert body["hesitated_count"] == 1
        assert body["substituted_count"] == 1
        assert body["words_correct"] == 4

        tts_res = client.post("/api/coach-audio", json={"coach_script": body["coach_script"], "speed": 0.88})
        assert tts_res.status_code == 200
        assert tts_res.headers["content-type"] == "audio/mpeg"
        assert tts_res.content == b"ID3MOCKMP3"


def test_missing_api_key_returns_clean_503(monkeypatch):
    no_key_client = ElevenLabsClient(api_key="")
    monkeypatch.setattr(app_main, "get_elevenlabs_client", lambda: no_key_client)

    with TestClient(app_main.app) as client:
        res = client.post(
            "/api/evaluate",
            data={"passage_id": "g2-market-morning"},
            files={"audio": ("clip.webm", b"fake-audio", "audio/webm")},
        )
        assert res.status_code == 503
        assert "ELEVENLABS_API_KEY" in res.json()["detail"]


def test_short_custom_passage_returns_400():
    with TestClient(app_main.app) as client:
        res = client.post(
            "/api/evaluate",
            data={"custom_text": "Too short"},
            files={"audio": ("clip.webm", b"fake-audio", "audio/webm")},
        )
        assert res.status_code == 400

