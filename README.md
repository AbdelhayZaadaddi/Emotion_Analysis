# EmotionAI: emotion detection in English text

EmotionAI reads an English sentence and says which of six emotions it expresses:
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

## 5. Run the project

You need Python 3.11.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

DistilBERT is not stored in Git. To create it (a few minutes on an Apple M1 Pro):

```bash
python scripts/build_dataset.py
python scripts/train_distilbert.py
```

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
- Negation can fail: "I am not happy" is detected as joy, by both models.
- The confidence can be very high even when the answer is wrong.
- The improved SVM scored higher than the previous SVM on validation, but not on test.
- The Reddit score uses the same source as part of the training data, so real users' text
  may score lower.

**Planned**
- [ ] Add training examples with negation ("not happy")
- [ ] Add more surprise examples
- [ ] Build a hand-written hard test set
