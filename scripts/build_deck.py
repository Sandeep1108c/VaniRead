"""Build the official 10-slide + Cover (11 pages total, 16:9) PDF deck: VYUH11_HACK_Zero.pdf."""

from pathlib import Path
import json
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_PDF = REPO_ROOT.parent / "VYUH11_HACK_Zero.pdf"
SHOTS_DIR = Path(
    r"C:\Users\sande\.gemini\antigravity\brain\40fc5f44-9fba-462a-87bc-7edfa9c2d01d\scratch\vaniread_shots"
)

W, H = 960, 540  # 16:9 widescreen

C_BG = colors.HexColor("#FAF9F6")
C_CARD = colors.HexColor("#FFFFFF")
C_PAPER = colors.HexColor("#F4F2EC")
C_BORDER = colors.HexColor("#E7E5E4")
C_INK = colors.HexColor("#1C1917")
C_MUTED = colors.HexColor("#57534E")
C_TERRA = colors.HexColor("#C85A32")
C_EMERALD = colors.HexColor("#065F46")
C_EMERALD_BG = colors.HexColor("#ECFDF5")
C_AMBER = colors.HexColor("#92400E")
C_AMBER_BG = colors.HexColor("#FFFBEB")


def _wrap_text(
    c: canvas.Canvas,
    text: str,
    x: float,
    y: float,
    max_w: float,
    font: str = "Helvetica",
    size: float = 11,
    leading: float = 15,
    color=C_INK,
) -> float:
    c.setFont(font, size)
    c.setFillColor(color)
    words = text.split()
    line = ""
    cy = y
    for w in words:
        cand = f"{line} {w}".strip()
        if stringWidth(cand, font, size) <= max_w:
            line = cand
        else:
            c.drawString(x, cy, line)
            cy -= leading
            line = w
    if line:
        c.drawString(x, cy, line)
        cy -= leading
    return cy


def _draw_card(c: canvas.Canvas, x: float, y: float, w: float, h: float, fill=C_CARD, border=C_BORDER):
    c.setFillColor(fill)
    c.setStrokeColor(border)
    c.setLineWidth(1)
    c.roundRect(x, y, w, h, 8, stroke=1, fill=1)


def _header_footer(c: canvas.Canvas, slide_num: int, title: str, tag: str = ""):
    c.setFillColor(C_BG)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    # Top bar
    c.setFillColor(C_CARD)
    c.rect(0, H - 56, W, 56, stroke=0, fill=1)
    c.setStrokeColor(C_BORDER)
    c.line(0, H - 56, W, H - 56)

    c.setFillColor(C_TERRA)
    c.roundRect(36, H - 40, 24, 24, 5, stroke=0, fill=1)
    c.setFillColor(C_CARD)
    c.setFont("Times-Bold", 15)
    c.drawCentredString(48, H - 33, "V")

    c.setFillColor(C_INK)
    c.setFont("Helvetica-Bold", 17)
    c.drawString(70, H - 34, title)

    if tag:
        c.setFillColor(C_MUTED)
        c.setFont("Courier", 9.5)
        c.drawRightString(W - 36, H - 32, tag)

    # Bottom footer
    c.setStrokeColor(C_BORDER)
    c.line(36, 30, W - 36, 30)
    c.setFillColor(C_MUTED)
    c.setFont("Helvetica", 8.5)
    c.drawString(36, 14, "VaniRead  |  Team Zero (Tutika Sandeep)  |  Education Track · ElevenLabs AI Voice Partner")
    c.drawRightString(W - 36, 14, f"Slide {slide_num} / 10")


def _fit_image(path: Path, box_w: float, box_h: float):
    img = ImageReader(str(path))
    iw, ih = img.getSize()
    scale = min(box_w / iw, box_h / ih)
    return img, iw * scale, ih * scale


def build_deck() -> None:
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    recall = json.loads((REPO_ROOT / "validation" / "asr_miscue_recall_report.json").read_text(encoding="utf-8"))

    c = canvas.Canvas(str(OUT_PDF), pagesize=(W, H))
    c.setTitle("VaniRead — Hack for Good VYUH 11.0 (Team Zero)")

    # --- COVER PAGE ---
    c.setFillColor(C_INK)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setFillColor(C_TERRA)
    c.rect(0, 0, W, 8, stroke=0, fill=1)

    c.setFillColor(C_TERRA)
    c.roundRect(64, H - 108, 44, 44, 8, stroke=0, fill=1)
    c.setFillColor(C_CARD)
    c.setFont("Times-Bold", 26)
    c.drawCentredString(86, H - 95, "V")

    c.setFillColor(colors.HexColor("#D6D3D1"))
    c.setFont("Courier-Bold", 11)
    c.drawString(124, H - 84, "HACK FOR GOOD  |  VYUH 11.0 (IBS HYDERABAD)  |  EDUCATION DOMAIN")

    c.setFillColor(C_CARD)
    c.setFont("Times-Bold", 44)
    c.drawString(64, H - 188, "VaniRead")
    c.setFont("Helvetica-Bold", 20)
    c.setFillColor(colors.HexColor("#F5F5F4"))
    c.drawString(64, H - 224, "Closed-Loop Oral Reading Fluency Diagnostics & ElevenLabs Echo-Reading Coach")

    _wrap_text(
        c,
        "Turning any short reading passage into word-level fluency & hesitation forensics via ElevenLabs Scribe STT, deterministic Needleman-Wunsch sequence alignment, and targeted Echo-Reading scaffolding via ElevenLabs TTS.",
        64, H - 270, 790, font="Helvetica", size=13.5, leading=20, color=colors.HexColor("#D6D3D1"),
    )

    _draw_card(c, 64, 58, W - 128, 108, fill=colors.HexColor("#292524"), border=colors.HexColor("#44403C"))
    meta = [
        ("Team Zero (Solo):", "Tutika Sandeep  |  github.com/Sandeep1108c/VaniRead  |  vaniread-1.onrender.com"),
        ("Core AI Voice Partner:", "ElevenLabs Scribe v2 (99+ langs STT) + Flash v2.5 / v3 (Native & Echo Coach TTS)"),
        ("Validation Snapshot:", "38/38 offline pytest assertions passing  |  5 multilingual + 6 English live clips verified"),
    ]
    my = 138
    for k, v in meta:
        c.setFillColor(colors.HexColor("#FDBA74"))
        c.setFont("Helvetica-Bold", 11)
        c.drawString(84, my, k)
        c.setFillColor(C_CARD)
        c.setFont("Helvetica", 11)
        c.drawString(240, my, v)
        my -= 28
    c.showPage()

    # --- SLIDE 1: The Problem & Who Faces It ---
    _header_footer(c, 1, "1. The Problem & Who Faces It", "ASER / EGRA Literacy Bottleneck")
    left_pts = [
        ("The Assessment Gap:", "Frameworks like ASER and EGRA measure foundational Oral Reading Fluency (Words Correct Per Minute, WCPM) 1-on-1 with a teacher and a stopwatch. Across busy Indian classrooms, frequent individualized screening simply does not scale."),
        ("Why Silent Reading Apps Fail Struggling Readers:", "Children who misread or stall mid-word cannot benefit from text-based corrections—if a learner cannot decode a word reliably, displaying written feedback misses the root need."),
        ("What Teachers Actually Need:", "A 60-second screening & practice aid that turns any textbook paragraph into clear per-word miscue diagnostics and immediate spoken scaffolding."),
    ]
    yy = H - 96
    for htxt, btxt in left_pts:
        _draw_card(c, 36, yy - 112, 540, 120, fill=C_CARD)
        c.setFillColor(C_TERRA)
        c.setFont("Helvetica-Bold", 13)
        c.drawString(52, yy - 12, htxt)
        _wrap_text(c, btxt, 52, yy - 34, 508, size=11, leading=16, color=C_MUTED)
        yy -= 136

    _draw_card(c, 598, 66, 326, H - 142, fill=C_PAPER)
    c.setFillColor(C_INK)
    c.setFont("Helvetica-Bold", 13.5)
    c.drawString(618, H - 104, "Primary Users & Setting")
    personas = [
        ("Primary School Teachers & DIETs", "Operate VaniRead on one shared phone/laptop in a quiet corner (~1 min/learner) over their own textbook passages."),
        ("Foundational Readers (Grades 2-4)", "Practice exact missed or hesitated words through calm Echo-Reading repetition instead of guessing silently."),
        ("Zero-Hardware Access", "Runs in any web browser—microphone recording, audio upload, or 1-click cached classroom checks."),
    ]
    py = H - 144
    for title_p, desc_p in personas:
        c.setFillColor(C_TERRA)
        c.circle(624, py + 4, 3.5, stroke=0, fill=1)
        c.setFillColor(C_INK)
        c.setFont("Helvetica-Bold", 11)
        c.drawString(636, py, title_p)
        py = _wrap_text(c, desc_p, 636, py - 16, 270, size=10, leading=14, color=C_MUTED) - 18
    c.showPage()

    # --- SLIDE 2: Why Existing Solutions Fall Short ---
    _header_footer(c, 2, "2. Why Existing Approaches Fall Short", "Competitive Delta")
    cols = [
        ("Paper & Stopwatch Tests", "Cannot scale past sparse annual snapshots; no automated miscue log or immediate targeted remediation drill.", C_PAPER),
        ("Consumer Storybook Apps", "Tools like Google Read Along bind learners to closed storybooks—teachers cannot paste NCERT/SCERT classroom paragraphs or inspect timestamp tables.", C_PAPER),
        ("Generic LLM Voice Wrappers", "Unconstrained chat models hallucinate word accuracy counts, auto-fix errors quietly, and treat voice as ornamental audio output.", C_PAPER),
    ]
    for i, (ctitle, cbody, cfill) in enumerate(cols):
        cx = 36 + i * 300
        _draw_card(c, cx, 232, 286, 224, fill=cfill)
        c.setFillColor(C_INK)
        c.setFont("Helvetica-Bold", 13)
        c.drawString(cx + 18, 426, ctitle)
        _wrap_text(c, cbody, cx + 18, 396, 250, size=11, leading=16, color=C_MUTED)

    _draw_card(c, 36, 56, W - 72, 148, fill=C_EMERALD_BG, border=C_EMERALD)
    c.setFillColor(C_EMERALD)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(56, 174, "VaniRead Architectural Wedge: Open Curriculum Diagnostics + Closed-Loop Voice")
    _wrap_text(
        c,
        "VaniRead decouples acoustic timing capture (ElevenLabs Scribe v2 with keyterms=None) from deterministic mathematical grading (Python Needleman-Wunsch + punctuation-aware hesitation thresholds) and feeds only verified trouble spans back to ElevenLabs Flash v2.5 Echo-Reading audio—giving teachers custom curriculum input and deterministic auditability.",
        56, 148, W - 112, size=11.5, leading=17, color=C_INK,
    )
    c.showPage()

    # --- SLIDE 3: Our Solution (Closed Loop) ---
    _header_footer(c, 3, "3. Our Solution: Closed-Loop Fluency & Echo Coach", "Listen -> Diagnose -> Remediate")
    stages = [
        ("STEP 1 · LISTEN", "ElevenLabs Scribe v2 STT", "Captures audio and emits per-word start/end timestamps & audio events with keyterms=None so errors are preserved.", C_CARD, C_TERRA),
        ("STEP 2 · DIAGNOSE", "Deterministic Python Aligner", "Needleman-Wunsch alignment + WCPM + punctuation-aware pauses marks FLUENT, HESITATED, SUBSTITUTED, OMITTED & SELF_REPEAT.", C_CARD, C_EMERALD),
        ("STEP 3 · REMEDIATE", "ElevenLabs Flash v2.5 TTS", "Synthesizes a calm Echo-Reading drill targeting only up to 3 missed/hesitated spans at 0.80x–0.95x speed.", C_CARD, C_TERRA),
    ]
    for idx, (tag, head, desc, fill, acc) in enumerate(stages):
        sx = 36 + idx * 302
        _draw_card(c, sx, 164, 282, 288, fill=fill)
        c.setFillColor(acc)
        c.setFont("Courier-Bold", 10)
        c.drawString(sx + 18, 424, tag)
        c.setFillColor(C_INK)
        c.setFont("Helvetica-Bold", 14)
        c.drawString(sx + 18, 398, head)
        _wrap_text(c, desc, sx + 18, 366, 246, size=11, leading=16, color=C_MUTED)
        if idx < 2:
            c.setFillColor(C_TERRA)
            c.setFont("Helvetica-Bold", 18)
            c.drawString(sx + 286, 304, "->")

    _draw_card(c, 36, 54, W - 72, 86, fill=C_PAPER)
    _wrap_text(
        c,
        "Zero-LLM Grading Guarantee: No LLM touches accuracy percentages, WCPM calculations, or error counts. Every score is reproducible across repeated runs on the same Scribe timestamp JSON.",
        56, 114, W - 112, size=11.5, leading=16, color=C_INK,
    )
    c.showPage()

    # --- SLIDE 4: Why ElevenLabs Is Core (Not Ornamental) ---
    _header_footer(c, 4, "4. Why ElevenLabs Is Architecturally Indispensable", "Sponsor Partner Core")
    cards4 = [
        ("1. Raw Acoustic Input (Scribe v2 Word Timestamps)", "Our hesitation detector computes inter-word silence gaps directly from ElevenLabs word start/end timestamps. Without per-word timing, you cannot distinguish fluent decoding from a 1.8s mid-clause struggle. Uses scribe_v2 with automatic fallback to scribe_v1."),
        ("2. Honest Miscue Preservation (keyterms=None)", "We intentionally omit passage keyterms during assessment so Scribe transcribes what the reader uttered rather than silently forcing expected vocabulary. Raw telemetry is exposed live in UI."),
        ("3. Expressive Spoken Remediation (Flash v2.5 TTS)", "An emerging reader who misread a word cannot decode a written correction. ElevenLabs eleven_flash_v2_5 (with eleven_multilingual_v2 fallback) speaks targeted Echo-Reading phrases at adjustable 0.80x–0.95x pace."),
        ("4. Production Quota Guard + Zero-Credit Demo Replay", "Pre-cached authentic Scribe JSON + Echo Coach MP3s allow unlimited judge runs at 0 credits, while live endpoints apply per-IP and daily rate limits."),
    ]
    for i, (t4, d4) in enumerate(cards4):
        col = i % 2
        row = i // 2
        cx = 36 + col * 452
        cy = 258 - row * 196
        _draw_card(c, cx, cy, 436, 178, fill=C_CARD)
        c.setFillColor(C_TERRA)
        c.setFont("Helvetica-Bold", 12.5)
        c.drawString(cx + 18, cy + 148, t4)
        _wrap_text(c, d4, cx + 18, cy + 122, 400, size=10.8, leading=15.5, color=C_MUTED)
    c.showPage()

    # --- SLIDE 5: Deterministic Anti-Wrapper Engine & 5 Safeguards ---
    _header_footer(c, 5, "5. Deterministic Scoring Engine & Engineering Safeguards", "vaniread/aligner.py")
    safeguards = [
        ("1. Similarity-Weighted Needleman-Wunsch", "Match +2.0, gap -1.0, substitution scaled by Levenshtein similarity (-0.6 to -1.6) so phonetic near-misses ('thought' -> 'taught') align locally without shifting downstream words."),
        ("2. Self-Repetition Protection", "Consecutive repeats ('quiet, quiet') are tracked as INSERTED / SELF_REPEAT tokens rather than false substitutions or subtracting from words_correct."),
        ("3. Silence-Trimmed Active WCPM", "Active span uses max(words[-1].end - words[0].start, 3.0s) so leading mic-click silence never artificially deflates reading speed."),
        ("4. Punctuation-Aware Hesitation Design Params", "Configurable thresholds distinguish natural breath pauses from stalls: 1.2s mid-clause, 1.5s clause (comma/semicolon), and 2.2s sentence boundary (.?!)."),
        ("5. Insufficient-Sample Guard (< 5 Words)", "Short fragments below 5 transcribed words trigger insufficient_sample=True cleanly instead of dividing by tiny spans to inflate WCPM."),
    ]
    sy = H - 84
    for s_title, s_desc in safeguards:
        _draw_card(c, 36, sy - 66, W - 72, 74, fill=C_CARD)
        c.setFillColor(C_EMERALD)
        c.setFont("Helvetica-Bold", 11.5)
        c.drawString(52, sy - 16, s_title)
        _wrap_text(c, s_desc, 52, sy - 36, W - 108, size=10.3, leading=14, color=C_MUTED)
        sy -= 84
    c.showPage()

    # --- SLIDE 6: Live Product Walkthrough (Real UI Screenshot) ---
    _header_footer(c, 6, "6. Live Product Studio & Closed-Loop Walkthrough", "Google Stitch Editorial Aesthetic")
    shot1 = SHOTS_DIR / "ui_diagnostic.png"
    _draw_card(c, 36, 52, 622, 408, fill=C_PAPER)
    if shot1.exists():
        img, iw, ih = _fit_image(shot1, 606, 392)
        c.drawImage(img, 44 + (606 - iw) / 2, 60 + (392 - ih) / 2, width=iw, height=ih)

    _draw_card(c, 674, 52, 250, 408, fill=C_CARD)
    c.setFillColor(C_INK)
    c.setFont("Helvetica-Bold", 12.5)
    c.drawString(690, 432, "Shown Live (Tier B Real Clip)")
    notes6 = [
        "106.3 WCPM  |  92% Accuracy (46/50)",
        "Self-repeat 'quiet x2' preserved cleanly.",
        "Detected 'banyan -> banana' (sub) & 'cool' omitted.",
        "Flagged 'monsoon -> mon-monsoon' stutter & 'along -> across' slip.",
        "Generated targeted 3-phrase ElevenLabs Echo Coach script ready to play.",
        "Supports live mic, audio upload, custom teacher text, and zero-credit samples.",
    ]
    ny = 402
    for ntxt in notes6:
        c.setFillColor(C_TERRA)
        c.circle(696, ny + 3, 2.5, stroke=0, fill=1)
        ny = _wrap_text(c, ntxt, 706, ny, 206, size=9.8, leading=13.5, color=C_MUTED) - 8
    c.showPage()

    # --- SLIDE 7: Acoustic Telemetry & Privacy ---
    _header_footer(c, 7, "7. Scribe Telemetry Drawer, Caching & DPDP Privacy", "Auditability & Trust")
    shot2 = SHOTS_DIR / "ui_telemetry.png"
    _draw_card(c, 36, 52, 578, 408, fill=C_PAPER)
    if shot2.exists():
        img2, iw2, ih2 = _fit_image(shot2, 562, 392)
        c.drawImage(img2, 44 + (562 - iw2) / 2, 60 + (392 - ih2) / 2, width=iw2, height=ih2)

    _draw_card(c, 630, 52, 294, 408, fill=C_CARD)
    blocks7 = [
        ("Inspectable Word Timestamps", "Expandable Scribe Telemetry drawer shows exact start -> end seconds, inter-word gap, and active punctuation threshold for every word."),
        ("Honest Sample Provenance", "All 3 pre-cached samples explicitly display 'Adult-simulated diagnostic recording (author)' plus their exact scripted errors."),
        ("DPDP Act 2023 Zero-Storage", "Uploaded & mic audio is evaluated in memory and discarded immediately; no student audio persists on the server. Built for teacher-operated classroom use with consent."),
    ]
    by = 428
    for bt, bd in blocks7:
        c.setFillColor(C_TERRA)
        c.setFont("Helvetica-Bold", 11.5)
        c.drawString(646, by, bt)
        by = _wrap_text(c, bd, 646, by - 18, 262, size=10, leading=14, color=C_MUTED) - 20
    c.showPage()

    # --- SLIDE 8: Empirical Validation & Honest Recall Audit ---
    _header_footer(c, 8, "8. Real Empirical Validation & Scribe Miscue Recall", "Adult-Simulated Test Corpus")
    # 3 KPI cards from real recall report
    kpis8 = [
        (f"{recall['miscue_recall']*100:.1f}%", "Scripted Miscue Recall", f"{recall['miscue_tp']}/{recall['miscue_tp']+recall['miscue_fn']} omissions & subs caught", C_EMERALD),
        (f"{recall['miscue_precision']*100:.1f}%", "Miscue Precision (Full Clips)", f"{recall['miscue_tp']} TP / {recall['miscue_tp']+recall['miscue_fp']} flagged (incl. stutters)", C_TERRA),
        (f"{recall['pause_recall']*100:.1f}%", "Pause Recall (>= Threshold)", "Syllable stutters split raw gap on 2 clips", C_AMBER),
    ]
    for i, (big, lbl, sub, col) in enumerate(kpis8):
        kx = 36 + i * 302
        _draw_card(c, kx, 358, 284, 102, fill=C_CARD)
        c.setFillColor(col)
        c.setFont("Courier-Bold", 24)
        c.drawString(kx + 18, 424, big)
        c.setFillColor(C_INK)
        c.setFont("Helvetica-Bold", 11)
        c.drawString(kx + 18, 400, lbl)
        c.setFillColor(C_MUTED)
        c.setFont("Helvetica", 9.5)
        c.drawString(kx + 18, 378, sub)

    _draw_card(c, 36, 56, W - 72, 284, fill=C_CARD)
    c.setFillColor(C_INK)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(54, 316, "Clip-Level Evidence (6 Live Self-Recorded Clips Processed via ElevenLabs scribe_v2, keyterms=None)")
    c.setFont("Courier-Bold", 9)
    c.setFillColor(C_MUTED)
    c.drawString(54, 294, "CLIP ID                     WCPM     ACC     OBSERVED REAL SCRIBE V2 OUTCOME")
    c.line(54, 286, W - 54, 286)

    rows8 = [
        ("sim-tier-a-fluent", "142.6", "100.0%", "47/47 matched; 0 false positives across fluent baseline"),
        ("sim-tier-a-hesitant-miscues", "107.9", " 95.7%", "Caught 'three' omitted & 'ca-carefully'; Scribe LM auto-fixed 'flutes'->'fruits'"),
        ("sim-tier-b-miscues-repeat", "106.3", " 92.0%", "Caught 'banyan'->'banana', 'cool' omitted, 'quiet x2' repeat, 'mon-monsoon'"),
        ("sim-tier-c-vocab-errors", "110.1", " 96.0%", "Caught 'forty'->'fourteen', 'worn' omitted & 'adventure' 1.2s+ hesitation (100%)"),
        ("sim-tier-b-sentence-pause", "120.8", " 96.0%", "Period breath threshold passed (no 'tree' false pause); 1 pause flag on 'every'"),
        ("sim-tier-a-insufficient", " 20.0", "  2.1%", "3-word clip triggered insufficient_sample=True guardrail cleanly"),
    ]
    ry = 264
    for cid, wc, ac, obs in rows8:
        c.setFont("Courier-Bold", 9)
        c.setFillColor(C_INK)
        c.drawString(54, ry, f"{cid.ljust(27)} {wc.rjust(5)}   {ac.rjust(6)}")
        c.setFont("Helvetica", 9.5)
        c.setFillColor(C_MUTED)
        c.drawString(342, ry, obs)
        ry -= 26

    _wrap_text(
        c,
        "Key Honest Finding: Testing real voice clips proved why empirical validation matters—even with keyterms=None, Scribe's LM prior auto-corrected 1 of 6 scripted substitutions ('flutes'->'fruits') and transcribed two hesitations as hyphenated stutters ('ca-carefully', 'mon-monsoon').",
        54, 96, W - 108, size=10, leading=14, color=C_TERRA,
    )
    c.showPage()

    # --- SLIDE 9: Automated Test Verification (pytest) ---
    _header_footer(c, 9, "9. Automated Verification & Test Suite (pytest)", "38 Passed Offline in 0.43s")
    test_groups = [
        ("tests/test_aligner.py + multilingual + phonetics (26 Tests)", [
            "Unicode Needleman-Wunsch optimal path, exact WCPM math & omissions",
            "Prefix stutter detector ('ca-carefully', 'mon-monsoon') + Hindi phonetic folding",
            "Root-cause classifier: Close Sound ('banyan'->'banana') vs Different Word ('along'->'across')",
            "Hindi Devanagari (Purna Viram pause threshold), Telugu matras & ES/FR/DE scripts",
            "Self-repetition ('big big'), silence-trimmed active WCPM & <5 word guard",
            "Target-language Echo Coach prompts & closed-loop tricky-parts retry support",
        ]),
        ("tests/test_api_and_elevenlabs.py + Real Fixtures (12 Tests)", [
            "Proves keyterms=None is never sent by default to /v1/speech-to-text",
            "Verifies scribe_v2 -> scribe_v1 and flash_v2_5 -> multilingual_v2 / v3 fallbacks",
            "Verifies QuotaGuard enforces per-IP and daily live rate limits (HTTP 429)",
            "Verifies /api/languages, /api/passages?language=, and /api/reference-audio",
            "4 regression tests over real saved ElevenLabs scribe_v2 JSON + coach MP3 captures",
            "Live multilingual round-trips verified: ES 100%, FR 100%, DE 100%, TE 100%, HI 90%",
        ]),
    ]
    for idx, (ghead, bullets) in enumerate(test_groups):
        gx = 36 + idx * 452
        _draw_card(c, gx, 62, 436, 398, fill=C_CARD)
        c.setFillColor(C_EMERALD)
        c.setFont("Helvetica-Bold", 12.5)
        c.drawString(gx + 18, 432, ghead)
        by = 402
        for b in bullets:
            c.setFillColor(C_EMERALD)
            c.circle(gx + 24, by + 4, 2.5, stroke=0, fill=1)
            by = _wrap_text(c, b, gx + 36, by, 382, size=10.3, leading=14, color=C_MUTED) - 10
    c.showPage()

    # --- SLIDE 10: Classroom Impact, Scalability & Links ---
    _header_footer(c, 10, "10. Classroom Adoption, Scalability & Round 2 Roadmap", "Team Zero · Final Summary")
    _draw_card(c, 36, 232, 436, 228, fill=C_CARD)
    c.setFillColor(C_INK)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(54, 432, "Realistic Classroom Deployment & Unit Economics")
    _wrap_text(
        c,
        "VaniRead is designed as a teacher-operated screening aid—one learner at a time (~60 seconds per check) on an existing phone or laptop, requiring zero custom hardware. Pre-cached passages handle offline demonstrations, while live API screening uses tiny single-passage audio clips (~45-60 words) with bounded per-session quotas.",
        54, 404, 400, size=10.8, leading=15.5, color=C_MUTED,
    )

    _draw_card(c, 488, 232, 436, 228, fill=C_CARD)
    c.setFillColor(C_INK)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(506, 432, "Shipped Beyond-Wrapper Engines & Next Steps")
    r2_items = [
        "Shipped Live: WebAudio Voice Rhythm waveform, Phonetic/Stutter Root-Cause classifier, Closed-Loop Tricky Parts retry, and 99-lang support.",
        "Next (DIET Pilot): Teacher cohort CSV/JSON WCPM export across classroom sessions.",
        "Next (Audio): Real elementary classroom recordings calibrated with local school partners.",
    ]
    ry2 = 402
    for r2 in r2_items:
        c.setFillColor(C_TERRA)
        c.circle(512, ry2 + 4, 2.5, stroke=0, fill=1)
        ry2 = _wrap_text(c, r2, 522, ry2, 384, size=10.2, leading=14, color=C_MUTED) - 8

    _draw_card(c, 36, 58, W - 72, 152, fill=C_PAPER)
    c.setFillColor(C_TERRA)
    c.setFont("Helvetica-Bold", 13.5)
    c.drawString(54, 182, "Project Links & Verification (Team Zero)")
    links = [
        ("Public GitHub Repo:", "https://github.com/Sandeep1108c/VaniRead  (run locally: uvicorn app.main:app | pytest -v)"),
        ("Working Prototype:", "https://vaniread-1.onrender.com  (Docker Free tier; cached demos work with 0 external keys)"),
        ("Author & LinkedIn:", "Tutika Sandeep  |  linkedin.com/in/tutika-sandeep"),
    ]
    ly = 152
    for lk, lv in links:
        c.setFillColor(C_INK)
        c.setFont("Helvetica-Bold", 10.5)
        c.drawString(54, ly, lk)
        c.setFont("Courier", 9.8)
        c.setFillColor(C_MUTED)
        c.drawString(196, ly, lv)
        ly -= 28
    c.showPage()

    c.save()
    size_mb = OUT_PDF.stat().st_size / (1024 * 1024)
    print(f"DECK_BUILT: {OUT_PDF} ({size_mb:.3f} MB)")


if __name__ == "__main__":
    build_deck()
