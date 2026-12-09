const TRICKY_STORAGE_KEY = "vaniread_tricky_words_v1";

const state = {
  languages: [],
  passages: [],
  samples: [],
  activeLangFilter: "all",
  mode: "curated", // "curated" | "custom"
  currentResult: null,
  activeSampleId: null,
  activeAudioUrl: null,
  mediaRecorder: null,
  recordingChunks: [],
  recordingInterval: null,
  recordingStartMs: 0,
  retryRecorder: null,
  retryChunks: [],
  retryInterval: null,
  retryStartMs: 0,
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
  practiceWordsTags: document.getElementById("practiceWordsTags"),
  practiceBankActions: document.getElementById("practiceBankActions"),
  drillSavedWordsBtn: document.getElementById("drillSavedWordsBtn"),
  clearSavedWordsBtn: document.getElementById("clearSavedWordsBtn"),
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
  mistakeBreakdown: document.getElementById("mistakeBreakdown"),
  waveformCanvas: document.getElementById("waveformCanvas"),
  waveformSummary: document.getElementById("waveformSummary"),
  repeatChip: document.getElementById("repeatChip"),
  alignedWordsBox: document.getElementById("alignedWordsBox"),
  coachMeta: document.getElementById("coachMeta"),
  coachSpeed: document.getElementById("coachSpeed"),
  playCoachBtn: document.getElementById("playCoachBtn"),
  coachScriptText: document.getElementById("coachScriptText"),
  coachPlayer: document.getElementById("coachPlayer"),
  retryActionRow: document.getElementById("retryActionRow"),
  retryMicBtn: document.getElementById("retryMicBtn"),
  retryMicLabel: document.getElementById("retryMicLabel"),
  retryTimer: document.getElementById("retryTimer"),
  saveTrickyBtn: document.getElementById("saveTrickyBtn"),
  retryResultCard: document.getElementById("retryResultCard"),
  telemetryBody: document.getElementById("telemetryBody"),
  recallSummary: document.getElementById("recallSummary"),
};

function friendlyStatus(aw) {
  if (aw.status === "FLUENT") return "Clear";
  if (aw.status === "HESITATED") return "Long Pause";
  if (aw.status === "STUTTERED") return "Stuttered";
  if (aw.status === "OMITTED") return "Skipped";
  if (aw.status === "SUBSTITUTED") {
    return aw.error_kind === "close_sound" ? "Close Sound" : "Different Word";
  }
  return aw.status;
}

function loadTrickyWords() {
  try {
    const raw = localStorage.getItem(TRICKY_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function saveTrickyWordsList(words) {
  try {
    localStorage.setItem(TRICKY_STORAGE_KEY, JSON.stringify(words.slice(0, 24)));
  } catch {
    // Ignore storage quota errors in restricted browsing modes
  }
}

function addResultTrickyWords(data) {
  if (!data || !Array.isArray(data.aligned_words)) return;
  const current = loadTrickyWords();
  const existingSet = new Set(current.map((x) => `${x.language}:${x.word.toLowerCase()}`));
  for (const aw of data.aligned_words) {
    if (["SUBSTITUTED", "OMITTED", "STUTTERED"].includes(aw.status)) {
      const clean = aw.expected_raw.replace(/^["'“‘]+|["'”’.,?!।]+$/g, "");
      if (!clean) continue;
      const key = `${data.language}:${clean.toLowerCase()}`;
      if (!existingSet.has(key)) {
        existingSet.add(key);
        current.unshift({ word: clean, language: data.language || "en", reason: friendlyStatus(aw) });
      }
    }
  }
  saveTrickyWordsList(current);
  renderPracticeBank();
}

function renderPracticeBank() {
  const words = loadTrickyWords();
  if (!words.length) {
    els.practiceWordsTags.innerHTML =
      `<span class="muted-small">Words you miss or stumble on will show up here for extra practice.</span>`;
    els.practiceBankActions.classList.add("hidden");
    return;
  }
  els.practiceWordsTags.innerHTML = words
    .map((item) => `<span class="ptag" title="${escapeHtml(item.reason)}">${escapeHtml(item.word)}</span>`)
    .join("");
  els.practiceBankActions.classList.remove("hidden");
}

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
  const pills = [{ code: "all", native_name: "All Languages", name: "All Languages" }, ...curatedLangs];
  els.langFilterBar.innerHTML = "";
  for (const l of pills) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `lang-pill ${state.activeLangFilter === l.code ? "active" : ""}`;
    btn.textContent = l.native_name;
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
    .map((p) => `<option value="${p.id}">${escapeHtml(p.title)} (${p.word_count} words) · ${escapeHtml(p.grade_label)}</option>`)
    .join("");
  renderSelectedPassage();
}

function renderSelectedPassage() {
  const pid = els.passageSelect.value;
  const p = state.passages.find((x) => x.id === pid);
  els.passageDisplay.textContent = p ? p.text : "";
  els.refPlayer.classList.add("hidden");
  els.refAudioMeta.textContent = p
    ? `Listen to native ${p.language_name} pronunciation before recording`
    : "Listen to native pronunciation before recording";

  const hasTranslit = Boolean(p && p.transliteration);
  const hasGloss = Boolean(p && p.english_gloss);
  if (hasTranslit || hasGloss) {
    els.passageHelpers.classList.remove("hidden");
    if (hasTranslit) {
      els.passageTranslit.innerHTML = `<strong>How to read aloud:</strong> ${escapeHtml(p.transliteration)}`;
      els.passageTranslit.classList.remove("hidden");
    } else {
      els.passageTranslit.classList.add("hidden");
    }
    if (hasGloss) {
      els.passageGloss.innerHTML = `<strong>English meaning:</strong> ${escapeHtml(p.english_gloss)}`;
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

async function renderVoiceWaveform(audioSource, data) {
  const canvas = els.waveformCanvas;
  if (!canvas || !audioSource) {
    els.waveformSummary.textContent = "Voice rhythm unavailable for this clip.";
    return;
  }
  const ctx2d = canvas.getContext("2d");
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx || !ctx2d) {
    els.waveformSummary.textContent = "Browser audio waveform unavailable.";
    return;
  }

  els.waveformSummary.textContent = "Reading sound wave…";
  try {
    let arrayBuf;
    if (typeof audioSource === "string") {
      const resp = await fetch(audioSource);
      if (!resp.ok) throw new Error("fetch failed");
      arrayBuf = await resp.arrayBuffer();
    } else {
      arrayBuf = await audioSource.arrayBuffer();
    }

    const audioCtx = new AudioCtx();
    const audioBuf = await audioCtx.decodeAudioData(arrayBuf);
    await audioCtx.close().catch(() => {});

    const samples = audioBuf.getChannelData(0);
    const totalSec = audioBuf.duration || data.active_duration_s || 1.0;
    const barCount = 128;
    const step = Math.max(1, Math.floor(samples.length / barCount));

    const energies = [];
    let peak = 0.001;
    for (let i = 0; i < barCount; i++) {
      const start = i * step;
      const end = Math.min(samples.length, start + step);
      let sum = 0;
      for (let j = start; j < end; j++) sum += samples[j] * samples[j];
      const rms = Math.sqrt(sum / Math.max(1, end - start));
      energies.push(rms);
      if (rms > peak) peak = rms;
    }

    // Detect quiet valleys inside speaking span (>= 0.8s below 10% of peak energy)
    let quietBarStreak = 0;
    let quietValleys = 0;
    const barSec = totalSec / barCount;
    for (let i = 0; i < barCount; i++) {
      const normE = energies[i] / peak;
      if (normE < 0.1) {
        quietBarStreak += 1;
      } else {
        if (quietBarStreak * barSec >= 0.85) quietValleys += 1;
        quietBarStreak = 0;
      }
    }

    const dpr = window.devicePixelRatio || 1;
    const cssW = canvas.clientWidth || 640;
    const cssH = 68;
    canvas.width = cssW * dpr;
    canvas.height = cssH * dpr;
    ctx2d.scale(dpr, dpr);
    ctx2d.clearRect(0, 0, cssW, cssH);

    // Map flagged word windows onto timeline
    const spans = [];
    for (const aw of data.aligned_words || []) {
      if (aw.start_s !== null && aw.end_s !== null) {
        if (aw.status === "HESITATED" || aw.status === "STUTTERED") {
          const padStart = aw.status === "HESITATED" && aw.gap_before_s ? aw.start_s - aw.gap_before_s : aw.start_s;
          spans.push({ start: Math.max(0, padStart), end: aw.end_s, color: "#F59E0B" });
        } else if (aw.status === "SUBSTITUTED") {
          spans.push({ start: aw.start_s, end: aw.end_s, color: "#EF4444" });
        }
      }
    }

    const slotW = cssW / barCount;
    const barW = Math.max(2, slotW - 1.5);
    const midY = cssH / 2;

    for (let i = 0; i < barCount; i++) {
      const tMid = ((i + 0.5) / barCount) * totalSec;
      let fill = "#10B981"; // steady emerald
      for (const sp of spans) {
        if (tMid >= sp.start && tMid <= sp.end) {
          fill = sp.color;
          break;
        }
      }
      const norm = energies[i] / peak;
      const barH = Math.max(4, norm * (cssH - 14));
      const x = i * slotW;
      const y = midY - barH / 2;
      ctx2d.fillStyle = fill;
      ctx2d.beginPath();
      ctx2d.roundRect(x, y, barW, barH, 2);
      ctx2d.fill();
    }

    els.waveformSummary.textContent = `${totalSec.toFixed(1)}s recording · ${quietValleys} quiet gap${quietValleys === 1 ? "" : "s"} detected in audio`;
  } catch {
    els.waveformSummary.textContent = "Word timing checked cleanly (waveform preview skipped).";
  }
}

async function initApp() {
  renderPracticeBank();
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
      els.healthPill.textContent = `Voice Coach Ready (${health.live_calls_remaining_today} live checks left today)`;
      els.healthPill.className = "pill pill-ok";
    } else {
      els.healthPill.textContent = `Demo Mode (${health.cached_sample_count} sample clips ready)`;
      els.healthPill.className = "pill pill-accent";
    }

    state.languages = await langRes.json();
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
        `Checked on ${fullN} full-passage author recordings (+${recall.guardrail_clips_evaluated || 0} short clip check): ` +
        `caught ${recall.miscue_tp} of ${recall.miscue_tp + recall.miscue_fn} planned mistakes (${(recall.miscue_recall * 100).toFixed(1)}%), ` +
        `precision ${(recall.miscue_precision * 100).toFixed(1)}%, pause catch rate ${(recall.pause_recall * 100).toFixed(1)}%.`;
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
    els.healthPill.textContent = "Offline";
    showStatus(`Could not load the app: ${err.message}`, true);
  }
}

async function playReferenceAudio() {
  clearStatus();
  const { text, language } = getActivePassageTextAndLang();
  if (!text || text.split(/\s+/).length < 2) {
    showStatus("Pick a passage or type at least a couple of words first.", true);
    return;
  }
  els.listenNativeBtn.disabled = true;
  els.listenNativeBtn.textContent = "Loading Voice…";
  try {
    const res = await fetch("/api/reference-audio", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, language, speed: 0.92 }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Could not load voice (HTTP ${res.status})`);
    }
    const blob = await res.blob();
    els.refPlayer.src = URL.createObjectURL(blob);
    els.refPlayer.classList.remove("hidden");
    await els.refPlayer.play();
    els.refAudioMeta.textContent = "Playing native pronunciation (ElevenLabs)";
  } catch (err) {
    showStatus(err.message, true);
  } finally {
    els.listenNativeBtn.disabled = false;
    els.listenNativeBtn.textContent = "Hear How It Sounds";
  }
}

function renderSamples() {
  if (!state.samples.length) {
    els.samplesList.innerHTML =
      `<div class="muted-small">No example recordings saved yet. Record with your mic or upload an audio file above.</div>`;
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
        <span class="mono badge-model">English</span>
      </div>
      ${errItems ? `<ul class="sample-errors">${errItems}</ul>` : ""}
      <div class="sample-actions">
        <button type="button" class="btn btn-primary btn-sm" data-eval-sample="${s.id}">Check This Clip</button>
        ${s.audio_available ? `<button type="button" class="btn btn-secondary btn-sm" data-play-sample="${s.id}">Play Recording</button>` : ""}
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
  showStatus(`Checking "${sample.label}"…`);
  try {
    const res = await fetch(`/api/samples/${encodeURIComponent(sample.id)}/evaluate`, { method: "POST" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Could not check clip");
    state.activeSampleId = sample.cached_coach_available ? sample.id : null;
    state.activeAudioUrl = sample.audio_available ? `/api/samples/${encodeURIComponent(sample.id)}/audio` : null;
    clearStatus();
    els.retryResultCard.classList.add("hidden");
    renderEvaluation(data, false);
    if (state.activeAudioUrl) {
      renderVoiceWaveform(state.activeAudioUrl, data);
    }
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
      showStatus("Please type or paste at least 3 words first.", true);
      return;
    }
    form.append("custom_text", txt);
    form.append("custom_title", els.customTitle.value.trim() || "My Practice Text");
    form.append("language", els.customLanguage.value || "auto");
  } else {
    const p = state.passages.find((x) => x.id === els.passageSelect.value);
    form.append("passage_id", els.passageSelect.value);
    if (p) form.append("language", p.language);
  }

  showStatus("Listening to your recording and checking every word…");
  try {
    const res = await fetch("/api/evaluate", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
    state.activeSampleId = null;
    state.activeAudioUrl = null;
    clearStatus();
    els.retryResultCard.classList.add("hidden");
    renderEvaluation(data, true);
    renderVoiceWaveform(blob, data);
  } catch (err) {
    showStatus(err.message, true);
  }
}

function renderEvaluation(data, saveTrickyAutomatically = true) {
  state.currentResult = data;
  els.emptyReport.classList.add("hidden");
  els.reportBody.classList.remove("hidden");

  if (saveTrickyAutomatically) {
    addResultTrickyWords(data);
  }

  const langSpec = state.languages.find((l) => l.code === data.language);
  const langName = langSpec ? langSpec.name : data.language.toUpperCase();
  const isCached = data.stt_model_used.includes("cached");
  els.sttModelBadge.textContent = isCached
    ? `Saved Demo · ${langName}`
    : `Checked by ElevenLabs · ${langName}`;

  if (data.insufficient_sample) {
    els.insufficientBanner.textContent = "Too short to measure reading speed — please read a full sentence aloud and try again.";
    els.insufficientBanner.classList.remove("hidden");
  } else {
    els.insufficientBanner.classList.add("hidden");
  }

  els.kpiWcpm.textContent = `${data.wcpm}`;
  els.kpiFluentWcpm.textContent = `Smooth pace: ${data.fluent_wcpm}`;
  els.kpiAccuracy.textContent = `${data.accuracy_pct}%`;
  els.kpiWordsCorrect.textContent = `${data.words_correct} / ${data.expected_word_count} words`;
  els.kpiMiscues.textContent = `${data.substituted_count + data.omitted_count}`;
  els.kpiMiscueSplit.textContent = `Wrong: ${data.substituted_count} · Skipped: ${data.omitted_count}`;
  els.kpiHesitations.textContent = `${data.hesitated_count}`;
  els.kpiDuration.textContent = `Time: ${data.active_duration_s}s`;

  const breakdownParts = [];
  if (data.close_sound_count > 0) breakdownParts.push(`Close sound slip: ${data.close_sound_count}`);
  if (data.different_word_count > 0) breakdownParts.push(`Different word: ${data.different_word_count}`);
  if (data.stuttered_count > 0) breakdownParts.push(`Stuttered: ${data.stuttered_count}`);
  if (data.omitted_count > 0) breakdownParts.push(`Skipped: ${data.omitted_count}`);
  if (data.hesitated_count > 0) breakdownParts.push(`Long pauses: ${data.hesitated_count}`);

  if (breakdownParts.length) {
    els.mistakeBreakdown.innerHTML = `<strong>What happened:</strong> ${breakdownParts.join(" · ")}`;
    els.mistakeBreakdown.classList.remove("hidden");
  } else {
    els.mistakeBreakdown.innerHTML = `<strong>What happened:</strong> Clean reading — zero stumbles, mistakes, or long pauses.`;
    els.mistakeBreakdown.classList.remove("hidden");
  }

  if (data.self_repeat_count > 0) {
    els.repeatChip.textContent = `Repeated words: ${data.self_repeat_count}`;
    els.repeatChip.classList.remove("hidden");
  } else {
    els.repeatChip.classList.add("hidden");
  }

  els.alignedWordsBox.innerHTML = "";
  for (const aw of data.aligned_words) {
    const chip = document.createElement("span");
    let cssClass = aw.status;
    if (aw.status === "SUBSTITUTED" && aw.error_kind === "close_sound") {
      cssClass = "CLOSE_SOUND";
    }
    chip.className = `wchip ${cssClass}`;
    let extra = "";
    if (aw.status === "HESITATED" && aw.gap_before_s !== null) {
      extra = `<span class="wchip-tag">+${aw.gap_before_s.toFixed(1)}s pause</span>`;
    } else if (aw.status === "STUTTERED") {
      extra = `<span class="wchip-tag">stumbled “${escapeHtml(aw.spoken_word || "?")}”</span>`;
    } else if (aw.status === "SUBSTITUTED") {
      const verb = aw.error_kind === "close_sound" ? "close:" : "said";
      extra = `<span class="wchip-tag">${verb} “${escapeHtml(aw.spoken_word || "?")}”</span>`;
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
    ? "Play Practice Coach (Instant)"
    : "Play Practice Coach";

  const hasFlagged = Array.isArray(data.flagged_phrases) && data.flagged_phrases.length > 0;
  els.retryActionRow.classList.toggle("hidden", !hasFlagged);
  els.saveTrickyBtn.classList.toggle("hidden", !(hasFlagged && !saveTrickyAutomatically));

  els.telemetryBody.innerHTML = data.aligned_words
    .map((aw, idx) => {
      const span = aw.start_s !== null ? `${aw.start_s.toFixed(2)} – ${aw.end_s.toFixed(2)}` : "—";
      const gapStr = aw.gap_before_s !== null ? `${aw.gap_before_s.toFixed(2)} / ${aw.pause_threshold_s.toFixed(1)}` : `— / ${aw.pause_threshold_s.toFixed(1)}`;
      return `<tr>
        <td>${idx + 1}</td>
        <td>${escapeHtml(aw.expected_raw)}</td>
        <td>${escapeHtml(aw.spoken_word || "—")}</td>
        <td>${span}</td>
        <td>${gapStr}</td>
        <td>${friendlyStatus(aw)}</td>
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
      els.coachMeta.textContent = "Playing saved Practice Coach voice (uses no credits)";
      return;
    }

    els.playCoachBtn.textContent = "Creating Coach Voice…";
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
      throw new Error(err.detail || `Could not create voice (HTTP ${res.status})`);
    }
    const blob = await res.blob();
    els.coachPlayer.src = URL.createObjectURL(blob);
    els.coachPlayer.classList.remove("hidden");
    await els.coachPlayer.play();
    els.coachMeta.textContent = `Playing custom ElevenLabs Practice Coach at ${els.coachSpeed.value}× pace`;
  } catch (err) {
    showStatus(err.message, true);
  } finally {
    els.playCoachBtn.disabled = false;
    els.playCoachBtn.textContent = state.activeSampleId
      ? "Play Practice Coach (Instant)"
      : "Play Practice Coach";
  }
}

async function toggleMic() {
  if (state.mediaRecorder && state.mediaRecorder.state === "recording") {
    state.mediaRecorder.stop();
    return;
  }

  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    showStatus("Microphone requires HTTPS or localhost. Try Upload Recording or Demo Clips.", true);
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
      els.micLabel.textContent = "Start Recording";
      stream.getTracks().forEach((t) => t.stop());
      const outType = recorder.mimeType || "audio/webm";
      const ext = outType.includes("mp4") ? "m4a" : "webm";
      const blob = new Blob(state.recordingChunks, { type: outType });
      submitAudioBlob(blob, `live_reading.${ext}`);
    };

    recorder.start();
    els.micBtn.classList.add("recording");
    els.micLabel.textContent = "Stop & Check";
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

async function toggleRetryMic() {
  if (!state.currentResult || !state.currentResult.flagged_phrases.length) return;
  if (state.retryRecorder && state.retryRecorder.state === "recording") {
    state.retryRecorder.stop();
    return;
  }
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    showStatus("Microphone requires HTTPS or localhost for live retry.", true);
    return;
  }

  const prevAcc = state.currentResult.accuracy_pct;
  const targetPhrases = state.currentResult.flagged_phrases.join(". ");
  const targetLang = state.currentResult.language || "en";

  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mime = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"].find((m) => MediaRecorder.isTypeSupported(m)) || "";
    const rec = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
    state.retryChunks = [];
    state.retryRecorder = rec;
    state.retryStartMs = Date.now();

    rec.ondataavailable = (ev) => {
      if (ev.data && ev.data.size > 0) state.retryChunks.push(ev.data);
    };

    rec.onstop = async () => {
      clearInterval(state.retryInterval);
      els.retryMicBtn.classList.remove("recording");
      els.retryMicLabel.textContent = "Try Just These Tricky Parts";
      els.retryTimer.classList.add("hidden");
      stream.getTracks().forEach((t) => t.stop());

      const outType = rec.mimeType || "audio/webm";
      const blob = new Blob(state.retryChunks, { type: outType });
      const fd = new FormData();
      fd.append("audio", blob, "retry.webm");
      fd.append("custom_text", targetPhrases);
      fd.append("custom_title", "Tricky Parts Retry");
      fd.append("language", targetLang);

      els.retryResultCard.textContent = "Checking your retry…";
      els.retryResultCard.className = "retry-card";
      try {
        const res = await fetch("/api/evaluate", { method: "POST", body: fd });
        const retryData = await res.json();
        if (!res.ok) throw new Error(retryData.detail || "Retry check failed");
        const improved = retryData.accuracy_pct >= 90;
        els.retryResultCard.className = `retry-card ${improved ? "" : "needs-more"}`;
        els.retryResultCard.innerHTML =
          `<strong>Before vs. After Progress:</strong> Full read <strong>${prevAcc}% right</strong> → ` +
          `Tricky parts retry <strong>${retryData.accuracy_pct}% right</strong> ` +
          `(${retryData.words_correct}/${retryData.expected_word_count} words clear). ` +
          `${improved ? "Nice improvement!" : "Listen to the coach once more and try again."}`;
      } catch (err) {
        els.retryResultCard.className = "retry-card needs-more";
        els.retryResultCard.textContent = err.message;
      }
    };

    rec.start();
    els.retryMicBtn.classList.add("recording");
    els.retryMicLabel.textContent = "Stop Retry";
    els.retryTimer.classList.remove("hidden");
    state.retryInterval = setInterval(() => {
      const sec = Math.floor((Date.now() - state.retryStartMs) / 1000);
      els.retryTimer.textContent = `00:${String(sec).padStart(2, "0")}`;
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
els.retryMicBtn.addEventListener("click", toggleRetryMic);
els.playCoachBtn.addEventListener("click", playCoachAudio);
els.saveTrickyBtn.addEventListener("click", () => {
  if (state.currentResult) addResultTrickyWords(state.currentResult);
});
els.drillSavedWordsBtn.addEventListener("click", () => {
  const words = loadTrickyWords();
  if (!words.length) return;
  setMode("custom");
  els.customLanguage.value = words[0].language || "auto";
  els.customTitle.value = "My Tricky Words Practice";
  els.customText.value = words.map((w) => w.word).join(". ") + ".";
});
els.clearSavedWordsBtn.addEventListener("click", () => {
  saveTrickyWordsList([]);
  renderPracticeBank();
});
els.audioUpload.addEventListener("change", (ev) => {
  const file = ev.target.files?.[0];
  if (file) submitAudioBlob(file, file.name);
  ev.target.value = "";
});

initApp();
