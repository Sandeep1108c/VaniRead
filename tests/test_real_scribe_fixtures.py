from fastapi.testclient import TestClient

from app.main import app
from vaniread.samples import evaluate_cached_sample, list_cached_samples, load_recall_report


def test_three_cached_real_scribe_samples_present():
    samples = list_cached_samples()
    ids = {s.id for s in samples}
    assert {"sim-tier-a-fluent", "sim-tier-a-hesitant-miscues", "sim-tier-b-miscues-repeat"} <= ids
    for s in samples:
        assert s.audio_available is True
        assert s.cached_coach_available is True
        assert s.stt_model_used == "scribe_v2"
        assert s.tts_model_used == "eleven_flash_v2_5"


def test_real_fluent_baseline_high_accuracy():
    res = evaluate_cached_sample("sim-tier-a-fluent")
    assert res is not None
    assert res.accuracy_pct == 100.0
    assert res.wcpm > 100.0
    assert res.substituted_count == 0
    assert res.omitted_count == 0
    assert res.insufficient_sample is False


def test_real_hesitant_and_miscue_fixtures_trigger_echo_coach():
    res_a = evaluate_cached_sample("sim-tier-a-hesitant-miscues")
    assert res_a is not None
    assert res_a.omitted_count >= 1
    assert any(aw.expected_norm == "three" and aw.status == "OMITTED" for aw in res_a.aligned_words)
    assert len(res_a.flagged_phrases) >= 1
    assert "repeat after me" in res_a.coach_script.lower()

    res_b = evaluate_cached_sample("sim-tier-b-miscues-repeat")
    assert res_b is not None
    assert res_b.self_repeat_count >= 1
    assert any(aw.expected_norm == "banyan" and aw.status == "SUBSTITUTED" for aw in res_b.aligned_words)
    assert any(aw.expected_norm == "cool" and aw.status == "OMITTED" for aw in res_b.aligned_words)
    assert len(res_b.flagged_phrases) >= 1


def test_cached_sample_api_endpoints_and_recall_report():
    with TestClient(app) as client:
        for sid in ("sim-tier-a-fluent", "sim-tier-a-hesitant-miscues", "sim-tier-b-miscues-repeat"):
            r_eval = client.post(f"/api/samples/{sid}/evaluate")
            assert r_eval.status_code == 200
            assert "(cached real capture)" in r_eval.json()["stt_model_used"]

            r_aud = client.get(f"/api/samples/{sid}/audio")
            assert r_aud.status_code == 200
            assert len(r_aud.content) > 10000

            r_coach = client.get(f"/api/samples/{sid}/coach-audio")
            assert r_coach.status_code == 200
            assert r_coach.headers["content-type"].startswith("audio/mpeg")
            assert len(r_coach.content) > 5000

        r_rec = client.get("/api/recall-report")
        assert r_rec.status_code == 200
        body = r_rec.json()
        assert body["available"] is True
        assert body["clips_evaluated"] == 6
        assert load_recall_report() is not None
