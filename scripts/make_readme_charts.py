"""Create the charts shown in README.md.  Run: python scripts/make_readme_charts.py"""
from pathlib import Path

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "readme"
OUT.mkdir(parents=True, exist_ok=True)
NAMES = ["Sadness", "Joy", "Love", "Anger", "Fear", "Surprise"]
GREY, PURPLE, GREEN = "#9AA5B8", "#7965D5", "#2E9E6B"


def save(fig, name):
    fig.savefig(OUT / name, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def flow(name, rows, height):
    fig, ax = plt.subplots(figsize=(8, height))
    ax.set_xlim(0, 10)
    ax.set_ylim(len(rows) - 0.5, -0.5)
    ax.axis("off")
    for y, (text, color) in enumerate(rows):
        ax.add_patch(FancyBboxPatch((1.2, y - 0.3), 7.6, 0.6, boxstyle="round,pad=0.05",
                                    fc=color, ec=color, alpha=0.25))
        ax.text(5, y, text, ha="center", va="center", fontsize=11)
        if y:
            ax.annotate("", (5, y - 0.34), (5, y - 0.66), arrowprops={"arrowstyle": "->"})
    save(fig, name)


def bars(name, title, labels, series, ylabel="%"):
    fig, ax = plt.subplots(figsize=(8.5, 4))
    width = 0.8 / len(series)
    for i, (label, values, color) in enumerate(series):
        x = [j - 0.4 + width * (i + 0.5) for j in range(len(labels))]
        drawn = ax.bar(x, values, width, label=label, color=color)
        ax.bar_label(drawn, fmt="%g", fontsize=8)
    ax.set_xticks(range(len(labels)), labels)
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    ax.margins(y=0.15)
    ax.spines[["top", "right"]].set_visible(False)
    if len(series) > 1:
        ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.08), ncols=3)
    save(fig, name)


flow("project_steps.png", [
    ("1. Data: 16,000 train / 2,000 validation / 2,000 test", GREY),
    ("2. Explore the data (notebook 01)", GREY),
    ("3. Clean the text (notebook 02)", GREY),
    ("4. Turn words into numbers with TF-IDF (notebook 03)", GREY),
    ("5. Compare 4 models, tune the best (notebook 04)", PURPLE),
    ("6. Improve the SVM (notebook 05): the app's backup model", PURPLE),
    ("7. Add Reddit data, train DistilBERT: used by the app", GREEN),
], 6)

counts = pd.read_csv(ROOT / "dataset" / "train.csv").label.value_counts().sort_index()
new = pd.read_csv(ROOT / "dataset_augmented" / "train_augmented.csv")
added = new[new.source == "goemotions"].label.value_counts().sort_index()
bars("data_balance.png", "Training texts per emotion", NAMES,
     [("Original data", counts.tolist(), GREY),
      ("Reddit comments available to add", added.tolist(), GREEN)], "texts")

first = pd.read_csv(ROOT / "results" / "evaluation" / "models_comparison.csv")
bars("first_models.png", "First comparison (validation, macro F1)", first.Model.tolist(),
     [("F1", (first["F1-score"] * 100).round(1).tolist(), PURPLE)])

bert = json.loads((ROOT / "results" / "improvement" / "distilbert_results.json").read_text())
bars("svm_vs_distilbert.png", "Improved SVM vs DistilBERT (accuracy)",
     ["Validation", "Test", "Unseen Reddit comments"],
     [("SVM", [91.0, 88.9, 38.4], PURPLE),
      ("DistilBERT", [round(bert[k]["accuracy"] * 100, 1)
                      for k in ("validation", "test", "reddit_unseen")], GREEN)])

bars("distilbert_per_emotion.png", "DistilBERT on the test set, per emotion (F1)", NAMES,
     [("F1", [round(bert["per_emotion"][n]["f1-score"] * 100, 1) for n in NAMES], GREEN)])

flow("how_prediction_works.png", [
    ("Your sentence (English)", GREY),
    ("Cleaning: lowercase, remove links and symbols", GREY),
    ("DistilBERT: reads the words in context", GREEN),
    ("It gives a confidence to each of the 6 emotions", GREEN),
    ("The highest one is the answer", GREEN),
], 4.2)
