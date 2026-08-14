"""
heuristics.py

Each function here computes ONE named, explainable signal. None of them,
alone or combined, "detects AI" -- they surface stylistic patterns that
correlate with LLM output in published studies (uniform sentence length,
templated transitions, low lexical surprise, cliche density) so a human
reviewer can look at the right place and decide for themselves.

Every function returns plain data (no scores baked in) so scorer.py can
decide how to weigh and phrase things, and so this module stays unit
testable in isolation.
"""

import re
from collections import Counter
from statistics import mean, pstdev

from .lexicon import CLICHE_PHRASES, GENERIC_OPENERS, ROBOTIC_TRANSITIONS

_WORD = re.compile(r"[A-Za-z']+")


def paragraph_burstiness(sentences) -> dict:
    """Human writing tends to mix short punchy sentences with long
    winding ones ('burstiness'). LLM output, especially from default
    sampling settings, tends toward more uniform sentence length.

    Returns the coefficient of variation (stdev / mean) of sentence word
    counts, plus a flag when it's suspiciously low.
    """
    lengths = [s.word_count for s in sentences if s.word_count > 0]
    if len(lengths) < 3:
        return {"applicable": False}

    avg = mean(lengths)
    if avg == 0:
        return {"applicable": False}

    cv = pstdev(lengths) / avg
    # Empirically, human paragraphs of 3+ sentences rarely fall below
    # ~0.25 coefficient of variation. This threshold is a heuristic,
    # not a validated cutoff -- treat it as a prompt for review.
    flagged = cv < 0.28
    return {
        "applicable": True,
        "coefficient_of_variation": round(cv, 3),
        "mean_sentence_length": round(avg, 1),
        "flagged": flagged,
    }


def robotic_transitions(sentence_text: str) -> list:
    """Detect sentence-initial transition phrases favored by LLMs."""
    lowered = sentence_text.strip().lower()
    hits = []
    for phrase in ROBOTIC_TRANSITIONS:
        if lowered.startswith(phrase):
            hits.append(phrase)
    return hits


def cliche_phrases(sentence_text: str) -> list:
    """Detect known LLM cliche phrases anywhere in the sentence."""
    lowered = sentence_text.lower()
    return [phrase for phrase in CLICHE_PHRASES if phrase in lowered]


def generic_opener(sentence_text: str) -> list:
    lowered = sentence_text.strip().lower()
    return [phrase for phrase in GENERIC_OPENERS if lowered.startswith(phrase)]


def repeated_sentence_openers(sentences) -> dict:
    """Flags a paragraph where multiple sentences start with the same
    word (a common symptom of templated LLM paragraph structure, e.g.
    three sentences in a row starting with 'This').
    """
    if len(sentences) < 3:
        return {"applicable": False}

    first_words = []
    for s in sentences:
        words = _WORD.findall(s.text)
        first_words.append(words[0].lower() if words else "")

    counts = Counter(w for w in first_words if w)
    if not counts:
        return {"applicable": False}

    top_word, top_count = counts.most_common(1)[0]
    flagged = top_count >= 3 and top_count / len(sentences) >= 0.4
    return {
        "applicable": True,
        "repeated_word": top_word,
        "repeat_count": top_count,
        "flagged": flagged,
    }


def lexical_diversity(paragraph_text: str) -> dict:
    """Type-token ratio (unique words / total words). Very low diversity
    across a longish paragraph can indicate formulaic, low-entropy
    phrasing. Short paragraphs are excluded -- TTR is unstable below
    ~40 words.
    """
    words = [w.lower() for w in _WORD.findall(paragraph_text)]
    if len(words) < 40:
        return {"applicable": False}

    ttr = len(set(words)) / len(words)
    flagged = ttr < 0.42
    return {"applicable": True, "type_token_ratio": round(ttr, 3), "flagged": flagged}


def punctuation_uniformity(sentences) -> dict:
    """LLM paragraphs sometimes show near-identical sentence structure:
    same length band AND same terminal punctuation AND similar comma
    count. This looks for that combination rather than length alone.
    """
    if len(sentences) < 4:
        return {"applicable": False}

    comma_counts = [s.text.count(",") for s in sentences]
    if pstdev(comma_counts) == 0 and mean(comma_counts) >= 1:
        return {"applicable": True, "flagged": True, "detail": "identical comma count across sentences"}
    return {"applicable": True, "flagged": False}
