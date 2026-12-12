"""Extra evidence about DistilBERT on the test set, shown in the web interface.

Run from the project root: python scripts/model_evidence.py
"""
import json
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.prediction import MODEL_NAME, analyze  # noqa: E402

if MODEL_NAME != "DistilBERT":
    sys.exit("DistilBERT is not available. Run scripts/train_distilbert.py first.")

NAMES = ["Sadness", "Joy", "Love", "Anger", "Fear", "Surprise"]
test = pd.read_csv(ROOT / "dataset" / "test.csv")
predictions = [analyze(text) for text in test.text]
correct = [emotion == NAMES[label] for (emotion, _), label in zip(predictions, test.label)]
confidence = [scores[emotion] for emotion, scores in predictions]

n, accuracy = len(correct), sum(correct) / len(correct)
# 95% Wilson interval
z = 1.96
centre = (accuracy + z * z / (2 * n)) / (1 + z * z / n)
half = z * math.sqrt(accuracy * (1 - accuracy) / n + z * z / (4 * n * n)) / (1 + z * z / n)

bands = []
for low, high, label in [(0.99, 1.01, "99% or more"), (0.9, 0.99, "90 to 99%"),
                         (0.6, 0.9, "60 to 90%"), (0.0, 0.6, "under 60%")]:
    inside = [ok for ok, c in zip(correct, confidence) if low <= c < high]
    if inside:
        bands.append({"band": label, "texts": len(inside), "accuracy": sum(inside) / len(inside)})

first = pd.read_csv(ROOT / "results" / "evaluation" / "models_comparison.csv")
improved = pd.read_csv(ROOT / "results" / "improvement" / "improved_models_comparison.csv")
bert = json.loads((ROOT / "results" / "improvement" / "distilbert_results.json").read_text())
ladder = [{"model": row.Model, "f1": row["F1-score"]} for _, row in first.iterrows()]
ladder.append({"model": "Improved SVM",
               "f1": improved.set_index("Version").loc["V2 - TF-IDF optimisé", "F1-score"]})
ladder.append({"model": "DistilBERT", "f1": bert["validation"]["macro_f1"]})

evidence = {
    "test_texts": n,
    "accuracy": accuracy,
    "interval": [centre - half, centre + half],
    "guess_most_common": float((test.label == test.label.mode()[0]).mean()),
    "guess_random": 1 / len(NAMES),
    "confidence_bands": bands,
    "ladder": sorted(ladder, key=lambda item: item["f1"]),
}
(ROOT / "results" / "improvement" / "model_evidence.json").write_text(json.dumps(evidence, indent=2))
print(json.dumps(evidence, indent=2))
