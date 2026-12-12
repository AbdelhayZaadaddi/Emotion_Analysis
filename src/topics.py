"""Find what a review talks about, using keyword lists, and how each topic feels."""
import re

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

from src.prediction import NEGATIVE, POSITIVE, analyze, split_parts

# Add words here to fit your own domain
KEYWORDS = {
    "Food": r"food|meal[s]?|dish(?:es)?|tast(?:e|ed|es|y)|delicious|menu|drink[s]?|coffee|pizza",
    "Delivery": r"deliver(?:y|ed|ing)?|shipping|shipped|ship|package|parcel|arriv(?:e|ed|al)|courier|late",
    "Price": r"price[sd]?|pric(?:e?y|ing)|cost[s]?|expensive|cheap|value|money|charg(?:e|ed|es)|refund(?:ed)?|fee[s]?|payment",
    "Support": r"support|service|staff|agent[s]?|reply|replied|answer(?:ed)?|help(?:ed|ful)?|manager|waiter|team",
    "Quality": r"quality|broken|broke|design|material[s]?|battery|screen|works?|working|product|durable|defect(?:ive)?",
    "App and website": r"app|application|website|site|crash(?:es|ed)?|login|password|interface|update|bug[s]?",
}
PATTERNS = {name: re.compile(rf"\b(?:{words})\b", re.IGNORECASE)
            for name, words in KEYWORDS.items()}
MOOD_ORDER = ["negative", "positive", "other"]  # a complaint wins

# Words that say nothing about the problem itself
DULL = ENGLISH_STOP_WORDS | set("""really just got im ive dont didnt doesnt cant wont
    like feel felt time use used order ordered product thing things said says
    angry annoyed furious upset disappointed sad happy worried scared terrified cheated
    mad frustrated frustrating unhappy love loved hate hated feeling""".split())


def key_words(part, topic_pattern):
    """Words and word pairs of one sentence that may explain a complaint."""
    words = re.findall(r"[a-z0-9]+", re.sub(r"['’]", "", part.lower()))
    kept = [None if w in DULL or len(w) < 3 and not w.isdigit()
            or topic_pattern.fullmatch(w) else w for w in words]
    pairs = [f"{a} {b}" for a, b in zip(kept, kept[1:]) if a and b]

    return sorted({w for w in kept if w and not w.isdigit()} | set(pairs))


def mood(emotion, confidence):
    if confidence is not None and confidence < 0.6:
        return "other"
    if emotion in NEGATIVE:
        return "negative"
    return "positive" if emotion in POSITIVE else "other"


def find_topics(text):
    """Return [{"topic": ..., "mood": ..., "emotion": ...}] for one review."""
    found = {}

    for part in split_parts(text):
        names = [name for name, pattern in PATTERNS.items() if pattern.search(part)]
        if not names:
            continue

        emotion, scores = analyze(part)
        if emotion not in POSITIVE | NEGATIVE | {"Surprise"}:
            continue

        feeling = mood(emotion, scores[emotion] if scores else None)

        for name in names:
            old = found.get(name)
            if old is None or MOOD_ORDER.index(feeling) < MOOD_ORDER.index(old["mood"]):
                found[name] = {"topic": name, "mood": feeling, "emotion": emotion,
                               "words": key_words(part, PATTERNS[name]) if feeling == "negative" else []}

    return list(found.values())
