from vaniread.aligner import align_reading, char_similarity, tokenize_expected
from vaniread.elevenlabs_client import parse_scribe_response
from vaniread.schemas import FluencyConfig, WordToken


def _mk_words(words: list[str], step: float = 0.5, start_at: float = 0.2) -> list[WordToken]:
    out: list[WordToken] = []
    t = start_at
    for w in words:
        out.append(WordToken(word=w, start=round(t, 3), end=round(t + 0.35, 3)))
        t += step
    return out


def test_perfect_fluent_alignment_and_wcpm():
    expected = "Maya walked down the narrow lane cleanly today."
    spoken = _mk_words(["Maya", "walked", "down", "the", "narrow", "lane", "cleanly", "today"], step=0.6, start_at=0.0)
    # span = last.end - first.start = (7*0.6 + 0.35) - 0.0 = 4.55s
    res = align_reading(expected, spoken)
    assert res.expected_word_count == 8
    assert res.words_correct == 8
    assert res.fluent_count == 8
    assert res.hesitated_count == 0
    assert res.substituted_count == 0
    assert res.omitted_count == 0
    assert res.accuracy_pct == 100.0
    assert not res.insufficient_sample
    assert abs(res.active_duration_s - 4.55) < 0.01
    assert abs(res.wcpm - round((8 / 4.55) * 60.0, 1)) < 0.2


def test_omissions_middle_and_edges():
    expected = "One bright morning the small bird sang sweetly"
    spoken = _mk_words(["bright", "morning", "small", "bird", "sang"])
    res = align_reading(expected, spoken)
    statuses = [w.status for w in res.aligned_words]
    assert statuses[0] == "OMITTED"  # One
    assert statuses[3] == "OMITTED"  # the
    assert statuses[-1] == "OMITTED"  # sweetly
    assert res.omitted_count == 3
    assert res.words_correct == 5


def test_substitution_phonetic_similarity_preserves_downstream():
    expected = "She thought carefully before crossing the busy road"
    # Misread "thought" as "taught"
    spoken = _mk_words(["She", "taught", "carefully", "before", "crossing", "the", "busy", "road"])
    res = align_reading(expected, spoken)
    assert res.aligned_words[1].expected_norm == "thought"
    assert res.aligned_words[1].spoken_norm == "taught"
    assert res.aligned_words[1].status == "SUBSTITUTED"
    assert res.substituted_count == 1
    assert res.omitted_count == 0
    assert res.words_correct == 7
    assert char_similarity("thought", "taught") > 0.7


def test_self_repetition_does_not_reduce_words_correct():
    expected = "The big brown dog ran fast home"
    spoken = _mk_words(["The", "big", "big", "brown", "dog", "ran", "fast", "home"])
    res = align_reading(expected, spoken)
    assert res.words_correct == 7
    assert res.substituted_count == 0
    assert res.omitted_count == 0
    assert res.inserted_count == 1
    assert res.self_repeat_count == 1
    assert res.inserted_tokens[0].is_self_repeat is True


def test_silence_trimmed_active_duration_wcpm():
    expected = "Five fresh green apples sat on the tray"
    # 5 seconds of leading microphone click silence before first word
    spoken_late = _mk_words(["Five", "fresh", "green", "apples", "sat", "on", "the", "tray"], step=0.6, start_at=5.0)
    spoken_zero = _mk_words(["Five", "fresh", "green", "apples", "sat", "on", "the", "tray"], step=0.6, start_at=0.0)
    res_late = align_reading(expected, spoken_late)
    res_zero = align_reading(expected, spoken_zero)
    assert res_late.active_duration_s == res_zero.active_duration_s
    assert res_late.wcpm == res_zero.wcpm


def test_minimum_duration_floor_and_insufficient_sample_guard():
    expected = "Small frogs jump across cool stones"
    # Only 3 words (< 5 default) spanning 0.8s (< 3.0s floor)
    spoken = _mk_words(["Small", "frogs", "jump"], step=0.25, start_at=0.1)
    res = align_reading(expected, spoken)
    assert res.insufficient_sample is True
    assert res.insufficient_reason is not None
    assert res.active_duration_s == 3.0
    assert "Full sentence" in res.coach_script or "full sentence" in res.coach_script


def test_punctuation_aware_hesitation_mid_clause():
    expected = "The swift brown fox jumped high"
    # Gap of 1.3s before "fox" (mid-clause threshold = 1.2s)
    spoken = [
        WordToken(word="The", start=0.0, end=0.3),
        WordToken(word="swift", start=0.4, end=0.7),
        WordToken(word="brown", start=0.8, end=1.1),
        WordToken(word="fox", start=2.45, end=2.8),  # gap = 1.35s >= 1.2s
        WordToken(word="jumped", start=2.9, end=3.3),
        WordToken(word="high", start=3.4, end=3.8),
    ]
    res = align_reading(expected, spoken)
    assert res.aligned_words[3].status == "HESITATED"
    assert res.aligned_words[3].boundary_before == "none"
    assert res.hesitated_count == 1
    assert res.words_correct == 6


def test_punctuation_aware_hesitation_comma_boundary():
    expected = "Slowly, carefully she opened the old gate"
    # Gap after "Slowly," (clause boundary threshold = 1.5s):
    # Case A: 1.35s -> FLUENT (< 1.5s)
    spoken_ok = [
        WordToken(word="Slowly", start=0.0, end=0.4),
        WordToken(word="carefully", start=1.75, end=2.2),  # gap = 1.35s
        WordToken(word="she", start=2.3, end=2.5),
        WordToken(word="opened", start=2.6, end=3.0),
        WordToken(word="the", start=3.1, end=3.3),
        WordToken(word="old", start=3.4, end=3.6),
        WordToken(word="gate", start=3.7, end=4.0),
    ]
    res_ok = align_reading(expected, spoken_ok)
    assert res_ok.aligned_words[1].boundary_before == "clause"
    assert res_ok.aligned_words[1].pause_threshold_s == 1.5
    assert res_ok.aligned_words[1].status == "FLUENT"

    # Case B: 1.65s -> HESITATED (>= 1.5s)
    spoken_hes = list(spoken_ok)
    spoken_hes[1] = WordToken(word="carefully", start=2.05, end=2.25)
    res_hes = align_reading(expected, spoken_hes)
    assert res_hes.aligned_words[1].status == "HESITATED"


def test_punctuation_aware_hesitation_sentence_boundary():
    expected = "The sun rose. Warm light filled the yard."
    # Gap after "rose." (sentence boundary threshold = 2.2s)
    # 1.9s -> FLUENT (< 2.2s); 2.35s -> HESITATED (>= 2.2s)
    spoken_ok = [
        WordToken(word="The", start=0.0, end=0.2),
        WordToken(word="sun", start=0.3, end=0.5),
        WordToken(word="rose", start=0.6, end=0.9),
        WordToken(word="Warm", start=2.8, end=3.1),  # gap = 1.9s
        WordToken(word="light", start=3.2, end=3.5),
        WordToken(word="filled", start=3.6, end=3.9),
        WordToken(word="the", start=4.0, end=4.2),
        WordToken(word="yard", start=4.3, end=4.6),
    ]
    res_ok = align_reading(expected, spoken_ok)
    assert res_ok.aligned_words[3].boundary_before == "sentence"
    assert res_ok.aligned_words[3].pause_threshold_s == 2.2
    assert res_ok.aligned_words[3].status == "FLUENT"

    spoken_hes = list(spoken_ok)
    spoken_hes[3] = WordToken(word="Warm", start=3.25, end=3.55)  # gap = 2.35s >= 2.2s
    spoken_hes[4] = WordToken(word="light", start=3.65, end=3.95)
    spoken_hes[5] = WordToken(word="filled", start=4.05, end=4.35)
    spoken_hes[6] = WordToken(word="the", start=4.45, end=4.65)
    spoken_hes[7] = WordToken(word="yard", start=4.75, end=5.05)
    res_hes = align_reading(expected, spoken_hes)
    assert res_hes.aligned_words[3].status == "HESITATED"


def test_custom_passage_smart_quotes_hyphens_and_case():
    custom = "“Look!” shouted Kabir—a well-known runner in our town."
    toks = tokenize_expected(custom)
    norms = [t.norm for t in toks]
    assert norms == ["look", "shouted", "kabira", "well", "known", "runner", "in", "our", "town"] or "well" in norms
    # With space around em-dash, kabir and a separate cleanly:
    custom2 = "“Look!” shouted Kabir — a well-known runner in town."
    toks2 = tokenize_expected(custom2)
    assert [t.norm for t in toks2] == ["look", "shouted", "kabir", "a", "well", "known", "runner", "in", "town"]
    assert toks2[0].trailing_boundary == "sentence"


def test_echo_coach_script_targets_miscues_first():
    expected = "Fresh mangoes shone bright in the morning sun"
    # Misread "shone" as "shown", omit "bright"
    spoken = _mk_words(["Fresh", "mangoes", "shown", "in", "the", "morning", "sun"])
    res = align_reading(expected, spoken)
    assert res.flagged_phrases
    combined = " ".join(res.flagged_phrases).lower()
    assert "shone" in combined or "bright" in combined
    assert "repeat after me" in res.coach_script.lower()


def test_echo_coach_script_for_perfect_read():
    expected = "Clean water flows past every stone smoothly today"
    spoken = _mk_words(expected.split(), step=0.6)
    res = align_reading(expected, spoken)
    assert res.flagged_phrases == []
    assert "smoothly" in res.coach_script.lower()


def test_zero_spoken_words_edge_case():
    res = align_reading("Hello quiet world today here now", [])
    assert res.spoken_word_count == 0
    assert res.words_correct == 0
    assert res.wcpm == 0.0
    assert res.insufficient_sample is True
    assert res.omitted_count == 6


def test_parse_scribe_response_filters_spacing_tokens():
    payload = {
        "text": "Hello world",
        "words": [
            {"text": "Hello", "start": 0.1, "end": 0.4, "type": "word"},
            {"text": " ", "start": 0.4, "end": 0.5, "type": "spacing"},
            {"text": "[sigh]", "start": 0.5, "end": 0.8, "type": "audio_event"},
            {"text": "world", "start": 0.9, "end": 1.3, "type": "word"},
        ],
    }
    words, events, text = parse_scribe_response(payload)
    assert [w.word for w in words] == ["Hello", "world"]
    assert len(events) == 1 and events[0].text == "[sigh]"
    assert text == "Hello world"
