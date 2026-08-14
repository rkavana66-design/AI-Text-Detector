"""
lexicon.py

Static word/phrase lists used by the heuristic engine. These lists were
compiled by hand from patterns commonly observed in LLM-generated prose.
They are a starting point, not ground truth -- see README for the
project's honesty-in-accuracy stance. Nothing in this file makes a
claim about authorship; it only names patterns worth surfacing to a
human reviewer.
"""

# Sentence-opening transition words that show up disproportionately often
# in LLM output, especially when repeated across a short span of text.
# A single "Moreover" is unremarkable; five of them in one essay is a signal.
ROBOTIC_TRANSITIONS = [
    "moreover", "furthermore", "additionally", "in addition",
    "consequently", "therefore", "thus", "hence",
    "in conclusion", "to conclude", "in summary", "to summarize",
    "overall", "ultimately", "in essence", "notably",
    "it is important to note that", "it is worth noting that",
    "on the other hand", "in contrast", "conversely",
    "as a result", "for instance", "for example",
]

# Multi-word phrases that appear disproportionately in LLM output relative
# to typical student writing. These are lexical fingerprints, not proof.
CLICHE_PHRASES = [
    "plays a pivotal role", "plays a crucial role", "plays a vital role",
    "in today's society", "in today's world", "in the modern world",
    "delve into", "delving into",
    "underscores the importance", "underscores the significance",
    "testament to", "a testament to",
    "tapestry of", "rich tapestry",
    "navigate the complexities", "navigate the challenges",
    "unwavering commitment", "unwavering dedication",
    "boasts a", "boasts an",
    "stands as a", "serves as a",
    "in the realm of", "in the landscape of",
    "ever-evolving", "ever-changing landscape",
    "shed light on", "sheds light on",
    "at the end of the day",
    "it goes without saying",
    "holistic approach", "holistic understanding",
    "foster a sense of", "fosters a sense of",
    "paved the way", "pave the way",
    "cannot be overstated", "cannot be understated",
    "profound impact", "profound implications",
    "multifaceted", "myriad of",
    "not only... but also", "not only did",
]

# Generic hedge / filler openers that recur when a model pads a paragraph
# with a topic sentence that says little.
GENERIC_OPENERS = [
    "this essay will", "this paper will", "in this essay",
    "throughout my life", "since the beginning of time",
    "from a young age", "as long as i can remember",
]

# Common abbreviations the sentence segmenter must not treat as
# sentence-final periods.
ABBREVIATIONS = {
    "mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "vs", "etc",
    "e.g", "i.e", "u.s", "u.k", "a.m", "p.m", "no", "vol", "fig",
}
