# EmotionAI: emotion detection in English text

EmotionAI helps you understand **customer reviews and feedback**. It reads English text and says which of six emotions it expresses:
**sadness, joy, love, anger, fear or surprise**. It has a web dashboard built with Streamlit.

## 1. The project in one picture

![Project steps](results/readme/project_steps.png)

## 2. The data

The main data is the Hugging Face *Emotion* dataset. It has three parts:

| Part | Texts | What it is for |
|---|---|---|
| Train | 16,000 | The model learns from it |
| Validation | 2,000 | Used to compare choices |
| Test | 2,000 | Used to check the final result |

![Texts per emotion](results/readme/data_balance.png)

- The emotions are **not balanced**: there are many joy texts and few surprise texts.
- Almost all original texts contain the word "feel" ("i feel happy"). A model trained
  only on them struggles with other ways of writing.
- To fix this, Reddit comments from **GoEmotions** were added. DistilBERT used 3,000 of them.

## 3. The models

First, four classic models were compared:

![First comparison](results/readme/first_models.png)

**F1 score** is a mark out of 100 that treats each emotion as equally important.
The SVM was the best, so it was tuned and improved.

**DistilBERT** was trained afterwards. It is a small neural network that already knows English,
and it reads the words in context instead of just counting them.

![SVM vs DistilBERT](results/readme/svm_vs_distilbert.png)

**Accuracy** is the percentage of correct answers. DistilBERT also had the extra Reddit
data, so its gain comes from both the model and the data.

![DistilBERT per emotion](results/readme/distilbert_per_emotion.png)

## 4. How the app answers today

The app uses **DistilBERT** and shows a confidence for all six emotions. If the DistilBERT
folder is missing (for example on a fresh clone), it falls back to the **SVM**, which gives
an answer without confidence values.

![How a prediction works](results/readme/how_prediction_works.png)

The detection page also shows:
- a second emotion when the text is mixed
- the words that pushed the answer (estimated by removing one word at a time)
- the emotion of each sentence, for texts with several sentences

DistilBERT was also trained on short template sentences with negation (`scripts/negation.py`).

## Customer feedback analysis

The **Feedback Analysis** page takes a CSV file of reviews and shows the share of positive and
negative and mixed reviews, the emotions found, which reviews to read first and a CSV of the results.
`data/sample_reviews.csv` contains invented examples.

The model was **not trained on customer reviews**, and it has no "neutral" answer: a factual
sentence still gets an emotion. Check important results by hand.

## 5. Run the project

You need Python 3.11.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m streamlit run app.py   # not the Anaconda "streamlit"
```

DistilBERT is not stored in Git. To create it (a few minutes on an Apple M1 Pro):

```bash
python scripts/build_dataset.py
python scripts/train_distilbert.py
```

### Web interface

A second interface, made for customer feedback, uses the same model:

```bash
python server.py
```

Then open http://127.0.0.1:8000. It also shows what customers talk about (food, delivery, price,
support, quality, app and website), how each topic feels, and a short summary. Topics are
found from keyword lists in `src/topics.py`, so a review using other words gets no topic.
The report also compares the latest period with the one before, lists the words that come back
in complaints and can be printed or saved as a PDF.

Charts show which topics to fix first, which feeling goes with each topic and, when the CSV
has a date column (`2026-12-31` or `31/12/2026`), how complaints change over time.
You can choose the model at the top of the page: DistilBERT or the improved SVM.
It does not save any text. The code is in `server.py` and `web/`.

## 6. Folders

| Folder or file | Content |
|---|---|
| `app.py` | The web dashboard |
| `src/` | Cleaning, prediction and history code |
| `notebooks/` | Steps 1 to 6 |
| `scripts/` | New data, DistilBERT training, README charts |
| `dataset*/` | Data at each stage |
| `models/` | Saved models (DistilBERT is 256 MB, do not push it to GitHub) |
| `results/` | Scores and charts |

## 7. Limits and next improvements

**Limits**
- English only, and one emotion per sentence.
- Surprise is the weakest emotion.
- Negation is only partly solved: "I am not happy" now gives sadness, but on 24 negated
  sentences with new wording DistilBERT gets only 7 right.
- The confidence can be very high even when the answer is wrong.
- The improved SVM scored higher than the previous SVM on validation, but not on test.
- The Reddit score uses the same source as part of the training data, so real users' text
  may score lower.

**Planned**
- [ ] Add more varied negation examples
- [ ] Add more surprise examples
- [ ] Build a hand-written hard test set
