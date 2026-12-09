from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Literal, Optional

from vaniread.schemas import (
    AlignedWord,
    AudioEvent,
    EvaluationResult,
    FluencyConfig,
    InsertedToken,
    WordToken,
)

BoundaryType = Literal["none", "clause", "sentence"]


@dataclass(frozen=True)
class ExpectedToken:
    index: int
    raw: str
    norm: str
    trailing_boundary: BoundaryType


_SMART_QUOTES = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "-",
}


def normalize_word(token: str) -> str:
    """Normalize a word token for deterministic lexical comparison."""
    cleaned = token.strip()
    for src, dst in _SMART_QUOTES.items():
        cleaned = cleaned.replace(src, dst)
    cleaned = cleaned.lower()
    # Keep alphanumeric and apostrophes inside contractions (e.g. don't -> dont or kept consistent)
    cleaned = re.sub(r"[^a-z0-9]", "", cleaned)
    return cleaned


def _detect_trailing_boundary(raw_token: str) -> BoundaryType:
    trimmed = raw_token.rstrip("\"'”’)]}")
    if trimmed.endswith((".", "?", "!")):
        return "sentence"
    if trimmed.endswith((",", ";", ":")):
        return "clause"
    return "none"


def tokenize_expected(text: str) -> list[ExpectedToken]:
    """Split passage text into normalized tokens while retaining trailing boundary punctuation."""
    normalized_text = text
    for src, dst in _SMART_QUOTES.items():
        normalized_text = normalized_text.replace(src, dst)
    # Split hyphenated compounds only when surrounded by spaces or split on em/en-dash spaces
    normalized_text = re.sub(r"\s*[-]+\s+", " ", normalized_text)
    raw_parts = [p for p in re.split(r"\s+", normalized_text.strip()) if p]
    tokens: list[ExpectedToken] = []
    for part in raw_parts:
        # Handle hyphenated words like well-known as sub-words preserving boundary on the last
        subparts = [sp for sp in part.split("-") if sp] if "-" in part else [part]
        for s_idx, sub in enumerate(subparts):
            norm = normalize_word(sub)
            if not norm:
                continue
            boundary: BoundaryType = (
                _detect_trailing_boundary(part) if s_idx == len(subparts) - 1 else "none"
            )
            tokens.append(
                ExpectedToken(
                    index=len(tokens),
                    raw=sub,
                    norm=norm,
                    trailing_boundary=boundary,
                )
            )
    return tokens


def levenshtein_distance(a: str, b: str) -> int:
    """Exact character-level Levenshtein edit distance."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        curr = [i]
        for j, cb in enumerate(b, start=1):
            cost = 0 if ca == cb else 1
            curr.append(min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def char_similarity(a: str, b: str) -> float:
    """Normalized [0, 1] similarity between two normalized strings."""
    if not a and not b:
        return 1.0
    max_len = max(len(a), len(b))
    if max_len == 0:
        return 1.0
    return 1.0 - (levenshtein_distance(a, b) / max_len)


def _is_repeat_like(ins_norm: str, target_norm: str) -> bool:
    """Detect whether an inserted token is a repetition or partial false-start of an adjacent word."""
    if not ins_norm or not target_norm:
        return False
    if ins_norm == target_norm:
        return True
    if len(ins_norm) >= 2 and target_norm.startswith(ins_norm):
        return True
    return char_similarity(ins_norm, target_norm) >= 0.72


def _pause_threshold_for_boundary(boundary: BoundaryType, config: FluencyConfig) -> float:
    if boundary == "sentence":
        return config.sentence_pause_s
    if boundary == "clause":
        return config.comma_pause_s
    return config.mid_clause_pause_s


def build_echo_coach_script(
    expected_tokens: list[ExpectedToken],
    aligned_words: list[AlignedWord],
    insufficient_sample: bool = False,
) -> tuple[list[str], str]:
    """Deterministically generate targeted Echo-Reading phrases and a warm coach prompt."""
    if insufficient_sample:
        return (
            [],
            "Nice try starting out! Please read a full sentence aloud steadily so I can listen closely and practice with you.",
        )

    trouble_indices = [
        aw.index for aw in aligned_words if aw.status in ("SUBSTITUTED", "OMITTED")
    ]
    hesitated_indices = [aw.index for aw in aligned_words if aw.status == "HESITATED"]

    focus_indices = trouble_indices if trouble_indices else hesitated_indices
    if not focus_indices:
        return (
            [],
            "Wonderful, steady reading! You read every word smoothly and clearly. Ready to try the next passage?",
        )

    # Expand up to ±1 context word around top trouble spans and merge overlapping windows (max 4 phrases)
    n = len(expected_tokens)
    spans: list[tuple[int, int]] = []
    for idx in focus_indices:
        lo = max(0, idx - 1)
        hi = min(n - 1, idx + 1)
        if spans and lo <= spans[-1][1] + 1:
            spans[-1] = (spans[-1][0], max(spans[-1][1], hi))
        else:
            spans.append((lo, hi))
        if len(spans) >= 4:
            break

    phrases: list[str] = []
    for lo, hi in spans[:3]:
        raw_chunk = " ".join(expected_tokens[k].raw for k in range(lo, hi + 1))
        # Strip trailing unmatched commas for cleaner TTS phrasing
        clean_chunk = raw_chunk.strip(" ,;:")
        if clean_chunk:
            phrases.append(clean_chunk)

    joined_prompts = " ... ".join(
        f'Listen closely and repeat after me: "{p}". ... "{p}".' for p in phrases
    )
    script = (
        f"Great effort! Let's practice {len(phrases)} tricky part"
        f"{'s' if len(phrases) != 1 else ''} together slowly. "
        f"{joined_prompts} You've got this!"
    )
    return phrases, script


def align_reading(
    expected_text: str,
    spoken_words: list[WordToken],
    *,
    passage_id: str = "custom",
    passage_title: str = "Custom Reading Passage",
    stt_model_used: str = "unknown",
    audio_events: Optional[list[AudioEvent]] = None,
    keyterms_used: Optional[list[str]] = None,
    config: Optional[FluencyConfig] = None,
) -> EvaluationResult:
    """
    Deterministic Needleman-Wunsch alignment + punctuation-aware hesitation analysis.
    Zero LLM involvement in scoring.
    """
    cfg = config or FluencyConfig()
    exp_tokens = tokenize_expected(expected_text)
    n = len(exp_tokens)

    # Filter out spoken tokens that normalize to empty (e.g. stray punctuation tokens)
    cleaned_spoken: list[tuple[WordToken, str]] = []
    for wt in spoken_words:
        norm = normalize_word(wt.word)
        if norm:
            cleaned_spoken.append((wt, norm))
    m = len(cleaned_spoken)

    match_score = 2.0
    gap_penalty = -1.0

    # DP tables: dp[i][j] aligns exp_tokens[:i] with cleaned_spoken[:j]
    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    back = [[""] * (m + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        dp[i][0] = i * gap_penalty
        back[i][0] = "UP"
    for j in range(1, m + 1):
        dp[0][j] = j * gap_penalty
        back[0][j] = "LEFT"

    for i in range(1, n + 1):
        exp_norm = exp_tokens[i - 1].norm
        for j in range(1, m + 1):
            spk_norm = cleaned_spoken[j - 1][1]
            if exp_norm == spk_norm:
                diag_delta = match_score
            else:
                sim = char_similarity(exp_norm, spk_norm)
                diag_delta = -0.6 - 1.0 * (1.0 - sim)

            cand_diag = dp[i - 1][j - 1] + diag_delta
            cand_up = dp[i - 1][j] + gap_penalty
            cand_left = dp[i][j - 1] + gap_penalty

            # Prefer DIAG on match, then LEFT/UP cleanly
            best = max(cand_diag, cand_up, cand_left)
            dp[i][j] = best
            if abs(best - cand_diag) < 1e-9:
                back[i][j] = "DIAG"
            elif abs(best - cand_left) < 1e-9:
                back[i][j] = "LEFT"
            else:
                back[i][j] = "UP"

    # Backtrack
    ops: list[tuple[str, Optional[int], Optional[int]]] = []
    i, j = n, m
    while i > 0 or j > 0:
        move = back[i][j]
        if move == "DIAG":
            ops.append(("DIAG", i - 1, j - 1))
            i -= 1
            j -= 1
        elif move == "UP":
            ops.append(("OMIT", i - 1, None))
            i -= 1
        else:
            ops.append(("INS", None, j - 1))
            j -= 1
    ops.reverse()

    # Post-process adjacent INS + MATCH flips when identical token was put as INS first
    # e.g., spoken="big big", expected="big" -> prefer keeping MATCH on first or second cleanly
    aligned_map: dict[int, AlignedWord] = {}
    inserted_list: list[InsertedToken] = []
    repeat_counts_before: dict[int, int] = {}

    last_matched_exp_idx = 0
    for op_pos, (kind, e_idx, s_idx) in enumerate(ops):
        if kind == "DIAG" and e_idx is not None and s_idx is not None:
            exp_tok = exp_tokens[e_idx]
            spk_wt, spk_norm = cleaned_spoken[s_idx]
            boundary_before: BoundaryType = (
                exp_tokens[e_idx - 1].trailing_boundary if e_idx > 0 else "none"
            )
            thresh = _pause_threshold_for_boundary(boundary_before, cfg)
            gap_s: Optional[float] = None
            if s_idx > 0:
                prev_wt = cleaned_spoken[s_idx - 1][0]
                gap_s = round(max(0.0, spk_wt.start - prev_wt.end), 3)

            sim = round(char_similarity(exp_tok.norm, spk_norm), 3)
            if exp_tok.norm == spk_norm:
                status = "HESITATED" if (gap_s is not None and gap_s >= thresh) else "FLUENT"
            else:
                status = "SUBSTITUTED"

            aligned_map[e_idx] = AlignedWord(
                index=e_idx,
                expected_raw=exp_tok.raw,
                expected_norm=exp_tok.norm,
                boundary_before=boundary_before,
                status=status,
                spoken_word=spk_wt.word,
                spoken_norm=spk_norm,
                start_s=round(spk_wt.start, 3),
                end_s=round(spk_wt.end, 3),
                gap_before_s=gap_s,
                pause_threshold_s=thresh,
                char_similarity=sim,
                self_repeats_before=repeat_counts_before.get(e_idx, 0),
            )
            last_matched_exp_idx = e_idx
        elif kind == "OMIT" and e_idx is not None:
            exp_tok = exp_tokens[e_idx]
            boundary_before = (
                exp_tokens[e_idx - 1].trailing_boundary if e_idx > 0 else "none"
            )
            thresh = _pause_threshold_for_boundary(boundary_before, cfg)
            aligned_map[e_idx] = AlignedWord(
                index=e_idx,
                expected_raw=exp_tok.raw,
                expected_norm=exp_tok.norm,
                boundary_before=boundary_before,
                status="OMITTED",
                pause_threshold_s=thresh,
                char_similarity=0.0,
                self_repeats_before=repeat_counts_before.get(e_idx, 0),
            )
            last_matched_exp_idx = e_idx
        elif kind == "INS" and s_idx is not None:
            spk_wt, spk_norm = cleaned_spoken[s_idx]
            # Look ahead to find the next expected token index if any
            next_e_idx = None
            for _, ne, _ in ops[op_pos + 1 :]:
                if ne is not None:
                    next_e_idx = ne
                    break
            anchor_idx = next_e_idx if next_e_idx is not None else last_matched_exp_idx
            is_rep = False
            if next_e_idx is not None and _is_repeat_like(spk_norm, exp_tokens[next_e_idx].norm):
                is_rep = True
                repeat_counts_before[next_e_idx] = repeat_counts_before.get(next_e_idx, 0) + 1
            elif n > 0 and _is_repeat_like(spk_norm, exp_tokens[last_matched_exp_idx].norm):
                is_rep = True
                anchor_idx = last_matched_exp_idx

            inserted_list.append(
                InsertedToken(
                    spoken_word=spk_wt.word,
                    spoken_norm=spk_norm,
                    start_s=round(spk_wt.start, 3),
                    end_s=round(spk_wt.end, 3),
                    near_expected_index=anchor_idx if n > 0 else 0,
                    is_self_repeat=is_rep,
                )
            )

    # Sync self_repeats_before onto aligned_words in case INS occurred after looking ahead
    aligned_words = [aligned_map[k] for k in range(n)]
    for aw in aligned_words:
        aw.self_repeats_before = repeat_counts_before.get(aw.index, aw.self_repeats_before)

    fluent_count = sum(1 for aw in aligned_words if aw.status == "FLUENT")
    hesitated_count = sum(1 for aw in aligned_words if aw.status == "HESITATED")
    substituted_count = sum(1 for aw in aligned_words if aw.status == "SUBSTITUTED")
    omitted_count = sum(1 for aw in aligned_words if aw.status == "OMITTED")
    words_correct = fluent_count + hesitated_count
    inserted_count = len(inserted_list)
    self_repeat_count = sum(1 for it in inserted_list if it.is_self_repeat)

    if cleaned_spoken:
        raw_span = max(0.0, cleaned_spoken[-1][0].end - cleaned_spoken[0][0].start)
        active_duration_s = round(max(raw_span, cfg.min_active_duration_s), 3)
    else:
        active_duration_s = 0.0

    insufficient_sample = m < cfg.min_words_for_wcpm
    insufficient_reason = (
        f"Captured only {m} spoken word{'s' if m != 1 else ''}; "
        f"at least {cfg.min_words_for_wcpm} words are required for reliable WCPM."
        if insufficient_sample
        else None
    )

    if active_duration_s > 0.0 and words_correct > 0:
        wcpm = round((words_correct / active_duration_s) * 60.0, 1)
        fluent_wcpm = round((fluent_count / active_duration_s) * 60.0, 1)
    else:
        wcpm = 0.0
        fluent_wcpm = 0.0

    accuracy_pct = round((100.0 * words_correct / n), 1) if n > 0 else 0.0
    transcript_text = " ".join(wt.word for wt, _ in cleaned_spoken)

    flagged_phrases, coach_script = build_echo_coach_script(
        exp_tokens, aligned_words, insufficient_sample=insufficient_sample
    )

    return EvaluationResult(
        passage_id=passage_id,
        passage_title=passage_title,
        expected_word_count=n,
        spoken_word_count=m,
        words_correct=words_correct,
        fluent_count=fluent_count,
        hesitated_count=hesitated_count,
        substituted_count=substituted_count,
        omitted_count=omitted_count,
        inserted_count=inserted_count,
        self_repeat_count=self_repeat_count,
        active_duration_s=active_duration_s,
        wcpm=wcpm,
        fluent_wcpm=fluent_wcpm,
        accuracy_pct=accuracy_pct,
        insufficient_sample=insufficient_sample,
        insufficient_reason=insufficient_reason,
        transcript_text=transcript_text,
        stt_model_used=stt_model_used,
        keyterms_used=keyterms_used,
        config=cfg,
        aligned_words=aligned_words,
        inserted_tokens=inserted_list,
        audio_events=audio_events or [],
        flagged_phrases=flagged_phrases,
        coach_script=coach_script,
    )
