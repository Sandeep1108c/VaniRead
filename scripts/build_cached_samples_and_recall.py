"""
Process self-recorded voice clips into:
1) Zero-credit cached demo samples in data/samples/
2) Honest measured ASR miscue & pause recall metrics in validation/asr_miscue_recall_report.json

Input format in data/recordings/manifest.json:
[
  {
    "id": "sim-tier-a-hesitant",
    "label": "Tier A — Adult-Simulated Hesitant & Miscue Read",
    "provenance": "Adult-simulated scripted diagnostic sample (recorded by author).",
    "passage_id": "g2-market-morning",
    "audio_file": "sim_tier_a_hesitant.wav",
    "include_in_demo_samples": true,
    "expected_substitutions": ["fruits->flutes"],
    "expected_omissions": ["three"],
    "expected_hesitations": ["counted"],
    "scripted_errors": [
      "Omitted 'three' before 'coins'",
      "Substituted 'fruits' -> 'flutes'",
      "Inserted >1.5s mid-clause pause before 'counted'"
    ]
  }
]
"""

import asyncio
import json
import os
from pathlib import Path
import shutil

from dotenv import load_dotenv

from vaniread.aligner import align_reading
from vaniread.elevenlabs_client import ElevenLabsClient
from vaniread.passages import get_passage

ROOT = Path(__file__).resolve().parent.parent
REC_DIR = ROOT / "data" / "recordings"
SAMP_DIR = ROOT / "data" / "samples"
VAL_DIR = ROOT / "validation"


async def main() -> None:
    load_dotenv(ROOT / ".env")
    key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    if not key:
        raise SystemExit("ERROR: Set ELEVENLABS_API_KEY in .env before running live capture.")

    rec_manifest_path = REC_DIR / "manifest.json"
    if not rec_manifest_path.exists():
        raise SystemExit(f"ERROR: Create {rec_manifest_path} with your recorded clips first.")

    entries = json.loads(rec_manifest_path.read_text(encoding="utf-8"))
    client = ElevenLabsClient(api_key=key)

    SAMP_DIR.mkdir(parents=True, exist_ok=True)
    VAL_DIR.mkdir(parents=True, exist_ok=True)

    demo_manifest = []
    tp_miscue = fp_miscue = fn_miscue = 0
    tp_pause = fp_pause = fn_pause = 0
    clip_results = []

    for item in entries:
        sid = item["id"]
        passage = get_passage(item["passage_id"])
        if not passage:
            raise ValueError(f"Unknown passage_id: {item['passage_id']}")

        audio_path = REC_DIR / item["audio_file"]
        if not audio_path.exists():
            print(f"SKIP (missing file): {audio_path}")
            continue

        audio_bytes = audio_path.read_bytes()
        ext = audio_path.suffix.lower()
        ctype = "audio/wav" if ext == ".wav" else "audio/mpeg" if ext == ".mp3" else "audio/webm"

        print(f"Processing {sid} via live ElevenLabs STT...")
        words, events, _, stt_model, raw_payload = await client.transcribe_audio(
            audio_bytes=audio_bytes,
            filename=audio_path.name,
            content_type=ctype,
            language_code="eng",
            keyterms=None,
        )

        res = align_reading(
            expected_text=passage.text,
            spoken_words=words,
            passage_id=passage.id,
            passage_title=passage.title,
            stt_model_used=stt_model,
            audio_events=events,
            keyterms_used=None,
        )

        # Measure scripted errors vs detected errors honestly
        exp_sub = {s.split("->")[0].strip().lower() for s in item.get("expected_substitutions", [])}
        exp_omit = {o.strip().lower() for o in item.get("expected_omissions", [])}
        exp_hes = {h.strip().lower() for h in item.get("expected_hesitations", [])}
        expected_miscue_words = exp_sub | exp_omit

        detected_miscues = {
            aw.expected_norm for aw in res.aligned_words if aw.status in ("SUBSTITUTED", "OMITTED")
        }
        detected_hes = {aw.expected_norm for aw in res.aligned_words if aw.status == "HESITATED"}

        tp_m = len(expected_miscue_words & detected_miscues)
        fp_m = len(detected_miscues - expected_miscue_words)
        fn_m = len(expected_miscue_words - detected_miscues)

        tp_p = len(exp_hes & detected_hes)
        fp_p = len(detected_hes - exp_hes)
        fn_p = len(exp_hes - detected_hes)

        is_guardrail = sid == "sim-tier-a-insufficient"
        if not is_guardrail:
            tp_miscue += tp_m
            fp_miscue += fp_m
            fn_miscue += fn_m
            tp_pause += tp_p
            fp_pause += fp_p
            fn_pause += fn_p

        clip_results.append(
            {
                "id": sid,
                "passage_id": passage.id,
                "stt_model_used": stt_model,
                "wcpm": res.wcpm,
                "accuracy_pct": res.accuracy_pct,
                "insufficient_sample": res.insufficient_sample,
                "guardrail_only": is_guardrail,
                "expected_miscues": sorted(expected_miscue_words),
                "detected_miscues": sorted(detected_miscues),
                "expected_hesitations": sorted(exp_hes),
                "detected_hesitations": sorted(detected_hes),
            }
        )

        if item.get("include_in_demo_samples", True):
            stt_json_name = f"{sid}_stt.json"
            (SAMP_DIR / stt_json_name).write_text(json.dumps(raw_payload, indent=2), encoding="utf-8")

            sample_audio_name = f"{sid}{ext}"
            shutil.copy2(audio_path, SAMP_DIR / sample_audio_name)

            coach_bytes, tts_model = await client.synthesize_speech(res.coach_script, speed=0.88)
            coach_name = f"{sid}_coach.mp3"
            (SAMP_DIR / coach_name).write_bytes(coach_bytes)

            demo_manifest.append(
                {
                    "id": sid,
                    "label": item["label"],
                    "provenance": item.get(
                        "provenance",
                        "Adult-simulated scripted diagnostic sample (recorded by author).",
                    ),
                    "passage_id": passage.id,
                    "scripted_errors": item.get("scripted_errors", []),
                    "audio_file": sample_audio_name,
                    "stt_json_file": stt_json_name,
                    "coach_audio_file": coach_name,
                    "stt_model_used": stt_model,
                    "tts_model_used": tts_model,
                }
            )

    (SAMP_DIR / "manifest.json").write_text(json.dumps(demo_manifest, indent=2), encoding="utf-8")

    miscue_recall = tp_miscue / (tp_miscue + fn_miscue) if (tp_miscue + fn_miscue) else 1.0
    miscue_precision = tp_miscue / (tp_miscue + fp_miscue) if (tp_miscue + fp_miscue) else 1.0
    pause_recall = tp_pause / (tp_pause + fn_pause) if (tp_pause + fn_pause) else 1.0

    report = {
        "clips_evaluated": len(clip_results),
        "miscue_tp": tp_miscue,
        "miscue_fp": fp_miscue,
        "miscue_fn": fn_miscue,
        "miscue_recall": round(miscue_recall, 4),
        "miscue_precision": round(miscue_precision, 4),
        "pause_tp": tp_pause,
        "pause_fp": fp_pause,
        "pause_fn": fn_pause,
        "pause_recall": round(pause_recall, 4),
        "clips": clip_results,
    }
    (VAL_DIR / "asr_miscue_recall_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("DONE:", json.dumps({k: v for k, v in report.items() if k != "clips"}, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
