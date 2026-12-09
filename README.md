# VaniRead — Closed-Loop Oral Reading Fluency & ElevenLabs Echo-Reading Coach

Built by **Team Zero** for **Hack for Good: Open Innovation Hackathon (`VYUH 11.0`, IBS Hyderabad)** — **Education** domain, featuring **ElevenLabs** as the core voice input & remediation engine.

> **Live Prototype URL:** https://vaniread-1.onrender.com *(Free-tier Docker deploy; pre-cached real ElevenLabs demo samples work with zero latency or API setup, and first cold boot takes ~30–40s.)*

---

## What It Does

Manual 1-on-1 Oral Reading Fluency (`WCPM`) checks require a teacher with a stopwatch and fail to scale across classrooms, while silent reading apps cannot model natural pacing aloud for learners who struggle to decode words.

`VaniRead` closes that loop across **English, Hindi (हिन्दी), Telugu (తెలుగు), Spanish (Español), French (Français), German (Deutsch), plus Custom Text in any of ElevenLabs Scribe's `99+` languages (Auto-Detect)**:
1. **Preview Native Pronunciation (`POST /api/reference-audio`):** Learners hear fluent target-language pronunciation via ElevenLabs TTS (`eleven_flash_v2_5`, `eleven_multilingual_v2`, and `eleven_v3` for Telugu/Tamil) with optional transliteration and English meaning helpers before speaking.
2. **Listen (`ElevenLabs Speech-to-Text`):** Captures spoken audio (`scribe_v2` with automatic fallback to `scribe_v1`) with **word-level timestamps** and `keyterms=None` by default so the ASR does not auto-correct learner miscues into expected words (`language_code` omitted when `auto` is selected).
3. **Diagnose (`Deterministic Unicode Needleman–Wunsch Aligner`):** Aligns expected words across Latin (with accents/`ß` casefolding), Devanagari (`।` Purna Viram), Telugu, Tamil, Arabic, and digits against timestamped spoken tokens with zero LLM involvement in scoring. Computes:
   - Silence-trimmed active duration (`max(last_word.end - first_word.start, 3.0s)`) & `WCPM` / `Fluent WCPM`
   - Exact `OMITTED`, `SUBSTITUTED` (similarity-weighted edit penalties), `HESITATED`, and `SELF_REPEAT` flags
   - **Punctuation-aware pause thresholds** (configurable design parameters: `1.2s` mid-clause, `1.5s` comma/clause, `2.2s` multilingual sentence boundaries `.?!।॥؟。？！`)
   - `< 5` word `INSUFFICIENT_SAMPLE` guard
4. **Remediate (`ElevenLabs Text-to-Speech`):** Synthesizes targeted **Echo-Reading Coach** prompts spoken in the **learner's target language** (`en`, `hi`, `te`, `es`, `fr`, `de`, `pt`, `it`, `ta`, `ar`), isolating only missed or hesitated phrases at a calm learner pace (`0.80× – 0.95×`).

---

## Core ElevenLabs Features Used

- **ElevenLabs Speech-to-Text (`/v1/speech-to-text`):** Uses `scribe_v2` (with `scribe_v1` fallback), `timestamps_granularity="word"`, `tag_audio_events=true`, `language_code` auto-detect support across `99+` languages, and strict `keyterms=None` anti-bias default.
- **ElevenLabs Text-to-Speech (`/v1/text-to-speech/{voice_id}`):** Uses `eleven_flash_v2_5` / `eleven_multilingual_v2` / `eleven_v3` (verified live for Telugu) for both **Native Reference Pronunciation** and **Target-Language Echo-Reading Coach** audio.
- **Verified Live Multilingual Round-Trips (ElevenLabs TTS → `scribe_v2` → `align_reading`):** Spanish `100.0% (8/8)` (`eleven_flash_v2_5`), French `100.0% (10/10)` (`eleven_flash_v2_5`), German `100.0% (10/10)` (`eleven_flash_v2_5`), Hindi `90.0% (9/10)` (`eleven_flash_v2_5`), Telugu `100.0% (7/7)` (`eleven_v3`).
- **Quota Resilience:** Cached demo samples replay pre-captured real ElevenLabs Scribe JSON + Echo-Coach MP3s at zero API credit cost, while live mic/upload endpoints enforce configurable per-IP and daily caps.

---

## How to Run Locally

```bash
# 1. Clone and install
pip install -r requirements.txt

# 2. Configure your ElevenLabs API key locally (optional for running pytest or cached samples)
cp .env.example .env
# Edit .env and set ELEVENLABS_API_KEY=<your-key>

# 3. Start the FastAPI + editorial Web UI server
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Open `http://127.0.0.1:8000` in your browser.

> **Deployment Note:** Free-tier cloud hosts (e.g., Render.com) may take `20–50s` to wake from cold start on the first request. Live microphone recording in browsers requires HTTPS (provided automatically on Render) or `localhost`.

---

## How to Run Automated Tests

`pytest` runs completely offline with deterministic fixtures and `httpx.MockTransport` mocks—no ElevenLabs API key required:

```bash
pytest -v
```

Test coverage in `tests/`:
- `tests/test_aligner.py` — Needleman–Wunsch alignment, omissions, phonetic substitutions, self-repetitions, silence-trimmed `WCPM`, `<5` word guard, punctuation-aware pause thresholds, smart-quote/hyphen normalization, coach script generation, and Scribe spacing filtering.
- `tests/test_api_and_elevenlabs.py` — Verifies `keyterms=None` default, `scribe_v2 -> scribe_v1` fallback, `eleven_flash_v2_5 -> eleven_multilingual_v2` fallback, `QuotaGuard` rate/daily limits, FastAPI contract routes (`/`, `/api/health`, `/api/passages`, `/api/samples`, `/api/evaluate`, `/api/coach-audio`), and graceful `503` handling when unconfigured.
- `tests/test_multilingual.py` — Unicode script normalization across Hindi (Devanagari + `।`), Telugu (matras), Spanish (`¿¡` + accents), French (`«»` + accents), German (`ß` casefold), auto-detect `language_code=None`, and `/api/languages` + `/api/reference-audio` contracts.
- `tests/test_phonetics_and_stutter.py` — Prefix stutter detector (`ca-carefully`, `mon-monsoon` vs non-stutters like `non-stop`), phonetic-skeleton root-cause classifier (`close_sound` vs `different_word`), Hindi halant/vowel folding, and regression checks over cached real Scribe captures.
- `tests/test_real_scribe_fixtures.py` — Offline regression tests verifying the 3 cached real `scribe_v2` + `eleven_flash_v2_5` captures (`sim-tier-a-fluent`, `sim-tier-a-hesitant-miscues`, `sim-tier-b-miscues-repeat`), audio/coach streaming endpoints, and `validation/asr_miscue_recall_report.json`.

Latest offline test run (`validation/pytest_log.txt`): **`38 passed`** in under 1 second.

### What Makes VaniRead More Than an API Wrapper
- **Phonetic Confusion & Stutter Root-Cause Engine (`vaniread/phonetics.py`):** Distinguishes syllable stutters (`ca-carefully`, `mon-monsoon`), close pronunciation slips (`banyan → banana`), unrelated word guesses (`along → across`), and skipped words without calling an LLM.
- **Browser Acoustic Voice Rhythm Waveform:** Analyzes raw WebAudio energy directly from mic/uploaded/cached audio to visualize loudness bursts and quiet pauses synchronized to every word.
- **Closed-Loop Retry & Device-Only Tricky Word List:** Learners immediately re-read just their flagged tricky parts (`Before vs. After Progress`) and drill saved tricky words stored solely in `localStorage`.

---

## Measured ElevenLabs `scribe_v2` Evaluation (`6` Self-Recorded Clips)

> **Provenance Notice:** All 6 clips are **adult-simulated scripted diagnostic recordings** recorded by the author (never misrepresented as child speech). Every clip was transcribed live via **ElevenLabs `scribe_v2`** (`keyterms=None`) and scored deterministically by `vaniread/aligner.py`, with Echo-Reading coach tracks generated via **ElevenLabs `eleven_flash_v2_5`**.

| Clip ID | Passage | Observed WCPM | Accuracy | Notable Real Scribe Diagnostic Behavior |
| :--- | :--- | :---: | :---: | :--- |
| `sim-tier-a-fluent` | Tier A (47w) | `142.6` | `100.0%` | Zero false positives across all 47 words. |
| `sim-tier-a-hesitant-miscues` | Tier A (47w) | `107.9` | `95.7%` | Caught `three` omitted & `ca-carefully` stutter; Scribe LM prior auto-corrected `"flutes" -> "fruits"` (reported honestly). |
| `sim-tier-b-miscues-repeat` | Tier B (50w) | `106.3` | `92.0%` | Caught `banyan -> banana`, `cool` omitted, `quiet, quiet` self-repeat (`self_repeat_count=1`), `mon-monsoon` stutter, and `along -> across`. |
| `sim-tier-c-vocab-errors` | Tier C (50w) | `110.1` | `96.0%` | Caught `forty` (`fourteen`), `worn` omitted, and `adventure` mid-clause hesitation (`100%` clip recall/precision). |
| `sim-tier-b-sentence-pause` | Tier B (50w) | `120.8` | `96.0%` | Sentence-end breath control check; caught `along`/`sudden` drift + 1 pause flag on `every`. |
| `sim-tier-a-insufficient` | Tier A (3w partial) | `20.0` | `2.1%` | **Guardrail triggered (`insufficient_sample=true`)** — prompts learner to read a full sentence. |

**Aggregate Full-Passage Metrics (`5` full clips, `validation/asr_miscue_recall_report.json`):**
- **Miscue Recall:** **`83.3%`** (`5 / 6` scripted omissions/substitutions caught; `1` auto-corrected by Scribe LM prior)
- **Miscue Precision:** **`50.0%`** (`5 TP / 10` total flagged — extra flags reflect real syllable stutters `ca-carefully`, `mon-monsoon` and read slips)
- **Pause Recall:** **`33.3%`** (`1 / 3` silent pauses `>= 1.2s`; on the other 2, syllable stutters split the silence gap below threshold)

---

## Sample Provenance & Privacy (DPDP Act 2023)

- **Sample Provenance:** All bundled demo clips in `data/samples/` are **adult-simulated scripted diagnostic recordings** made by the author with explicitly listed scripted errors.
- **Privacy & Zero-Storage Policy:** Uploaded and microphone audio is processed purely in memory and discarded immediately after alignment; no student voice recordings are persisted on disk. Classroom screening is intended for teacher operation with parental consent under India's DPDP Act 2023.

---

## Team, Repository & AI Tools Disclosure

- **Team:** **Zero** (`Tutika Sandeep`, Solo — `sandeep110809@gmail.com`)
- **Live Prototype URL:** https://vaniread-1.onrender.com
- **GitHub Public Repo:** https://github.com/Sandeep1108c/VaniRead
- **LinkedIn:** https://www.linkedin.com/in/tutika-sandeep
- **AI Tools Used in Product:** ElevenLabs Speech-to-Text (`scribe_v2` / `scribe_v1`) and ElevenLabs Text-to-Speech (`eleven_flash_v2_5` / `eleven_multilingual_v2`). Deterministic scoring uses pure Python dynamic programming (`vaniread/aligner.py`)—no LLM is used for grading.
- **AI Tools Used During Building:** Google Antigravity coding agent (planning, implementation, adversarial design audit, and test authoring).
