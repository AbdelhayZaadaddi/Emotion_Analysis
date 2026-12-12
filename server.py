"""Web interface for EmotionAI.

Run from the project root:  python server.py   then open http://127.0.0.1:8000
"""
import csv
import json
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from src.prediction import (MODEL_NAME, MODELS, analyze, use_model, explain_mixed, find_mixed,
                            split_parts, word_influence)
from src.topics import find_topics

ROOT = Path(__file__).resolve().parent
EMOTIONS = {"Sadness", "Joy", "Love", "Anger", "Fear", "Surprise"}

app = FastAPI()
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


class Text(BaseModel):
    text: str = Field(max_length=5000)
    model: str | None = None


class Reviews(BaseModel):
    texts: list[str] = Field(max_length=100)
    model: str | None = None


def read(text):
    emotion, confidence = analyze(text)
    if emotion not in EMOTIONS:
        return {"error": emotion}
    return {"emotion": emotion, "scores": confidence,
            "confidence": confidence[emotion] if confidence else None}


def mixed_of(text):
    mixed = find_mixed(text)
    if not mixed:
        return None
    (good, _), (bad, bad_score) = mixed
    return {"positive": good, "negative": bad, "confidence": bad_score}


@app.get("/api/info")
def info():
    path = ROOT / "results" / "improvement" / "distilbert_results.json"
    with open(ROOT / "data" / "sample_reviews.csv", encoding="utf-8") as f:
        sample = [[row["date"], row["review"]] for row in csv.DictReader(f)]
    proof = ROOT / "results" / "improvement" / "model_evidence.json"
    return {"model": MODEL_NAME, "models": list(MODELS), "sample": sample,
            "evidence": json.loads(proof.read_text()) if proof.exists() else None,
            "results": json.loads(path.read_text()) if path.exists() else None}


@app.post("/api/analyze")
def analyze_one(body: Text):
    with use_model(body.model):
        return explain(body)


def explain(body):
    result = read(body.text)
    if "error" in result:
        return result
    parts = split_parts(body.text)
    result["mixed"] = mixed_of(body.text)
    if result["mixed"]:
        result["words"], result["scores"] = explain_mixed(body.text)
    else:
        words = word_influence(body.text, result["emotion"])
        result["words"] = words and [(w, s, result["emotion"]) for w, s in words]
    result["parts"] = [{"text": p, **read(p)} for p in parts] if len(parts) > 1 else []
    return result


@app.post("/api/reviews")
def analyze_reviews(body: Reviews):
    with use_model(body.model):
        return read_all(body)


def read_all(body):
    rows = []
    for text in body.texts:
        text = text[:5000]
        row = read(text)
        row.pop("scores", None)
        rows.append({"text": text, **row,
                     "mixed": None if "error" in row else mixed_of(text),
                     "topics": [] if "error" in row else find_topics(text)})
    return rows


app.mount("/", StaticFiles(directory=ROOT / "web", html=True))

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
