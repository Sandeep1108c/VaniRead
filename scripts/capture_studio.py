"""
Local-only 3-minute Guided Capture Studio with Mic Selector, Live RMS Volume Meter,
Instant Playback Preview, and Audio File Upload Fallback.
Run locally: uvicorn scripts.capture_studio:app --host 127.0.0.1 --port 8010
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse

from vaniread.passages import get_passage

ROOT = Path(__file__).resolve().parent.parent
REC_DIR = ROOT / "data" / "recordings"

ALLOWED_EXTS = {".webm", ".wav", ".mp3", ".m4a", ".ogg"}

CLIPS_SPEC: list[dict[str, Any]] = [
    {
        "id": "sim-tier-a-fluent",
        "label": "Tier A — Adult-Simulated Fluent Read (Baseline)",
        "provenance": "Adult-simulated fluent baseline recording (recorded by author).",
        "passage_id": "g2-market-morning",
        "include_in_demo_samples": True,
        "instructions": "Read naturally at a steady pace from start to finish with NO intentional errors.",
        "expected_substitutions": [],
        "expected_omissions": [],
        "expected_hesitations": [],
        "scripted_errors": ["None — clean fluent baseline for WCPM calibration."],
    },
    {
        "id": "sim-tier-a-hesitant-miscues",
        "label": "Tier A — Adult-Simulated Hesitant & Miscue Read",
        "provenance": "Adult-simulated scripted diagnostic sample (recorded by author).",
        "passage_id": "g2-market-morning",
        "include_in_demo_samples": True,
        "instructions": (
            "1) Pause ~2 seconds right before saying 'carefully' (mid-clause hesitation). "
            "2) SKIP the word 'three' completely. "
            "3) Misread 'fruits' aloud as 'flutes'."
        ),
        "expected_substitutions": ["fruits->flutes"],
        "expected_omissions": ["three"],
        "expected_hesitations": ["carefully"],
        "scripted_errors": [
            "Inserted ~2s mid-clause pause before 'carefully'",
            "Omitted 'three' before 'coins'",
            "Substituted 'fruits' -> 'flutes'",
        ],
    },
    {
        "id": "sim-tier-b-miscues-repeat",
        "label": "Tier B — Adult-Simulated Repetition, Substitution & Pause",
        "provenance": "Adult-simulated scripted diagnostic sample (recorded by author).",
        "passage_id": "g3-banyan-river",
        "include_in_demo_samples": True,
        "instructions": (
            "1) Say 'quiet quiet' twice (self-repetition test). "
            "2) Misread 'banyan' aloud as 'banana'. "
            "3) SKIP 'cool' before 'shade'. "
            "4) Pause ~2 seconds mid-clause before 'monsoon'."
        ),
        "expected_substitutions": ["banyan->banana"],
        "expected_omissions": ["cool"],
        "expected_hesitations": ["monsoon"],
        "scripted_errors": [
            "Self-repeated 'quiet quiet' (should not lower words correct)",
            "Substituted 'banyan' -> 'banana'",
            "Omitted 'cool' before 'shade'",
            "Inserted ~2s mid-clause pause before 'monsoon'",
        ],
    },
    {
        "id": "sim-tier-c-vocab-errors",
        "label": "Tier C — Adult-Simulated Vocabulary Miscues",
        "provenance": "Adult-simulated scripted diagnostic sample (recorded by author).",
        "passage_id": "g4-library-lantern",
        "include_in_demo_samples": False,
        "instructions": (
            "1) Misread 'forty' aloud as 'fourteen'. "
            "2) SKIP 'worn' before 'volumes'. "
            "3) Pause ~2 seconds mid-clause before 'adventure'."
        ),
        "expected_substitutions": ["forty->fourteen"],
        "expected_omissions": ["worn"],
        "expected_hesitations": ["adventure"],
        "scripted_errors": [
            "Substituted 'forty' -> 'fourteen'",
            "Omitted 'worn' before 'volumes'",
            "Inserted ~2s mid-clause pause before 'adventure'",
        ],
    },
    {
        "id": "sim-tier-b-sentence-pause",
        "label": "Tier B — Natural Sentence-End Breath Pause (No False Positive Test)",
        "provenance": "Adult-simulated sentence-boundary control sample (recorded by author).",
        "passage_id": "g3-banyan-river",
        "include_in_demo_samples": False,
        "instructions": (
            "Read ALL words cleanly, but take a normal 1.6 to 1.8 second breath pause right after 'tree.' "
            "(Checks that punctuation-aware 2.2s sentence threshold avoids false hesitation flags)."
        ),
        "expected_substitutions": [],
        "expected_omissions": [],
        "expected_hesitations": [],
        "scripted_errors": ["Control test: ~1.7s natural breath after sentence period (expected FLUENT)."],
    },
    {
        "id": "sim-tier-a-insufficient",
        "label": "Tier A — Too-Short Clip (<5 Words Guardrail Test)",
        "provenance": "Adult-simulated short-clip guardrail test (recorded by author).",
        "passage_id": "g2-market-morning",
        "include_in_demo_samples": False,
        "instructions": "Read ONLY the first 3 words: 'Maya walked down' then press Stop immediately.",
        "expected_substitutions": [],
        "expected_omissions": [],
        "expected_hesitations": [],
        "scripted_errors": ["Partial clip (3 words) testing INSUFFICIENT_SAMPLE flag."],
    },
]

app = FastAPI(title="VaniRead Guided Voice Capture Studio")


def _find_clip_file(clip_id: str) -> Path | None:
    if not REC_DIR.exists():
        return None
    for ext in (".webm", ".wav", ".mp3", ".m4a", ".ogg"):
        p = REC_DIR / f"{clip_id}{ext}"
        if p.exists():
            return p
    return None


def _write_manifest() -> None:
    REC_DIR.mkdir(parents=True, exist_ok=True)
    manifest_entries = []
    for spec in CLIPS_SPEC:
        clip_path = _find_clip_file(spec["id"])
        if clip_path is not None:
            entry = {k: v for k, v in spec.items() if k != "instructions"}
            entry["audio_file"] = clip_path.name
            manifest_entries.append(entry)
    (REC_DIR / "manifest.json").write_text(json.dumps(manifest_entries, indent=2), encoding="utf-8")


@app.get("/health")
async def health() -> dict[str, Any]:
    recorded = [s["id"] for s in CLIPS_SPEC if _find_clip_file(s["id"]) is not None]
    return {"status": "ok", "recorded_count": len(recorded), "total": len(CLIPS_SPEC)}


@app.get("/api/clips")
async def get_clips() -> list[dict[str, Any]]:
    out = []
    for spec in CLIPS_SPEC:
        passage = get_passage(spec["passage_id"])
        clip_path = _find_clip_file(spec["id"])
        size = clip_path.stat().st_size if clip_path else 0
        is_full = spec["id"] != "sim-tier-a-insufficient"
        low_size_warning = bool(clip_path and is_full and size < 12000)
        out.append(
            {
                **spec,
                "passage_title": passage.title if passage else spec["passage_id"],
                "passage_text": passage.text if passage else "",
                "saved": clip_path is not None,
                "audio_file": clip_path.name if clip_path else None,
                "bytes": size,
                "low_size_warning": low_size_warning,
            }
        )
    return out


@app.get("/api/audio/{clip_id}")
async def get_audio(clip_id: str) -> FileResponse:
    clip_path = _find_clip_file(clip_id)
    if not clip_path:
        raise HTTPException(status_code=404, detail="Clip not recorded yet")
    ext = clip_path.suffix.lower()
    media = "audio/wav" if ext == ".wav" else "audio/mpeg" if ext == ".mp3" else "audio/webm"
    return FileResponse(clip_path, media_type=media)


@app.post("/api/save/{clip_id}")
async def save_clip(clip_id: str, audio: UploadFile = File(...)) -> dict[str, Any]:
    valid_ids = {s["id"] for s in CLIPS_SPEC}
    if clip_id not in valid_ids:
        raise HTTPException(status_code=404, detail="Unknown clip_id")
    REC_DIR.mkdir(parents=True, exist_ok=True)
    data = await audio.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty audio upload")

    suffix = Path(audio.filename or "clip.webm").suffix.lower()
    if suffix not in ALLOWED_EXTS:
        suffix = ".webm"

    # Remove any prior extension for this clip_id so there are no duplicates
    for ext in ALLOWED_EXTS:
        old = REC_DIR / f"{clip_id}{ext}"
        if old.exists():
            old.unlink()

    out_path = REC_DIR / f"{clip_id}{suffix}"
    out_path.write_bytes(data)
    _write_manifest()
    return {"saved": True, "clip_id": clip_id, "audio_file": out_path.name, "bytes": len(data)}


@app.get("/", response_class=HTMLResponse)
async def studio_ui() -> str:
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>VaniRead — 3-Min Guided Capture Studio</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; background: #FAF9F6; color: #1C1917; margin: 0; padding: 24px; }
    .wrap { max-width: 940px; margin: 0 auto; }
    h1 { margin: 0 0 6px; font-size: 1.5rem; }
    .sub { color: #57534E; margin-bottom: 14px; font-size: 0.95rem; }
    .mic-panel { background: #fff; border: 1px solid #E7E5E4; border-radius: 10px; padding: 14px 18px; margin-bottom: 16px; }
    .mic-row { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
    select { padding: 7px 10px; border: 1px solid #D6D3D1; border-radius: 7px; font-size: 0.9rem; min-width: 280px; }
    .meter-wrap { flex: 1; min-width: 180px; height: 14px; background: #F5F5F4; border-radius: 999px; overflow: hidden; border: 1px solid #E7E5E4; }
    .meter-fill { height: 100%; width: 0%; background: #16A34A; transition: width 60ms linear; }
    .card { background: #fff; border: 1px solid #E7E5E4; border-radius: 10px; padding: 16px 18px; margin-bottom: 14px; }
    .top { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }
    .badge { padding: 3px 9px; border-radius: 999px; font-size: 0.78rem; font-weight: 600; background: #F4F2EC; color: #57534E; }
    .badge.ok { background: #ECFDF5; color: #065F46; border: 1px solid #A7F3D0; }
    .badge.warn { background: #FEF2F2; color: #991B1B; border: 1px solid #FCA5A5; }
    .inst { background: #FFF7ED; border: 1px solid #FED7AA; color: #9A3412; padding: 10px 12px; border-radius: 8px; margin: 10px 0; font-weight: 500; font-size: 0.92rem; }
    .text { font-family: Georgia, serif; font-size: 1.08rem; line-height: 1.6; background: #FAF9F6; padding: 10px 12px; border-radius: 8px; border: 1px solid #E7E5E4; }
    .row { display: flex; align-items: center; gap: 10px; margin-top: 12px; flex-wrap: wrap; }
    button, .upload-lbl { border: 0; border-radius: 8px; padding: 9px 14px; font-weight: 600; cursor: pointer; background: #C85A32; color: #fff; font-size: 0.88rem; }
    button.sec, .upload-lbl { background: #fff; color: #1C1917; border: 1px solid #D6D3D1; }
    button.rec { background: #B91C1C; }
    audio { margin-top: 10px; width: 100%; height: 34px; }
  </style>
</head>
<body>
  <div class="wrap">
    <h1>VaniRead — Own-Voice Guided Capture Studio</h1>
    <div class="sub" id="summary">Loading 6 scripted diagnostic clips…</div>

    <div class="mic-panel">
      <div class="mic-row">
        <strong>Mic Input:</strong>
        <select id="micSelect"><option value="">Default Browser Microphone</option></select>
        <button type="button" class="sec" id="testMicBtn">Test Mic Level</button>
        <div class="meter-wrap"><div class="meter-fill" id="meterFill"></div></div>
        <span id="meterTxt" style="font-family:monospace;font-size:0.85rem;">0%</span>
      </div>
      <div style="font-size:0.82rem;color:#57534E;margin-top:6px;">
        Speak normally and verify the green bar moves past 15% before recording. If your laptop mic is muted, pick another device above or upload `.wav`/`.m4a`/`.mp3` from your phone on any card.
      </div>
    </div>

    <div id="list"></div>
  </div>

  <script>
    let activeRec = null;
    let testStream = null;
    let meterRaf = null;
    let audioCtx = null;

    async function refreshDevices() {
      try {
        // Ask once if labels are hidden
        const tmp = await navigator.mediaDevices.getUserMedia({ audio: true });
        tmp.getTracks().forEach(t => t.stop());
        const devs = await navigator.mediaDevices.enumerateDevices();
        const mics = devs.filter(d => d.kind === 'audioinput');
        const sel = document.getElementById('micSelect');
        const prev = sel.value;
        sel.innerHTML = mics.map((m, i) =>
          `<option value="${m.deviceId}">${m.label || ('Microphone ' + (i+1))}</option>`
        ).join('');
        if (prev && mics.some(m => m.deviceId === prev)) sel.value = prev;
      } catch (e) {
        console.warn('Mic enumeration error:', e);
      }
    }

    function startMeter(stream) {
      stopMeter();
      audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      const src = audioCtx.createMediaStreamSource(stream);
      const analyser = audioCtx.createAnalyser();
      analyser.fftSize = 512;
      src.connect(analyser);
      const buf = new Float32Array(analyser.fftSize);
      const tick = () => {
        analyser.getFloatTimeDomainData(buf);
        let sum = 0;
        for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
        const rms = Math.sqrt(sum / buf.length);
        const pct = Math.min(100, Math.round(rms * 420));
        document.getElementById('meterFill').style.width = pct + '%';
        document.getElementById('meterTxt').textContent = pct + '%';
        meterRaf = requestAnimationFrame(tick);
      };
      tick();
    }

    function stopMeter() {
      if (meterRaf) cancelAnimationFrame(meterRaf);
      meterRaf = null;
      if (audioCtx) { audioCtx.close().catch(() => {}); audioCtx = null; }
      document.getElementById('meterFill').style.width = '0%';
      document.getElementById('meterTxt').textContent = '0%';
    }

    document.getElementById('testMicBtn').onclick = async () => {
      if (testStream) {
        testStream.getTracks().forEach(t => t.stop());
        testStream = null;
        stopMeter();
        document.getElementById('testMicBtn').textContent = 'Test Mic Level';
        return;
      }
      await refreshDevices();
      const devId = document.getElementById('micSelect').value;
      testStream = await navigator.mediaDevices.getUserMedia({
        audio: devId ? { deviceId: { exact: devId } } : true
      });
      startMeter(testStream);
      document.getElementById('testMicBtn').textContent = 'Stop Mic Test';
    };

    async function load() {
      const res = await fetch('/api/clips');
      const clips = await res.json();
      const done = clips.filter(c => c.saved).length;
      document.getElementById('summary').textContent =
        `Recorded ${done} / ${clips.length} clips to data/recordings/. Verify playback audio is audible before replying "done".`;
      const list = document.getElementById('list');
      list.innerHTML = '';
      for (const c of clips) {
        const div = document.createElement('div');
        div.className = 'card';
        const kb = Math.round(c.bytes / 1024);
        const badgeCls = !c.saved ? '' : (c.low_size_warning ? 'warn' : 'ok');
        const badgeTxt = !c.saved
          ? 'Pending'
          : (c.low_size_warning ? `Saved (${kb} KB — TOO SMALL, likely muted mic!)` : `Saved (${kb} KB · ${c.audio_file})`);

        div.innerHTML = `
          <div class="top">
            <strong>${c.label}</strong>
            <span class="badge ${badgeCls}">${badgeTxt}</span>
          </div>
          <div class="inst">${c.instructions}</div>
          <div class="text">${c.passage_text}</div>
          <div class="row">
            <button type="button" data-id="${c.id}">${c.saved ? 'Re-record Clip' : 'Start Recording'}</button>
            <label class="upload-lbl">Upload Audio File
              <input type="file" accept="audio/*" hidden data-up="${c.id}" />
            </label>
            <span class="timer" data-timer="${c.id}"></span>
          </div>
          ${c.saved ? `<audio controls src="/api/audio/${c.id}?t=${Date.now()}"></audio>` : ''}
        `;

        const btn = div.querySelector(`button[data-id="${c.id}"]`);
        const tEl = div.querySelector(`.timer[data-timer="${c.id}"]`);
        const upEl = div.querySelector(`input[data-up="${c.id}"]`);

        upEl.onchange = async (ev) => {
          const f = ev.target.files[0];
          if (!f) return;
          const fd = new FormData();
          fd.append('audio', f, f.name);
          await fetch('/api/save/' + c.id, { method: 'POST', body: fd });
          load();
        };

        btn.onclick = async () => {
          if (activeRec && activeRec.clipId === c.id) {
            activeRec.rec.stop();
            return;
          }
          if (activeRec) { alert('Stop current recording first.'); return; }
          if (testStream) {
            testStream.getTracks().forEach(t => t.stop());
            testStream = null;
            document.getElementById('testMicBtn').textContent = 'Test Mic Level';
          }
          await refreshDevices();
          const devId = document.getElementById('micSelect').value;
          const stream = await navigator.mediaDevices.getUserMedia({
            audio: devId ? { deviceId: { exact: devId } } : true
          });
          startMeter(stream);
          const mime = ['audio/webm;codecs=opus', 'audio/webm'].find(m => MediaRecorder.isTypeSupported(m)) || '';
          const rec = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
          const chunks = [];
          const start = Date.now();
          rec.ondataavailable = e => { if (e.data && e.data.size) chunks.push(e.data); };
          rec.onstop = async () => {
            clearInterval(activeRec.iv);
            stopMeter();
            stream.getTracks().forEach(t => t.stop());
            btn.classList.remove('rec');
            btn.textContent = 'Saving...';
            const fd = new FormData();
            fd.append('audio', new Blob(chunks, { type: rec.mimeType || 'audio/webm' }), c.id + '.webm');
            await fetch('/api/save/' + c.id, { method: 'POST', body: fd });
            activeRec = null;
            load();
          };
          const iv = setInterval(() => {
            tEl.textContent = ((Date.now() - start) / 1000).toFixed(1) + 's';
          }, 150);
          activeRec = { clipId: c.id, rec, iv };
          rec.start();
          btn.classList.add('rec');
          btn.textContent = 'Stop & Save';
        };
        list.appendChild(div);
      }
    }
    load();
  </script>
</body>
</html>"""
