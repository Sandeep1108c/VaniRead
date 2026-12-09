from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from vaniread.aligner import align_reading
from vaniread.elevenlabs_client import parse_scribe_response
from vaniread.passages import get_passage
from vaniread.schemas import EvaluationResult, SampleMeta


DATA_SAMPLES_DIR = Path(__file__).resolve().parent.parent / "data" / "samples"
VALIDATION_DIR = Path(__file__).resolve().parent.parent / "validation"


def _manifest_path(samples_dir: Path = DATA_SAMPLES_DIR) -> Path:
    return samples_dir / "manifest.json"


def load_samples_manifest(samples_dir: Path = DATA_SAMPLES_DIR) -> list[dict[str, Any]]:
    path = _manifest_path(samples_dir)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def list_cached_samples(samples_dir: Path = DATA_SAMPLES_DIR) -> list[SampleMeta]:
    items = load_samples_manifest(samples_dir)
    out: list[SampleMeta] = []
    for item in items:
        sid = item.get("id", "")
        audio_file = item.get("audio_file")
        coach_file = item.get("coach_audio_file")
        stt_file = item.get("stt_json_file")
        if not sid or not stt_file or not (samples_dir / stt_file).exists():
            continue
        out.append(
            SampleMeta(
                id=sid,
                label=item.get("label", sid),
                provenance=item.get(
                    "provenance",
                    "Adult-simulated scripted diagnostic sample (author recording).",
                ),
                passage_id=item.get("passage_id", ""),
                scripted_errors=list(item.get("scripted_errors", [])),
                audio_available=bool(audio_file and (samples_dir / audio_file).exists()),
                cached_coach_available=bool(
                    coach_file and (samples_dir / coach_file).exists()
                ),
                stt_model_used=item.get("stt_model_used"),
                tts_model_used=item.get("tts_model_used"),
            )
        )
    return out


def get_sample_entry(sample_id: str, samples_dir: Path = DATA_SAMPLES_DIR) -> Optional[dict[str, Any]]:
    for item in load_samples_manifest(samples_dir):
        if item.get("id") == sample_id:
            return item
    return None


def evaluate_cached_sample(
    sample_id: str, samples_dir: Path = DATA_SAMPLES_DIR
) -> Optional[EvaluationResult]:
    entry = get_sample_entry(sample_id, samples_dir)
    if not entry:
        return None
    stt_file = entry.get("stt_json_file")
    if not stt_file:
        return None
    stt_path = samples_dir / stt_file
    if not stt_path.exists():
        return None

    passage = get_passage(entry.get("passage_id", ""))
    if not passage:
        return None

    stt_payload = json.loads(stt_path.read_text(encoding="utf-8"))
    words, events, _ = parse_scribe_response(stt_payload)
    model_used = f"{entry.get('stt_model_used', 'scribe')} (cached real capture)"
    return align_reading(
        expected_text=passage.text,
        spoken_words=words,
        passage_id=passage.id,
        passage_title=passage.title,
        stt_model_used=model_used,
        audio_events=events,
        keyterms_used=None,
    )


def load_recall_report(validation_dir: Path = VALIDATION_DIR) -> Optional[dict[str, Any]]:
    report_path = validation_dir / "asr_miscue_recall_report.json"
    if not report_path.exists():
        return None
    try:
        return json.loads(report_path.read_text(encoding="utf-8"))
    except Exception:
        return None
