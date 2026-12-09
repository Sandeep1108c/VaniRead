from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


class WordToken(BaseModel):
    """Single word token with timestamps returned by ElevenLabs Scribe STT."""

    word: str
    start: float = Field(ge=0.0)
    end: float = Field(ge=0.0)
    confidence: Optional[float] = None


class AudioEvent(BaseModel):
    """Non-speech acoustic event returned by ElevenLabs Scribe tag_audio_events."""

    type: str = "audio_event"
    text: str
    start: Optional[float] = None
    end: Optional[float] = None


class FluencyConfig(BaseModel):
    """Configurable engineering design parameters (NOT clinical standards)."""

    mid_clause_pause_s: float = Field(default=1.2, gt=0.0)
    comma_pause_s: float = Field(default=1.5, gt=0.0)
    sentence_pause_s: float = Field(default=2.2, gt=0.0)
    min_active_duration_s: float = Field(default=3.0, gt=0.0)
    min_words_for_wcpm: int = Field(default=5, ge=1)


WordStatus = Literal["FLUENT", "HESITATED", "STUTTERED", "SUBSTITUTED", "OMITTED"]
ErrorKind = Literal["none", "pause", "stutter", "close_sound", "different_word", "skipped"]


class AlignedWord(BaseModel):
    """Alignment result for one expected word in the target reading passage."""

    index: int
    expected_raw: str
    expected_norm: str
    boundary_before: Literal["none", "clause", "sentence"] = "none"
    status: WordStatus
    error_kind: ErrorKind = "none"
    spoken_word: Optional[str] = None
    spoken_norm: Optional[str] = None
    start_s: Optional[float] = None
    end_s: Optional[float] = None
    gap_before_s: Optional[float] = None
    pause_threshold_s: float
    char_similarity: float = 0.0
    phonetic_similarity: float = 0.0
    self_repeats_before: int = 0


class InsertedToken(BaseModel):
    """Extra spoken token not matching an expected word (insertion or self-repeat)."""

    spoken_word: str
    spoken_norm: str
    start_s: float
    end_s: float
    near_expected_index: int
    is_self_repeat: bool = False


class Passage(BaseModel):
    """Curated or custom speech-practice passage across supported languages."""

    id: str
    title: str
    language: str = "en"
    language_name: str = "English"
    scribe_code: Optional[str] = "eng"
    grade_label: str
    word_count: int
    text: str
    transliteration: Optional[str] = None
    english_gloss: Optional[str] = None


class SampleMeta(BaseModel):
    """Pre-cached labelled audio sample with honest provenance and scripted errors."""

    id: str
    label: str
    provenance: str
    passage_id: str
    language: str = "en"
    scripted_errors: list[str]
    audio_available: bool = False
    cached_coach_available: bool = False
    stt_model_used: Optional[str] = None
    tts_model_used: Optional[str] = None


class EvaluationResult(BaseModel):
    """Complete deterministic fluency & pronunciation alignment response."""

    passage_id: str
    passage_title: str
    language: str = "en"
    detected_language: Optional[str] = None
    expected_word_count: int
    spoken_word_count: int
    words_correct: int
    fluent_count: int
    hesitated_count: int
    stuttered_count: int = 0
    substituted_count: int
    close_sound_count: int = 0
    different_word_count: int = 0
    omitted_count: int
    inserted_count: int
    self_repeat_count: int
    active_duration_s: float
    wcpm: float
    fluent_wcpm: float
    accuracy_pct: float
    insufficient_sample: bool
    insufficient_reason: Optional[str] = None
    transcript_text: str
    stt_model_used: str
    keyterms_used: Optional[list[str]] = None
    config: FluencyConfig
    aligned_words: list[AlignedWord]
    inserted_tokens: list[InsertedToken]
    audio_events: list[AudioEvent] = Field(default_factory=list)
    flagged_phrases: list[str]
    coach_script: str
    privacy_notice: str = (
        "Audio is processed in memory via ElevenLabs and discarded immediately; "
        "no student voice recordings are stored on this server."
    )


class CoachAudioRequest(BaseModel):
    """Payload to synthesize targeted ElevenLabs Echo-Reading Coach audio."""

    coach_script: str = Field(min_length=1, max_length=1500)
    language: str = Field(default="en")
    speed: float = Field(default=0.88, ge=0.7, le=1.15)
    voice_id: Optional[str] = None


class ReferenceAudioRequest(BaseModel):
    """Payload to synthesize native model pronunciation for a passage or phrase."""

    text: str = Field(min_length=1, max_length=1500)
    language: str = Field(default="en")
    speed: float = Field(default=0.92, ge=0.7, le=1.15)
    voice_id: Optional[str] = None
