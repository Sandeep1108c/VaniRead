from vaniread.aligner import align_reading
from vaniread.phonetics import classify_substitution, is_prefix_stutter, phonetic_similarity
from vaniread.samples import evaluate_cached_sample
from vaniread.schemas import WordToken


def test_prefix_stutter_positive_and_negative_cases():
    assert is_prefix_stutter("carefully", "ca-carefully,") is True
    assert is_prefix_stutter("monsoon", "mon-monsoon") is True
    assert is_prefix_stutter("banyan", "b-banyan") is True
    assert is_prefix_stutter("stood", "st-st-stood") is True

    # Negative guards: unrelated prefixes or non-stutters
    assert is_prefix_stutter("stop", "non-stop") is False
    assert is_prefix_stutter("banyan", "banana") is False
    assert is_prefix_stutter("carefully", "carefully") is False


def test_phonetic_root_cause_classification():
    kind_ban, sim_ban = classify_substitution("banyan", "banana", 0.5)
    assert kind_ban == "close_sound" and sim_ban >= 0.58

    kind_tho, sim_tho = classify_substitution("thought", "taught", 0.71)
    assert kind_tho == "close_sound" and sim_tho >= 0.58

    kind_for, _ = classify_substitution("forty", "fourteen", 0.5)
    assert kind_for == "close_sound"

    kind_diff, sim_diff = classify_substitution("along", "across", 0.333)
    assert kind_diff == "different_word" and sim_diff < 0.58

    kind_apple, _ = classify_substitution("river", "apple", 0.0)
    assert kind_apple == "different_word"


def test_hindi_phonetic_folding_detects_close_sound():
    sim = phonetic_similarity("गरम", "गर्म", 0.5)
    assert sim >= 0.8
    kind, _ = classify_substitution("गरम", "गर्म", 0.5)
    assert kind == "close_sound"


def test_aligner_separates_stutter_close_sound_and_different_word():
    expected = "She counted coins carefully, picked sweet banyan along home"
    spoken = [
        WordToken(word="She", start=0.0, end=0.2),
        WordToken(word="counted", start=0.3, end=0.6),
        WordToken(word="coins", start=0.7, end=1.0),
        WordToken(word="ca-carefully,", start=1.1, end=1.7),  # stutter
        WordToken(word="picked", start=1.8, end=2.1),
        WordToken(word="sweet", start=2.2, end=2.5),
        WordToken(word="banana", start=2.6, end=3.0),  # close_sound
        WordToken(word="across", start=3.1, end=3.5),  # different_word
        WordToken(word="home", start=3.6, end=3.9),
    ]
    res = align_reading(expected, spoken)
    assert res.stuttered_count == 1
    assert res.substituted_count == 2
    assert res.close_sound_count == 1
    assert res.different_word_count == 1
    assert res.words_correct == 7  # stuttered word decoded, not counted as lexical wrong word

    stut_tok = next(w for w in res.aligned_words if w.expected_norm == "carefully")
    assert stut_tok.status == "STUTTERED"
    assert stut_tok.error_kind == "stutter"
    # Echo coach still targets stuttered phrase cleanly
    assert any("carefully" in p.lower() for p in res.flagged_phrases)


def test_real_cached_scribe_captures_classify_stutter_and_sound_causes():
    res_a = evaluate_cached_sample("sim-tier-a-hesitant-miscues")
    assert res_a is not None
    assert res_a.stuttered_count >= 1
    carefully_aw = next(w for w in res_a.aligned_words if w.expected_norm == "carefully")
    assert carefully_aw.status == "STUTTERED"
    assert carefully_aw.error_kind == "stutter"

    res_b = evaluate_cached_sample("sim-tier-b-miscues-repeat")
    assert res_b is not None
    assert res_b.stuttered_count >= 1
    monsoon_aw = next(w for w in res_b.aligned_words if w.expected_norm == "monsoon")
    banyan_aw = next(w for w in res_b.aligned_words if w.expected_norm == "banyan")
    along_aw = next(w for w in res_b.aligned_words if w.expected_norm == "along")

    assert monsoon_aw.status == "STUTTERED"
    assert banyan_aw.error_kind == "close_sound"
    assert along_aw.error_kind == "different_word"
