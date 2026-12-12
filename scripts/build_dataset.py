"""Build dataset_augmented/train_augmented.csv = cleaned original train + GoEmotions.

Validation and test are never modified; they are only used to remove overlaps.
Run from the project root: python scripts/build_dataset.py
"""
import csv
import re
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXTERNAL = ROOT / "dataset_external" / "goemotions"
OUTPUT = ROOT / "dataset_augmented" / "train_augmented.csv"
URL = "https://raw.githubusercontent.com/google-research/google-research/master/goemotions/data/"

LABELS = ["sadness", "joy", "love", "anger", "fear", "surprise"]
# Only clear matches. Comments with any other or several emotions are skipped.
MAPPING = {
    "sadness": 0, "grief": 0,
    "joy": 1, "amusement": 1, "excitement": 1,
    "love": 2,
    "anger": 3, "annoyance": 3,
    "fear": 4, "nervousness": 4,
    "surprise": 5,
}


def normalize(text):
    """Write text the way the original dataset does (lowercase, no apostrophes)."""
    text = text.lower().replace("[name]", " ").replace("[religion]", " ")
    text = re.sub(r"http\S+|www\S+", " ", text)
    text = re.sub(r"['’]", "", text)
    text = re.sub(r"[^a-z\s]", " ", text)
    return " ".join(text.split())


def download(name):
    path = EXTERNAL / name
    if not path.exists():
        EXTERNAL.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(URL + name, path)
    return path.read_text(encoding="utf-8").splitlines()


def read_split(name):
    with open(ROOT / "dataset" / f"{name}.csv", encoding="utf-8") as f:
        return [(normalize(r["text"]), int(r["label"])) for r in csv.DictReader(f)]


def main():
    names = download("emotions.txt")
    rows = [(text, label, "original") for text, label in read_split("train")]

    for split in ("train.tsv", "dev.tsv", "test.tsv"):
        for line in download(split):
            text, ids, _ = line.split("\t")
            found = [names[int(i)] for i in ids.split(",")]
            targets = {MAPPING.get(name) for name in found}
            if len(targets) == 1 and None not in targets:
                rows.append((normalize(text), targets.pop(), "goemotions"))

    held_out = {t for name in ("validation", "test") for t, _ in read_split(name)}
    labels_by_text = defaultdict(set)
    for text, label, _ in rows:
        labels_by_text[text].add(label)

    kept, seen, removed = [], set(), Counter()
    for text, label, source in rows:
        if len(text.split()) < 2:
            removed["too short"] += 1
        elif text in held_out:
            removed["also in validation/test"] += 1
        elif len(labels_by_text[text]) > 1:
            removed["conflicting labels"] += 1
        elif text in seen:
            removed["duplicate"] += 1
        else:
            seen.add(text)
            kept.append((text, label, source))

    OUTPUT.parent.mkdir(exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["text", "label", "source"])
        writer.writerows(kept)

    print("Removed:", dict(removed))
    print("Kept:", len(kept), dict(Counter(s for _, _, s in kept)))
    for i, name in enumerate(LABELS):
        by = Counter(s for _, l, s in kept if l == i)
        print(f"{name:9} original={by['original']:5} added={by['goemotions']:5}")


if __name__ == "__main__":
    main()
