"""Verify local .env ELEVENLABS_API_KEY against real ElevenLabs TTS + STT endpoints."""

import asyncio
import os
from pathlib import Path
from dotenv import load_dotenv

from vaniread.elevenlabs_client import ElevenLabsClient


async def main() -> None:
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    if not key:
        raise SystemExit("ERROR: Set ELEVENLABS_API_KEY in .env first.")

    client = ElevenLabsClient(api_key=key)
    test_text = "Morning at the village market begins cleanly."
    print("1) Testing ElevenLabs TTS synthesis...")
    mp3_bytes, tts_model = await client.synthesize_speech(test_text, speed=0.92)
    print(f"   TTS OK: model={tts_model}, bytes={len(mp3_bytes)}")

    print("2) Testing ElevenLabs STT transcription with word timestamps (keyterms=None)...")
    words, events, full_text, stt_model, _ = await client.transcribe_audio(
        audio_bytes=mp3_bytes,
        filename="smoke_check.mp3",
        content_type="audio/mpeg",
        language_code="eng",
        keyterms=None,
    )
    print(f"   STT OK: model={stt_model}, words={len(words)}, events={len(events)}, text={full_text!r}")


if __name__ == "__main__":
    asyncio.run(main())
