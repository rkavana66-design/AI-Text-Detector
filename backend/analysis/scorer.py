"""
scorer.py

Turns raw heuristic signals into the response the API sends back:
- per-sentence flags with plain-language reasons
- per-paragraph flags (burstiness, repeated openers, lexical diversity --
  these are properties of a paragraph, not a single sentence)
- an essay-level summary that reports a *distribution*, not a single
  percentage, plus an explicit accuracy disclaimer

Design choice (see README "honesty in accuracy"): we never emit a number
like "87% AI". We emit a severity band per sentence (none/low/medium/high)
derived from how many independent heuristics fired, and we always show the
reasons next to the severity so a reader can judge the evidence rather
than trust a black-box score.
"""

from dataclasses import dataclass, field

from . import heuristics as h

SEVERITY_ORDER = ["none", "low", "medium", "high"]

REASON_TEXT = {
    "robotic_transition": "Opens with a transition phrase ('{value}') that shows up disproportionately often in AI-generated writing.",
    "cliche_phrase": "Contains a stock phrase ('{value}') common in LLM output.",
    "generic_opener": "Opens with a generic, low-specificity framing ('{value}') often used as filler.",
    "paragraph_burstiness": "This paragraph's sentence lengths are unusually uniform (low variation), which is more typical of generated text than human drafting.",
    "repeated_openers": "Several sentences in this paragraph start with the same word ('{value}'), suggesting templated structure.",
    "low_lexical_diversity": "This paragraph reuses a narrow vocabulary relative to its length (low lexical diversity).",
    "punctuation_uniformity": "Sentences in this paragraph share an unusually identical internal structure (comma pattern).",
}


@dataclass
class SentenceFlag:
    sentence_id: str
    paragraph_id: str
    text: str
    start: int
    end: int
    severity: str
    categories: list = field(default_factory=list)
    reasons: list = field(default_factory=list)


@dataclass
class ParagraphFlag:
    paragraph_id: str
    category: str
    reason: str
    metric: dict


def _severity_from_count(n: int) -> str:
    if n >= 3:
        return "high"
    if n == 2:
        return "medium"
    if n == 1:
        return "low"
    return "none"


def score_sentence(sentence) -> SentenceFlag:
    categories: list = []
    reasons: list = []

    transitions = h.robotic_transitions(sentence.text)
    if transitions:
        categories.append("robotic_transition")
        reasons.append(REASON_TEXT["robotic_transition"].format(value=transitions[0]))

    cliches = h.cliche_phrases(sentence.text)
    if cliches:
        categories.append("cliche_phrase")
        reasons.append(REASON_TEXT["cliche_phrase"].format(value=cliches[0]))

    openers = h.generic_opener(sentence.text)
    if openers:
        categories.append("generic_opener")
        reasons.append(REASON_TEXT["generic_opener"].format(value=openers[0]))

    severity = _severity_from_count(len(categories))

    return SentenceFlag(
        sentence_id=sentence.id,
        paragraph_id=sentence.paragraph_id,
        text=sentence.text,
        start=sentence.start,
        end=sentence.end,
        severity=severity,
        categories=categories,
        reasons=reasons,
    )


def score_paragraph(paragraph) -> list:
    """Returns paragraph-level flags (not tied to one sentence)."""
    flags: list = []

    burst = h.paragraph_burstiness(paragraph.sentences)
    if burst.get("applicable") and burst.get("flagged"):
        flags.append(
            ParagraphFlag(
                paragraph_id=paragraph.id,
                category="paragraph_burstiness",
                reason=REASON_TEXT["paragraph_burstiness"],
                metric={"coefficient_of_variation": burst["coefficient_of_variation"]},
            )
        )

    openers = h.repeated_sentence_openers(paragraph.sentences)
    if openers.get("applicable") and openers.get("flagged"):
        flags.append(
            ParagraphFlag(
                paragraph_id=paragraph.id,
                category="repeated_openers",
                reason=REASON_TEXT["repeated_openers"].format(value=openers["repeated_word"]),
                metric={"repeat_count": openers["repeat_count"]},
            )
        )

    diversity = h.lexical_diversity(paragraph.text)
    if diversity.get("applicable") and diversity.get("flagged"):
        flags.append(
            ParagraphFlag(
                paragraph_id=paragraph.id,
                category="low_lexical_diversity",
                reason=REASON_TEXT["low_lexical_diversity"],
                metric={"type_token_ratio": diversity["type_token_ratio"]},
            )
        )

    punct = h.punctuation_uniformity(paragraph.sentences)
    if punct.get("applicable") and punct.get("flagged"):
        flags.append(
            ParagraphFlag(
                paragraph_id=paragraph.id,
                category="punctuation_uniformity",
                reason=REASON_TEXT["punctuation_uniformity"],
                metric={},
            )
        )

    return flags


def build_summary(sentence_flags: list, paragraph_flags: list) -> dict:
    total = len(sentence_flags)
    counts = {level: 0 for level in SEVERITY_ORDER}
    for sf in sentence_flags:
        counts[sf.severity] += 1

    category_counts: dict = {}
    for sf in sentence_flags:
        for c in sf.categories:
            category_counts[c] = category_counts.get(c, 0) + 1
    for pf in paragraph_flags:
        category_counts[pf.category] = category_counts.get(pf.category, 0) + 1

    flagged_sentence_count = counts["medium"] + counts["high"]
    proportion_flagged = round(flagged_sentence_count / total, 3) if total else 0.0

    return {
        "total_sentences": total,
        "severity_distribution": counts,
        "proportion_medium_or_higher": proportion_flagged,
        "top_categories": sorted(category_counts.items(), key=lambda kv: -kv[1]),
        "disclaimer": (
            "This report surfaces stylistic patterns associated with LLM output "
            "(uniform sentence length, templated transitions, cliche phrasing, "
            "low lexical diversity). It is not proof of AI authorship: human "
            "writers can produce any of these patterns, and AI writers can avoid "
            "all of them. Treat every flag as a prompt for human judgment, not a verdict."
        ),
    }


def analyze(paragraphs) -> dict:
    sentence_flags: list = []
    paragraph_flags: list = []

    for paragraph in paragraphs:
        for sentence in paragraph.sentences:
            sentence_flags.append(score_sentence(sentence))
        paragraph_flags.extend(score_paragraph(paragraph))

    summary = build_summary(sentence_flags, paragraph_flags)

    return {
        "sentences": sentence_flags,
        "paragraph_flags": paragraph_flags,
        "summary": summary,
    }
