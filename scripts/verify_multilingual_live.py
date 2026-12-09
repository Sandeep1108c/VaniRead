"""Live ElevenLabs round-trip check across Spanish, French, German, Hindi, and Telugu."""

import asyncio
import os
from pathlib import Path
from dotenv import load_dotenv

from vaniread.aligner import align_reading
from vaniread.elevenlabs_client import ElevenLabsClient
from vaniread.languages import get_language_spec


SAMPLES = [
    ("es", "Cada mañana, Lucía camina por la plaza tranquila."),
    ("fr", "Paul traverse la petite rue avec son sac en toile."),
    ("de", "Am frühen Morgen wartet Lukas ruhig auf den grünen Zug."),
    ("hi", "सुबह की ठंडी हवा में दादाजी ने गरम चाय बनाई।"),
    ("te", "సాయంత్రం చల్లని గాలి వీచింది. చిన్న పిల్లలు నవ్వారు."),
]


async def main() -> None:
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    if not key:
        raise SystemExit("ERROR: Set ELEVENLABS_API_KEY in .env first.")

    client = ElevenLabsClient(api_key=key)
    for lang, text in SAMPLES:
        spec = get_language_spec(lang)
        try:
            mp3, tts_model = await client.synthesize_speech(text, speed=0.92, language=lang)
            words, _, full_text, stt_model, payload = await client.transcribe_audio(
                mp3,
                filename=f"probe_{lang}.mp3",
                content_type="audio/mpeg",
                language_code=spec.scribe_code,
                keyterms=None,
            )
            res = align_reading(
                text,
                words,
                language=lang,
                detected_language=payload.get("language_code"),
                stt_model_used=stt_model,
            )
            print(
                f"[{lang}] TTS={tts_model} ({len(mp3)}B) | STT={stt_model} "
                f"acc={res.accuracy_pct}% ({res.words_correct}/{res.expected_word_count}) | text={full_text!r}"
            )
        except Exception as exc:
            print(f"[{lang}] FAILED: {exc}")


if __name__ == "__main__":
    asyncio.run(main())
