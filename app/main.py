from __future__ import annotations

from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from vaniread.aligner import align_reading
from vaniread.elevenlabs_client import ElevenLabsClient, ElevenLabsError, QuotaGuard
from vaniread.languages import get_language_spec, list_languages
from vaniread.passages import get_passage, list_passages
from vaniread.samples import (
    DATA_SAMPLES_DIR,
    evaluate_cached_sample,
    get_sample_entry,
    list_cached_samples,
    load_recall_report,
)
from vaniread.schemas import (
    CoachAudioRequest,
    EvaluationResult,
    Passage,
    ReferenceAudioRequest,
    SampleMeta,
)

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
load_dotenv(Path("/etc/secrets/.env"))

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_UPLOAD_BYTES = 12 * 1024 * 1024  # 12 MB safety ceiling

app = FastAPI(
    title="VaniRead — Multilingual Speech Practice & ElevenLabs Echo Coach",
    version="0.2.0",
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

_quota_guard = QuotaGuard()


def get_elevenlabs_client() -> ElevenLabsClient:
    return ElevenLabsClient()


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health() -> dict:
    client = get_elevenlabs_client()
    samples = list_cached_samples()
    return {
        "status": "ok",
        "team": "Zero",
        "project": "VaniRead",
        "domain": "Education",
        "multilingual_enabled": True,
        "elevenlabs_configured": client.is_configured,
        "cached_sample_count": len(samples),
        "live_calls_remaining_today": _quota_guard.remaining_today(),
        "zero_storage_policy": "In-memory voice processing only; audio discarded immediately after evaluation.",
    }


@app.get("/api/languages")
async def api_list_languages() -> list[dict]:
    return list_languages()


@app.get("/api/passages", response_model=list[Passage])
async def api_list_passages(language: Optional[str] = Query(default=None)) -> list[Passage]:
    return list_passages(language=language)


@app.get("/api/samples", response_model=list[SampleMeta])
async def api_list_samples() -> list[SampleMeta]:
    return list_cached_samples()


@app.post("/api/samples/{sample_id}/evaluate", response_model=EvaluationResult)
async def api_evaluate_sample(sample_id: str) -> EvaluationResult:
    result = evaluate_cached_sample(sample_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Cached sample '{sample_id}' not found.")
    return result


@app.get("/api/samples/{sample_id}/audio")
async def api_sample_audio(sample_id: str) -> FileResponse:
    entry = get_sample_entry(sample_id)
    if not entry or not entry.get("audio_file"):
        raise HTTPException(status_code=404, detail="Sample reading audio not found.")
    audio_path = DATA_SAMPLES_DIR / entry["audio_file"]
    if not audio_path.exists():
        raise HTTPException(status_code=404, detail="Sample audio file missing on disk.")
    suffix = audio_path.suffix.lower()
    media = "audio/wav" if suffix == ".wav" else "audio/mpeg" if suffix == ".mp3" else "audio/webm"
    return FileResponse(audio_path, media_type=media)


@app.get("/api/samples/{sample_id}/coach-audio")
async def api_sample_coach_audio(sample_id: str) -> FileResponse:
    entry = get_sample_entry(sample_id)
    if not entry or not entry.get("coach_audio_file"):
        raise HTTPException(status_code=404, detail="Cached ElevenLabs Echo Coach audio not found.")
    coach_path = DATA_SAMPLES_DIR / entry["coach_audio_file"]
    if not coach_path.exists():
        raise HTTPException(status_code=404, detail="Cached Echo Coach file missing on disk.")
    return FileResponse(coach_path, media_type="audio/mpeg")


@app.get("/api/recall-report")
async def api_recall_report() -> JSONResponse:
    report = load_recall_report()
    if report is None:
        return JSONResponse(
            {
                "available": False,
                "message": "Run scripts/build_cached_samples_and_recall.py on self-recorded clips to generate measured miscue recall.",
            }
        )
    return JSONResponse({"available": True, **report})


@app.post("/api/evaluate", response_model=EvaluationResult)
async def api_evaluate(
    request: Request,
    audio: UploadFile = File(...),
    passage_id: Optional[str] = Form(default=None),
    custom_text: Optional[str] = Form(default=None),
    custom_title: Optional[str] = Form(default="Custom Practice Passage"),
    language: Optional[str] = Form(default=None),
) -> EvaluationResult:
    text_source = (custom_text or "").strip()
    if text_source:
        expected_text = text_source
        resolved_id = "custom"
        resolved_title = (custom_title or "Custom Practice Passage").strip() or "Custom Practice Passage"
        if len(expected_text.split()) < 3:
            raise HTTPException(status_code=400, detail="Custom passage must contain at least 3 words.")
        lang_spec = get_language_spec(language or "auto")
    elif passage_id:
        passage = get_passage(passage_id)
        if not passage:
            raise HTTPException(status_code=404, detail=f"Passage '{passage_id}' not found.")
        expected_text = passage.text
        resolved_id = passage.id
        resolved_title = passage.title
        lang_spec = get_language_spec(language or passage.language)
    else:
        raise HTTPException(status_code=400, detail="Provide either passage_id or custom_text.")

    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Uploaded audio file is empty.")
    if len(audio_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Audio exceeds 12 MB upload limit.")

    client = get_elevenlabs_client()
    if not client.is_configured:
        raise HTTPException(
            status_code=503,
            detail="ELEVENLABS_API_KEY is not configured. Use the cached demo samples or configure the key.",
        )

    client_ip = request.client.host if request.client else "unknown"
    try:
        _quota_guard.check_and_record(client_ip)
        words, events, _, model_used, raw_payload = await client.transcribe_audio(
            audio_bytes=audio_bytes,
            filename=audio.filename or "reading.webm",
            content_type=audio.content_type or "audio/webm",
            language_code=lang_spec.scribe_code,
            keyterms=None,  # Strict anti-bias default
        )
    except ElevenLabsError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    finally:
        del audio_bytes

    detected_lang = raw_payload.get("language_code")
    return align_reading(
        expected_text=expected_text,
        spoken_words=words,
        passage_id=resolved_id,
        passage_title=resolved_title,
        language=lang_spec.code,
        detected_language=str(detected_lang) if detected_lang else None,
        stt_model_used=model_used,
        audio_events=events,
        keyterms_used=None,
    )


@app.post("/api/coach-audio")
async def api_coach_audio(request: Request, body: CoachAudioRequest) -> Response:
    client = get_elevenlabs_client()
    if not client.is_configured:
        raise HTTPException(
            status_code=503,
            detail="ELEVENLABS_API_KEY is not configured. Try cached sample coach audio instead.",
        )

    client_ip = request.client.host if request.client else "unknown"
    try:
        _quota_guard.check_and_record(client_ip)
        mp3_bytes, model_used = await client.synthesize_speech(
            text=body.coach_script,
            voice_id=body.voice_id,
            speed=body.speed,
            language=body.language,
        )
    except ElevenLabsError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    return Response(
        content=mp3_bytes,
        media_type="audio/mpeg",
        headers={"X-ElevenLabs-TTS-Model": model_used},
    )


@app.post("/api/reference-audio")
async def api_reference_audio(request: Request, body: ReferenceAudioRequest) -> Response:
    """Synthesize native model pronunciation of the passage/phrase so learners can hear it before speaking."""
    client = get_elevenlabs_client()
    if not client.is_configured:
        raise HTTPException(
            status_code=503,
            detail="ELEVENLABS_API_KEY is not configured. Configure key to play live native pronunciation.",
        )

    client_ip = request.client.host if request.client else "unknown"
    try:
        _quota_guard.check_and_record(client_ip)
        mp3_bytes, model_used = await client.synthesize_speech(
            text=body.text,
            voice_id=body.voice_id,
            speed=body.speed,
            language=body.language,
        )
    except ElevenLabsError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    return Response(
        content=mp3_bytes,
        media_type="audio/mpeg",
        headers={"X-ElevenLabs-TTS-Model": model_used},
    )
