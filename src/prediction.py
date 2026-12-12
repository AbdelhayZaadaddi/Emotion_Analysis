import math
import re
from contextlib import contextmanager
from contextvars import ContextVar

import joblib

from pathlib import Path
from src.preprocessing import preprocess_v2


BASE_DIR = Path(__file__).resolve().parent.parent

SVM_PATH = BASE_DIR / "models" / "best_model_improved.pkl"

BERT_PATH = BASE_DIR / "models" / "distilbert"


EMOTIONS = {
    0: "Sadness",
    1: "Joy",
    2: "Love",
    3: "Anger",
    4: "Fear",
    5: "Surprise"
}


def load_models():
    """Every model that can run here. The first one is the default."""

    models = {}

    # DistilBERT s'il a été entraîné, sinon le SVM
    if (BERT_PATH / "config.json").exists():

        try:
            import torch
            from transformers import (
                AutoModelForSequenceClassification,
                AutoTokenizer
            )

            tokenizer = AutoTokenizer.from_pretrained(BERT_PATH)
            model = AutoModelForSequenceClassification.from_pretrained(
                BERT_PATH
            ).eval()

        except (ImportError, OSError) as error:
            print(f"DistilBERT unavailable, using SVM: {error}")

        else:

            def scores(text):

                inputs = tokenizer(
                    text,
                    truncation=True,
                    max_length=96,
                    return_tensors="pt"
                )

                with torch.no_grad():
                    logits = model(**inputs).logits[0]

                values = logits.softmax(0).tolist()

                return {EMOTIONS[i]: v for i, v in enumerate(values)}

            models["DistilBERT"] = scores

    svm = joblib.load(SVM_PATH)

    def label_only(text):

        return EMOTIONS[int(svm.predict([text])[0])]

    models["SVM"] = label_only

    return models


MODELS = load_models()

MODEL_NAME = next(iter(MODELS))

_current = ContextVar("model", default=MODEL_NAME)


@contextmanager
def use_model(name):
    """Run every analysis inside this block with the chosen model."""
    token = _current.set(name if name in MODELS else MODEL_NAME)
    try:
        yield _current.get()
    finally:
        _current.reset(token)


def analyze(text):
    """Return (emotion or message, confidence per emotion or None)."""

    if not text.strip():
        return "Please enter a text.", None

    processed_text = preprocess_v2(text)

    if not processed_text.strip():
        return "No meaningful text detected.", None

    result = MODELS[_current.get()](processed_text)

    # Le SVM ne fournit pas de probabilités
    if isinstance(result, str):
        return result, None

    return max(result, key=result.get), result


def predict_emotion(text):

    return analyze(text)[0]


def split_sentences(text):
    parts = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [p for p in parts if preprocess_v2(p).strip()]


def word_influence(text, emotion, max_words=60):
    """How much each word supports the emotion: remove it and see what changes.

    Returns [(word, strength between -1 and 1)], or None with the SVM.
    """
    words = text.split()

    if not 2 <= len(words) <= max_words:
        return None

    def log_odds(sentence):
        confidence = analyze(sentence)[1]
        if confidence is None:
            return None
        p = min(max(confidence[emotion], 1e-6), 1 - 1e-6)
        return math.log(p / (1 - p))

    full = log_odds(text)

    if full is None:
        return None

    drops = []
    for i in range(len(words)):
        without = log_odds(" ".join(words[:i] + words[i + 1:]))
        drops.append(0.0 if without is None else full - without)

    # Small changes are noise: only scale up when some word clearly matters
    largest = max(max(abs(d) for d in drops), 1.0)

    return [(w, d / largest) for w, d in zip(words, drops)]


def analyze_many(texts):
    """Analyze a list of texts. Returns [(emotion or None, confidence or None)]."""
    results = []

    for text in texts:
        emotion, confidence = analyze(str(text))

        if emotion not in EMOTIONS.values():
            results.append((None, None))
        else:
            results.append(
                (emotion, confidence[emotion] if confidence else None)
            )

    return results


POSITIVE = {"Joy", "Love"}
NEGATIVE = {"Sadness", "Anger", "Fear"}


def split_parts(text):
    """Sentences, also cut at "but", "however" and "although"."""
    parts = []

    for sentence in split_sentences(text):
        pieces = re.split(
            r"[,;]?\s*\b(?:but|however|although)\b[,]?\s*",
            sentence,
            flags=re.IGNORECASE
        )
        pieces = [p.strip() for p in pieces if p.strip()]

        # Des morceaux trop courts ("but no") n'ont pas de sens seuls
        if all(len(p.split()) >= 3 for p in pieces):
            parts += pieces
        else:
            parts.append(sentence)

    return parts


def find_mixed(text, threshold=0.8):
    """Return (positive, negative) as (emotion, confidence) when both are clear.

    None for a text with one side only, or with the SVM.
    """
    parts = split_parts(text)

    if len(parts) < 2:
        return None

    best = {}

    for part in parts:
        emotion, confidence = analyze(part)

        if confidence is None or confidence[emotion] < threshold:
            continue

        for side, group in (("positive", POSITIVE), ("negative", NEGATIVE)):
            if emotion in group and confidence[emotion] > best.get(side, ("", 0))[1]:
                best[side] = (emotion, confidence[emotion])

    if len(best) < 2:
        return None

    return best["positive"], best["negative"]


def explain_mixed(text):
    """Words and scores for a mixed text, taken from its parts and not the whole.

    Returns (words, scores): words is [(word, strength, emotion)] in the order of
    the text, scores is the average of the parts, weighted by their length.
    """
    tokens = text.split()
    words = [(token, 0.0, None) for token in tokens]
    totals = {name: 0.0 for name in EMOTIONS.values()}
    total_words = 0
    position = 0

    for part in split_parts(text):
        emotion, confidence = analyze(part)

        if confidence is None:
            continue

        length = len(part.split())
        total_words += length

        for name, value in confidence.items():
            totals[name] += value * length

        influence = word_influence(part, emotion) or []

        # Replacer chaque mot à sa position dans le texte d'origine
        for word, strength in influence:
            for i in range(position, len(tokens)):
                if tokens[i].strip(",;") == word.strip(",;"):
                    words[i] = (tokens[i], strength, emotion)
                    position = i + 1
                    break

    return words, {name: value / max(total_words, 1) for name, value in totals.items()}
