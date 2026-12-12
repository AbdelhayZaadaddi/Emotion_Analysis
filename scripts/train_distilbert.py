"""Fine-tune DistilBERT and compare it on the same checks as the SVM.

Run from the project root: python scripts/train_distilbert.py
Needs: torch, transformers, pandas, scikit-learn
"""
import csv
import json
import time

import pandas as pd
import torch
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, f1_score)
from sklearn.model_selection import train_test_split
from transformers import (AutoModelForSequenceClassification, AutoTokenizer,
                          get_linear_schedule_with_warmup, set_seed)

from build_dataset import LABELS, ROOT, normalize
from negation import test_rows, train_rows

OUT = ROOT / "models" / "distilbert"
EPOCHS, BATCH, REDDIT_ROWS = 3, 32, 3000

set_seed(42)
device = "mps" if torch.backends.mps.is_available() else "cpu"

data = pd.read_csv(ROOT / "dataset_augmented" / "train_augmented.csv")
original = data[data.source == "original"]
# 20% of the Reddit comments are never trained on: they measure other writing styles.
reddit_train, reddit_eval = train_test_split(
    data[data.source == "goemotions"], test_size=0.2,
    stratify=data[data.source == "goemotions"].label, random_state=42)
train = pd.concat([original, reddit_train.sample(REDDIT_ROWS, random_state=42),
                   train_rows()])


def split(name):
    frame = pd.read_csv(ROOT / "dataset" / f"{name}.csv")
    frame["text"] = frame.text.map(normalize)
    return frame


validation = split("validation")
tokenizer = AutoTokenizer.from_pretrained("distilbert-base-uncased")
model = AutoModelForSequenceClassification.from_pretrained(
    "distilbert-base-uncased", num_labels=len(LABELS),
    id2label=dict(enumerate(LABELS)),
    label2id={n: i for i, n in enumerate(LABELS)}).to(device)


def encode(texts):
    return tokenizer(list(texts), padding=True, truncation=True,
                     max_length=96, return_tensors="pt").to(device)


@torch.no_grad()
def predict(texts):
    model.eval()
    texts, out = list(texts), []
    for i in range(0, len(texts), 64):
        out += model(**encode(texts[i:i + 64])).logits.argmax(1).tolist()
    return out


def scores(frame):
    p = predict(frame.text)
    return {"accuracy": round(accuracy_score(frame.label, p), 4),
            "macro_f1": round(f1_score(frame.label, p, average="macro"), 4)}


optimizer = torch.optim.AdamW(model.parameters(), lr=3e-5, weight_decay=0.01)
steps = EPOCHS * ((len(train) + BATCH - 1) // BATCH)
scheduler = get_linear_schedule_with_warmup(optimizer, steps // 10, steps)
best = 0

print(f"Training on {len(train)} texts ({device})", flush=True)
for epoch in range(EPOCHS):
    model.train()
    start = time.time()
    shuffled = train.sample(frac=1, random_state=epoch)
    for i in range(0, len(shuffled), BATCH):
        batch = shuffled.iloc[i:i + BATCH]
        labels = torch.tensor(batch.label.values, device=device)
        model(**encode(batch.text), labels=labels).loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        scheduler.step()
        optimizer.zero_grad()
    result = scores(validation)
    print(f"epoch {epoch + 1}: validation {result} ({time.time() - start:.0f}s)", flush=True)
    if result["macro_f1"] > best:  # keep the epoch that does best on validation
        best = result["macro_f1"]
        model.save_pretrained(OUT)
        tokenizer.save_pretrained(OUT)

model = AutoModelForSequenceClassification.from_pretrained(OUT).to(device)
with open(ROOT / "results" / "improvement" / "complex_text_predictions.csv") as f:
    hard = list(csv.DictReader(f))
guesses = predict(normalize(r["Text"]) for r in hard)
test = split("test")
report = {
    "validation": scores(validation),
    "test": scores(test),
    "reddit_unseen": scores(reddit_eval),
    "negation": scores(test_rows()),
    "hard_sentences": f"{sum(LABELS[g] == r['Expected'].lower() for g, r in zip(guesses, hard))}/{len(hard)}",
}
predicted = predict(test.text)
names = [n.capitalize() for n in LABELS]
per_class = classification_report(test.label, predicted, target_names=names, output_dict=True)
report["per_emotion"] = {
    n: {k: round(per_class[n][k], 4) for k in ("precision", "recall", "f1-score")}
    for n in names}
report["confusion_matrix"] = confusion_matrix(test.label, predicted).tolist()
print(json.dumps(report, indent=2))
(ROOT / "results" / "improvement" / "distilbert_results.json").write_text(json.dumps(report, indent=2))
