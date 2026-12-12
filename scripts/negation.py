"""Template sentences that teach (and test) negation: "i am not happy".

There is no neutral class, so a negated feeling is mapped to the closest opposite:
"not happy" -> sadness, "not sad / angry / scared" -> joy.
Test words and sentence patterns are never used for training.
"""
import pandas as pd

SADNESS, JOY = 0, 1
TRAIN_WORDS = {
    SADNESS: ["happy", "glad", "excited", "cheerful", "pleased", "satisfied", "okay", "good"],
    JOY: ["sad", "unhappy", "angry", "scared", "afraid", "worried", "upset", "lonely"],
}
TEST_WORDS = {
    SADNESS: ["joyful", "delighted", "content", "great"],
    JOY: ["depressed", "furious", "terrified", "miserable"],
}
TRAIN_PATTERNS = [
    "i am not {}", "im not {}", "i dont feel {}", "i do not feel {}",
    "i am not feeling {}", "i never feel {}", "im not {} anymore",
    "i am not {} at all", "today i am not very {}", "honestly im not that {}",
]
TEST_PATTERNS = ["i cant say i am {}", "i didnt feel {} today", "she is not {} about this"]
# Plain positive forms, so the model does not learn that the word alone decides.
OPPOSITE = {SADNESS: JOY, JOY: SADNESS}
PLAIN_LABEL = {"angry": 3, "furious": 3, "scared": 4, "afraid": 4, "worried": 4, "terrified": 4}


def build(words, patterns):
    rows = []
    for negated_label, group in words.items():
        for word in group:
            rows += [(p.format(word), negated_label) for p in patterns]
            plain = PLAIN_LABEL.get(word, OPPOSITE[negated_label])
            rows += [(t.format(word), plain) for t in ("i am {}", "i feel so {}", "im really {} today")]
    return pd.DataFrame(rows, columns=["text", "label"])


def train_rows():
    return build(TRAIN_WORDS, TRAIN_PATTERNS)


def test_rows():
    """Negated sentences only."""
    frame = build(TEST_WORDS, TEST_PATTERNS)
    return frame[frame.text.str.contains("not|cant|didnt")]
