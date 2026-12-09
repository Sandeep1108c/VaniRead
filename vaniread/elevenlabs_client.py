from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import os
import threading
from typing import Any, Optional

import httpx

from vaniread.languages import get_language_spec
from vaniread.schemas import AudioEvent, WordToken


class ElevenLabsError(Exception):
    """Structured error from ElevenLabs integration."""

    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


class QuotaGuard:
    """In-memory per-IP hourly and global daily live-API call limiter."""

    def __init__(self, per_ip_hourly: Optional[int] = None, daily_cap: Optional[int] = None):
        self.per_ip_hourly = (
            per_ip_hourly
            if per_ip_hourly is not None
            else int(os.getenv("VANIREAD_RATE_LIMIT_PER_IP", "30"))
        )
        self.daily_cap = (
            daily_cap
            if daily_cap is not None
            else int(os.getenv("VANIREAD_DAILY_LIVE_CAP", "250"))
        )
        self._lock = threading.Lock()
        self._ip_hits: dict[str, deque[float]] = {}
        self._day_key: str = self._today_utc()
        self._daily_count: int = 0

    @staticmethod
    def _today_utc() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def check_and_record(self, client_ip: str, now_ts: Optional[float] = None) -> None:
        now = now_ts if now_ts is not None else datetime.now(timezone.utc).timestamp()
        today = self._today_utc()
        with self._lock:
            if today != self._day_key:
                self._day_key = today
                self._daily_count = 0

            if self._daily_count >= self.daily_cap:
                raise ElevenLabsError(
                    429,
                    "Daily live demo quota reached. Please test the zero-credit cached samples above.",
                )

            bucket = self._ip_hits.setdefault(client_ip or "unknown", deque())
            cutoff = now - 3600.0
            while bucket and bucket[0] < cutoff:
                bucket.popleft()

            if len(bucket) >= self.per_ip_hourly:
                raise ElevenLabsError(
                    429,
                    "Per-session hourly live demo rate limit reached. Try a cached sample or retry shortly.",
                )

            bucket.append(now)
            self._daily_count += 1

    def remaining_today(self) -> int:
        today = self._today_utc()
        with self._lock:
            if today != self._day_key:
                return self.daily_cap
            return max(0, self.daily_cap - self._daily_count)


def parse_scribe_response(payload: dict[str, Any]) -> tuple[list[WordToken], list[AudioEvent], str]:
    """Extract only 'word' tokens (skipping 'spacing') and 'audio_event' markers from Scribe JSON."""
    words: list[WordToken] = []
    events: list[AudioEvent] = []
    for item in payload.get("words", []):
        tok_type = item.get("type", "word")
        text = str(item.get("text", "")).strip()
        if tok_type == "word":
            if text:
                words.append(
                    WordToken(
                        word=text,
                        start=float(item.get("start", 0.0)),
                        end=float(item.get("end", item.get("start", 0.0))),
                    )
                )
        elif tok_type == "audio_event" and text:
            events.append(
                AudioEvent(
                    type="audio_event",
                    text=text,
                    start=float(item["start"]) if item.get("start") is not None else None,
                    end=float(item["end"]) if item.get("end") is not None else None,
                )
            )
    full_text = str(payload.get("text") or " ".join(w.word for w in words)).strip()
    return words, events, full_text


class ElevenLabsClient:
    """Async REST client for ElevenLabs Speech-to-Text (Scribe) and Text-to-Speech."""

    BASE_URL = "https://api.elevenlabs.io/v1"
    DEFAULT_VOICE_ID = "21m00Tcm4TlvDq8ikWAM"  # Rachel

    def __init__(
        self,
        api_key: Optional[str] = None,
        default_voice_id: Optional[str] = None,
        transport: Optional[httpx.AsyncBaseTransport] = None,
        timeout_s: float = 45.0,
    ):
        self.api_key = (api_key if api_key is not None else os.getenv("ELEVENLABS_API_KEY", "")).strip()
        self.default_voice_id = (
            default_voice_id
            or os.getenv("ELEVENLABS_VOICE_ID", "").strip()
            or self.DEFAULT_VOICE_ID
        )
        self.transport = transport
        self.timeout_s = timeout_s

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    def _require_key(self) -> None:
        if not self.api_key:
            raise ElevenLabsError(
                503,
                "ELEVENLABS_API_KEY is not configured on this server. "
                "Use the built-in cached samples above or set ELEVENLABS_API_KEY.",
            )

    async def transcribe_audio(
        self,
        audio_bytes: bytes,
        filename: str = "reading.webm",
        content_type: str = "audio/webm",
        language_code: Optional[str] = "eng",
        keyterms: Optional[list[str]] = None,
    ) -> tuple[list[WordToken], list[AudioEvent], str, str, dict[str, Any]]:
        """
        Run ElevenLabs Speech-to-Text with word timestamps.
        CRITICAL: keyterms defaults to None so STT does not auto-correct learner miscues.
        Pass language_code=None (or 'auto') to let Scribe v2 auto-detect from 99+ languages.
        Tries scribe_v2 first and falls back cleanly to scribe_v1 if needed.
        """
        self._require_key()
        models_to_try = ["scribe_v2", "scribe_v1"]
        last_err: Optional[ElevenLabsError] = None

        async with httpx.AsyncClient(
            timeout=self.timeout_s, transport=self.transport
        ) as client:
            for model_id in models_to_try:
                data: dict[str, Any] = {
                    "model_id": model_id,
                    "timestamps_granularity": "word",
                    "tag_audio_events": "true",
                }
                if language_code and language_code.lower() != "auto":
                    data["language_code"] = language_code
                if keyterms:
                    cleaned_terms = [kt.strip() for kt in keyterms if kt.strip()]
                    if cleaned_terms:
                        data["keyterms"] = cleaned_terms

                files = {
                    "file": (
                        filename or "reading.webm",
                        audio_bytes,
                        content_type or "audio/webm",
                    )
                }
                resp = await client.post(
                    f"{self.BASE_URL}/speech-to-text",
                    headers={"xi-api-key": self.api_key},
                    data=data,
                    files=files,
                )

                if resp.status_code == 200:
                    payload = resp.json()
                    words, events, full_text = parse_scribe_response(payload)
                    return words, events, full_text, model_id, payload

                detail = _safe_error_detail(resp)
                last_err = ElevenLabsError(resp.status_code, detail)
                # Fall back to scribe_v1 only on model validation / unavailable errors
                if resp.status_code in (400, 404, 422) and model_id != models_to_try[-1]:
                    continue
                raise last_err

        raise last_err or ElevenLabsError(502, "ElevenLabs Speech-to-Text request failed.")

    async def synthesize_speech(
        self,
        text: str,
        voice_id: Optional[str] = None,
        speed: float = 0.88,
        language: str = "en",
    ) -> tuple[bytes, str]:
        """
        Synthesize targeted Echo-Reading Coach or Reference Pronunciation audio via ElevenLabs TTS.
        Selects model preference order by target language (e.g. eleven_flash_v2_5 / multilingual_v2 / v3).
        """
        self._require_key()
        target_voice = (voice_id or self.default_voice_id).strip()
        models_to_try = list(get_language_spec(language).tts_models)
        last_err: Optional[ElevenLabsError] = None

        async with httpx.AsyncClient(
            timeout=self.timeout_s, transport=self.transport
        ) as client:
            for model_id in models_to_try:
                for include_speed in (True, False):
                    voice_settings: dict[str, Any] = {
                        "stability": 0.6,
                        "similarity_boost": 0.75,
                    }
                    if include_speed:
                        voice_settings["speed"] = speed

                    resp = await client.post(
                        f"{self.BASE_URL}/text-to-speech/{target_voice}?output_format=mp3_44100_128",
                        headers={
                            "xi-api-key": self.api_key,
                            "Content-Type": "application/json",
                            "Accept": "audio/mpeg",
                        },
                        json={
                            "text": text,
                            "model_id": model_id,
                            "voice_settings": voice_settings,
                        },
                    )
                    if resp.status_code == 200:
                        return resp.content, model_id

                    detail = _safe_error_detail(resp)
                    last_err = ElevenLabsError(resp.status_code, detail)
                    if resp.status_code in (400, 422) and include_speed and "speed" in detail.lower():
                        continue
                    if resp.status_code in (400, 404, 422) and model_id != models_to_try[-1]:
                        break
                    raise last_err

        raise last_err or ElevenLabsError(502, "ElevenLabs Text-to-Speech request failed.")


def _safe_error_detail(resp: httpx.Response) -> str:
    try:
        body = resp.json()
        if isinstance(body, dict):
            detail = body.get("detail")
            if isinstance(detail, dict):
                return str(detail.get("message") or detail)
            if detail:
                return str(detail)
            return str(body.get("message") or resp.text[:200])
    except Exception:
        pass
    return resp.text[:200] or f"HTTP {resp.status_code}"
