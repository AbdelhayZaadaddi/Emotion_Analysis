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


def load_model():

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

            return "DistilBERT", scores

    svm = joblib.load(SVM_PATH)

    def label_only(text):

        return EMOTIONS[int(svm.predict([text])[0])]

    return "SVM", label_only


MODEL_NAME, _model = load_model()


def analyze(text):
    """Return (emotion or message, confidence per emotion or None)."""

    if not text.strip():
        return "Please enter a text.", None

    processed_text = preprocess_v2(text)

    if not processed_text.strip():
        return "No meaningful text detected.", None

    result = _model(processed_text)

    # Le SVM ne fournit pas de probabilités
    if isinstance(result, str):
        return result, None

    return max(result, key=result.get), result


def predict_emotion(text):

    return analyze(text)[0]
