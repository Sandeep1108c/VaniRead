const state = {
  languages: [],
  passages: [],
  samples: [],
  activeLangFilter: "all",
  mode: "curated", // "curated" | "custom"
  currentResult: null,
  activeSampleId: null,
  mediaRecorder: null,
  recordingChunks: [],
  recordingInterval: null,
  recordingStartMs: 0,
};

const els = {
  healthPill: document.getElementById("healthPill"),
  tabCurated: document.getElementById("tabCurated"),
  tabCustom: document.getElementById("tabCustom"),
  curatedBox: document.getElementById("curatedBox"),
  customBox: document.getElementById("customBox"),
  langFilterBar: document.getElementById("langFilterBar"),
  passageSelect: document.getElementById("passageSelect"),
  passageDisplay: document.getElementById("passageDisplay"),
  passageHelpers: document.getElementById("passageHelpers"),
  passageTranslit: document.getElementById("passageTranslit"),
  passageGloss: document.getElementById("passageGloss"),
  customLanguage: document.getElementById("customLanguage"),
  customTitle: document.getElementById("customTitle"),
  customText: document.getElementById("customText"),
  listenNativeBtn: document.getElementById("listenNativeBtn"),
  refAudioMeta: document.getElementById("refAudioMeta"),
  refPlayer: document.getElementById("refPlayer"),
  micBtn: document.getElementById("micBtn"),
  micLabel: document.getElementById("micLabel"),
  micTimer: document.getElementById("micTimer"),
  audioUpload: document.getElementById("audioUpload"),
  evalStatus: document.getElementById("evalStatus"),
  samplesList: document.getElementById("samplesList"),
  sttModelBadge: document.getElementById("sttModelBadge"),
  emptyReport: document.getElementById("emptyReport"),
  reportBody: document.getElementById("reportBody"),
  insufficientBanner: document.getElementById("insufficientBanner"),
  kpiWcpm: document.getElementById("kpiWcpm"),
  kpiFluentWcpm: document.getElementById("kpiFluentWcpm"),
  kpiAccuracy: document.getElementById("kpiAccuracy"),
  kpiWordsCorrect: document.getElementById("kpiWordsCorrect"),
  kpiMiscues: document.getElementById("kpiMiscues"),
  kpiMiscueSplit: document.getElementById("kpiMiscueSplit"),
  kpiHesitations: document.getElementById("kpiHesitations"),
  kpiDuration: document.getElementById("kpiDuration"),
  repeatChip: document.getElementById("repeatChip"),
  alignedWordsBox: document.getElementById("alignedWordsBox"),
  coachMeta: document.getElementById("coachMeta"),
  coachSpeed: document.getElementById("coachSpeed"),
  playCoachBtn: document.getElementById("playCoachBtn"),
  coachScriptText: document.getElementById("coachScriptText"),
  coachPlayer: document.getElementById("coachPlayer"),
  telemetryBody: document.getElementById("telemetryBody"),
  recallSummary: document.getElementById("recallSummary"),
};

function showStatus(msg, isError = false) {
  els.evalStatus.textContent = msg;
  els.evalStatus.classList.remove("hidden", "error");
  if (isError) els.evalStatus.classList.add("error");
}

function clearStatus() {
  els.evalStatus.classList.add("hidden");
}

function setMode(mode) {
  state.mode = mode;
  els.tabCurated.classList.toggle("active", mode === "curated");
  els.tabCustom.classList.toggle("active", mode === "custom");
  els.curatedBox.classList.toggle("hidden", mode !== "curated");
  els.customBox.classList.toggle("hidden", mode !== "custom");
  els.refPlayer.classList.add("hidden");
}

function renderLanguageFilterBar() {
  const curatedLangs = state.languages.filter((l) => l.has_curated_passages);
  const pills = [{ code: "all", native_name: "All", name: "All" }, ...curatedLangs];
  els.langFilterBar.innerHTML = "";
  for (const l of pills) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `lang-pill ${state.activeLangFilter === l.code ? "active" : ""}`;
    btn.textContent = l.code === "all" ? "All Languages" : l.native_name;
    btn.title = l.name;
    btn.addEventListener("click", () => {
      state.activeLangFilter = l.code;
      renderLanguageFilterBar();
      renderPassageDropdown();
    });
    els.langFilterBar.appendChild(btn);
  }
}

function renderPassageDropdown() {
  const filtered =
    state.activeLangFilter === "all"
      ? state.passages
      : state.passages.filter((p) => p.language === state.activeLangFilter);
  els.passageSelect.innerHTML = filtered
    .map((p) => `<option value="${p.id}">${escapeHtml(p.title)} (${p.word_count}w) — ${escapeHtml(p.grade_label)}</option>`)
    .join("");
  renderSelectedPassage();
}

function renderSelectedPassage() {
  const pid = els.passageSelect.value;
  const p = state.passages.find((x) => x.id === pid);
  els.passageDisplay.textContent = p ? p.text : "";
  els.refPlayer.classList.add("hidden");
  els.refAudioMeta.textContent = p
    ? `Hear fluent ${p.language_name} pronunciation before recording`
    : "Hear fluent speed before recording";

  const hasTranslit = Boolean(p && p.transliteration);
  const hasGloss = Boolean(p && p.english_gloss);
  if (hasTranslit || hasGloss) {
    els.passageHelpers.classList.remove("hidden");
    if (hasTranslit) {
      els.passageTranslit.innerHTML = `<strong>Pronunciation guide:</strong> ${escapeHtml(p.transliteration)}`;
      els.passageTranslit.classList.remove("hidden");
    } else {
      els.passageTranslit.classList.add("hidden");
    }
    if (hasGloss) {
      els.passageGloss.innerHTML = `<strong>Meaning:</strong> ${escapeHtml(p.english_gloss)}`;
      els.passageGloss.classList.remove("hidden");
    } else {
      els.passageGloss.classList.add("hidden");
    }
  } else {
    els.passageHelpers.classList.add("hidden");
  }
}

function getActivePassageTextAndLang() {
  if (state.mode === "custom") {
    return {
      text: els.customText.value.trim(),
      language: els.customLanguage.value || "auto",
    };
  }
  const p = state.passages.find((x) => x.id === els.passageSelect.value);
  return {
    text: p ? p.text : "",
    language: p ? p.language : "en",
  };
}

async function initApp() {
  try {
    const [healthRes, langRes, passRes, sampRes, recRes] = await Promise.all([
      fetch("/api/health"),
      fetch("/api/languages"),
      fetch("/api/passages"),
      fetch("/api/samples"),
      fetch("/api/recall-report"),
    ]);

    const health = await healthRes.json();
    if (health.elevenlabs_configured) {
      els.healthPill.textContent = `ElevenLabs Live Ready (${health.live_calls_remaining_today} calls/day left)`;
      els.healthPill.className = "pill pill-ok";
    } else {
      els.healthPill.textContent = `Cached Mode (${health.cached_sample_count} samples ready)`;
      els.healthPill.className = "pill pill-accent";
    }

    state.languages = await langRes.json();
    // Custom language selector puts Auto-Detect first, then specific languages
    const autoOpt = state.languages.find((l) => l.code === "auto");
    const otherOpts = state.languages.filter((l) => l.code !== "auto");
    const orderedCustom = autoOpt ? [autoOpt, ...otherOpts] : otherOpts;
    els.customLanguage.innerHTML = orderedCustom
      .map((l) => `<option value="${l.code}">${escapeHtml(l.name)} (${escapeHtml(l.native_name)})</option>`)
      .join("");

    state.passages = await passRes.json();
    renderLanguageFilterBar();
    renderPassageDropdown();

    state.samples = await sampRes.json();
    renderSamples();

    const recall = await recRes.json();
    if (recall.available) {
      const fullN = recall.full_passage_clips_evaluated || recall.clips_evaluated;
      els.recallSummary.textContent =
        `Measured on ${fullN} full-passage adult-simulated clips (+${recall.guardrail_clips_evaluated || 0} short guardrail clip): ` +
        `Miscue Recall ${(recall.miscue_recall * 100).toFixed(1)}% (${recall.miscue_tp}/${recall.miscue_tp + recall.miscue_fn}), ` +
        `Miscue Precision ${(recall.miscue_precision * 100).toFixed(1)}%, ` +
        `Pause Recall ${(recall.pause_recall * 100).toFixed(1)}%.`;
    } else {
      els.recallSummary.textContent = recall.message;
    }

    const params = new URLSearchParams(window.location.search);
    const demoId = params.get("demo");
    if (demoId) {
      const hit = state.samples.find((s) => s.id === demoId);
      if (hit) {
        await evaluateSample(hit);
        if (params.get("telemetry") === "1") {
          const det = document.querySelector(".telemetry-details");
          if (det) det.open = true;
        }
      }
    }
  } catch (err) {
    els.healthPill.textContent = "Server error";
    showStatus(`Failed to initialize app: ${err.message}`, true);
  }
}

async function playReferenceAudio() {
  clearStatus();
  const { text, language } = getActivePassageTextAndLang();
  if (!text || text.split(/\s+/).length < 2) {
    showStatus("Enter or select a passage first to hear native pronunciation.", true);
    return;
  }
  els.listenNativeBtn.disabled = true;
  els.listenNativeBtn.textContent = "Synthesizing Native Pronunciation…";
  try {
    const res = await fetch("/api/reference-audio", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, language, speed: 0.92 }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `TTS HTTP ${res.status}`);
    }
    const ttsModel = res.headers.get("X-ElevenLabs-TTS-Model") || "elevenlabs-tts";
    const blob = await res.blob();
    els.refPlayer.src = URL.createObjectURL(blob);
    els.refPlayer.classList.remove("hidden");
    await els.refPlayer.play();
    els.refAudioMeta.textContent = `Native model pronunciation via ElevenLabs (${ttsModel})`;
  } catch (err) {
    showStatus(err.message, true);
  } finally {
    els.listenNativeBtn.disabled = false;
    els.listenNativeBtn.textContent = "Listen to Native Pronunciation (ElevenLabs)";
  }
}

function renderSamples() {
  if (!state.samples.length) {
    els.samplesList.innerHTML =
      `<div class="muted-small">No cached audio samples captured yet. Use Live Mic or Upload Audio above with your ElevenLabs key.</div>`;
    return;
  }

  els.samplesList.innerHTML = "";
  for (const s of state.samples) {
    const card = document.createElement("div");
    card.className = "sample-item";

    const errItems = (s.scripted_errors || [])
      .map((e) => `<li>${escapeHtml(e)}</li>`)
      .join("");

    card.innerHTML = `
      <div class="sample-top">
        <div>
          <div class="sample-title">${escapeHtml(s.label)}</div>
          <div class="sample-prov">${escapeHtml(s.provenance)}</div>
        </div>
        <span class="mono badge-model">${escapeHtml(s.stt_model_used || "scribe")}</span>
      </div>
      ${errItems ? `<ul class="sample-errors">${errItems}</ul>` : ""}
      <div class="sample-actions">
        <button type="button" class="btn btn-primary btn-sm" data-eval-sample="${s.id}">Run Cached Diagnostic</button>
        ${s.audio_available ? `<button type="button" class="btn btn-secondary btn-sm" data-play-sample="${s.id}">Listen to Reader Audio</button>` : ""}
      </div>
      <audio class="audio-player hidden" controls data-sample-audio="${s.id}"></audio>
    `;

    card.querySelector(`[data-eval-sample="${s.id}"]`).addEventListener("click", () => evaluateSample(s));
    const playBtn = card.querySelector(`[data-play-sample="${s.id}"]`);
    if (playBtn) {
      playBtn.addEventListener("click", () => {
        const audioEl = card.querySelector(`[data-sample-audio="${s.id}"]`);
        audioEl.src = `/api/samples/${encodeURIComponent(s.id)}/audio`;
        audioEl.classList.remove("hidden");
        audioEl.play();
      });
    }
    els.samplesList.appendChild(card);
  }
}

async function evaluateSample(sample) {
  clearStatus();
  setMode("curated");
  state.activeLangFilter = "all";
  renderLanguageFilterBar();
  renderPassageDropdown();
  if (sample.passage_id) {
    els.passageSelect.value = sample.passage_id;
    renderSelectedPassage();
  }
  showStatus(`Evaluating cached sample "${sample.label}"…`);
  try {
    const res = await fetch(`/api/samples/${encodeURIComponent(sample.id)}/evaluate`, { method: "POST" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Evaluation failed");
    state.activeSampleId = sample.cached_coach_available ? sample.id : null;
    clearStatus();
    renderEvaluation(data);
  } catch (err) {
    showStatus(err.message, true);
  }
}

async function submitAudioBlob(blob, filename) {
  const form = new FormData();
  form.append("audio", blob, filename);
  if (state.mode === "custom") {
    const txt = els.customText.value.trim();
    if (!txt || txt.split(/\s+/).length < 3) {
      showStatus("Please enter at least 3 words in your Custom Practice Text first.", true);
      return;
    }
    form.append("custom_text", txt);
    form.append("custom_title", els.customTitle.value.trim() || "Custom Practice Passage");
    form.append("language", els.customLanguage.value || "auto");
  } else {
    const p = state.passages.find((x) => x.id === els.passageSelect.value);
    form.append("passage_id", els.passageSelect.value);
    if (p) form.append("language", p.language);
  }

  showStatus("Transcribing with ElevenLabs Scribe & running Unicode Needleman–Wunsch alignment…");
  try {
    const res = await fetch("/api/evaluate", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
    state.activeSampleId = null;
    clearStatus();
    renderEvaluation(data);
  } catch (err) {
    showStatus(err.message, true);
  }
}

function renderEvaluation(data) {
  state.currentResult = data;
  els.emptyReport.classList.add("hidden");
  els.reportBody.classList.remove("hidden");
  const langLabel = data.detected_language ? `${data.language} (heard: ${data.detected_language})` : data.language;
  els.sttModelBadge.textContent = `STT: ${data.stt_model_used} · ${langLabel}`;

  if (data.insufficient_sample) {
    els.insufficientBanner.textContent = data.insufficient_reason || "Sample too short for reliable WCPM.";
    els.insufficientBanner.classList.remove("hidden");
  } else {
    els.insufficientBanner.classList.add("hidden");
  }

  els.kpiWcpm.textContent = `${data.wcpm}`;
  els.kpiFluentWcpm.textContent = `Fluent only: ${data.fluent_wcpm}`;
  els.kpiAccuracy.textContent = `${data.accuracy_pct}%`;
  els.kpiWordsCorrect.textContent = `${data.words_correct} / ${data.expected_word_count} words`;
  els.kpiMiscues.textContent = `${data.substituted_count + data.omitted_count}`;
  els.kpiMiscueSplit.textContent = `Sub: ${data.substituted_count} · Omit: ${data.omitted_count}`;
  els.kpiHesitations.textContent = `${data.hesitated_count}`;
  els.kpiDuration.textContent = `Active span: ${data.active_duration_s}s`;

  if (data.self_repeat_count > 0) {
    els.repeatChip.textContent = `Self-repeats: ${data.self_repeat_count}`;
    els.repeatChip.classList.remove("hidden");
  } else {
    els.repeatChip.classList.add("hidden");
  }

  els.alignedWordsBox.innerHTML = "";
  for (const aw of data.aligned_words) {
    const chip = document.createElement("span");
    chip.className = `wchip ${aw.status}`;
    let extra = "";
    if (aw.status === "HESITATED" && aw.gap_before_s !== null) {
      extra = `<span class="wchip-tag">+${aw.gap_before_s.toFixed(2)}s</span>`;
    } else if (aw.status === "SUBSTITUTED") {
      extra = `<span class="wchip-tag">→ ${escapeHtml(aw.spoken_word || "?")}</span>`;
    } else if (aw.self_repeats_before > 0) {
      extra = `<span class="wchip-tag">×${aw.self_repeats_before + 1}</span>`;
    }
    chip.innerHTML = `${escapeHtml(aw.expected_raw)}${extra}`;
    els.alignedWordsBox.appendChild(chip);
  }

  els.coachScriptText.textContent = data.coach_script;
  els.coachPlayer.classList.add("hidden");
  els.coachPlayer.removeAttribute("src");
  els.playCoachBtn.textContent = state.activeSampleId
    ? "Play Cached ElevenLabs Coach (0 Credits)"
    : "Generate & Play ElevenLabs Coach";

  els.telemetryBody.innerHTML = data.aligned_words
    .map((aw, idx) => {
      const span = aw.start_s !== null ? `${aw.start_s.toFixed(2)} → ${aw.end_s.toFixed(2)}` : "—";
      const gapStr = aw.gap_before_s !== null ? `${aw.gap_before_s.toFixed(2)} / ${aw.pause_threshold_s.toFixed(1)}` : `— / ${aw.pause_threshold_s.toFixed(1)}`;
      return `<tr>
        <td>${idx + 1}</td>
        <td>${escapeHtml(aw.expected_raw)}</td>
        <td>${escapeHtml(aw.spoken_word || "—")}</td>
        <td>${span}</td>
        <td>${gapStr}</td>
        <td>${aw.status}</td>
      </tr>`;
    })
    .join("");
}

async function playCoachAudio() {
  if (!state.currentResult) return;
  els.playCoachBtn.disabled = true;
  try {
    if (state.activeSampleId) {
      const url = `/api/samples/${encodeURIComponent(state.activeSampleId)}/coach-audio`;
      els.coachPlayer.src = url;
      els.coachPlayer.classList.remove("hidden");
      await els.coachPlayer.play();
      els.coachMeta.textContent = "Playing pre-cached authentic ElevenLabs Echo Coach audio (0 live credits)";
      return;
    }

    els.playCoachBtn.textContent = "Synthesizing ElevenLabs Voice…";
    const coachLang = state.currentResult.language === "auto" && state.currentResult.detected_language
      ? state.currentResult.detected_language
      : (state.currentResult.language || "en");

    const res = await fetch("/api/coach-audio", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        coach_script: state.currentResult.coach_script,
        language: coachLang,
        speed: parseFloat(els.coachSpeed.value || "0.88"),
      }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `TTS HTTP ${res.status}`);
    }
    const ttsModel = res.headers.get("X-ElevenLabs-TTS-Model") || "elevenlabs-tts";
    const blob = await res.blob();
    els.coachPlayer.src = URL.createObjectURL(blob);
    els.coachPlayer.classList.remove("hidden");
    await els.coachPlayer.play();
    els.coachMeta.textContent = `Synthesized live via ElevenLabs (${ttsModel}) at ${els.coachSpeed.value}× pace`;
  } catch (err) {
    showStatus(err.message, true);
  } finally {
    els.playCoachBtn.disabled = false;
    els.playCoachBtn.textContent = state.activeSampleId
      ? "Play Cached ElevenLabs Coach (0 Credits)"
      : "Generate & Play ElevenLabs Coach";
  }
}

async function toggleMic() {
  if (state.mediaRecorder && state.mediaRecorder.state === "recording") {
    state.mediaRecorder.stop();
    return;
  }

  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    showStatus("Microphone API requires HTTPS or localhost. Use Upload Audio or Cached Samples.", true);
    return;
  }

  clearStatus();
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mimeCandidates = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"];
    const mimeType = mimeCandidates.find((m) => MediaRecorder.isTypeSupported(m)) || "";
    const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);

    state.recordingChunks = [];
    state.mediaRecorder = recorder;
    state.recordingStartMs = Date.now();

    recorder.ondataavailable = (ev) => {
      if (ev.data && ev.data.size > 0) state.recordingChunks.push(ev.data);
    };

    recorder.onstop = () => {
      clearInterval(state.recordingInterval);
      els.micBtn.classList.remove("recording");
      els.micLabel.textContent = "Record Speech (Mic)";
      stream.getTracks().forEach((t) => t.stop());
      const outType = recorder.mimeType || "audio/webm";
      const ext = outType.includes("mp4") ? "m4a" : "webm";
      const blob = new Blob(state.recordingChunks, { type: outType });
      submitAudioBlob(blob, `live_reading.${ext}`);
    };

    recorder.start();
    els.micBtn.classList.add("recording");
    els.micLabel.textContent = "Stop & Evaluate";
    state.recordingInterval = setInterval(() => {
      const sec = Math.floor((Date.now() - state.recordingStartMs) / 1000);
      const mm = String(Math.floor(sec / 60)).padStart(2, "0");
      const ss = String(sec % 60).padStart(2, "0");
      els.micTimer.textContent = `${mm}:${ss}`;
    }, 250);
  } catch (err) {
    showStatus(`Microphone permission error: ${err.message}`, true);
  }
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

els.tabCurated.addEventListener("click", () => setMode("curated"));
els.tabCustom.addEventListener("click", () => setMode("custom"));
els.passageSelect.addEventListener("change", renderSelectedPassage);
els.listenNativeBtn.addEventListener("click", playReferenceAudio);
els.micBtn.addEventListener("click", toggleMic);
els.playCoachBtn.addEventListener("click", playCoachAudio);
els.audioUpload.addEventListener("change", (ev) => {
  const file = ev.target.files?.[0];
  if (file) submitAudioBlob(file, file.name);
  ev.target.value = "";
});

initApp();
