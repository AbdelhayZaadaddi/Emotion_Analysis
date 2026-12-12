# EmotionAI: understand what customers feel

EmotionAI reads English text and finds one of six emotions: **sadness, joy, love, anger, fear or
surprise**. It is built for customer reviews: you upload a CSV file and get charts, the main
complaints and a report you can print.

## 1. Run it

You need Python 3.11. Do this once:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Then start the app:

```bash
source .venv/bin/activate
python server.py
```

Open http://127.0.0.1:8000 and stop it with `Ctrl+C`.

## 2. How a review is analyzed

```
Your review
   |
   v
Cleaning            lowercase, remove links, apostrophes and symbols      src/preprocessing.py
   |
   v
Model               DistilBERT or SVM gives an emotion                    src/prediction.py
   |
   v
Mixed check         is one part positive and another negative?            src/prediction.py
   |
   v
Topics              food, delivery, price, support, quality, app          src/topics.py
   |
   v
Charts and report   in your browser                                       web/app.js
```

- **The model finds the emotion.** It is the only part that was trained.
- **Mixed reviews, topics, complaint phrases and the summary are rules**, not learning. Topics come
  from word lists, and every number in the summary is a count you can check.

## 3. The models

![Project steps](results/readme/project_steps.png)

| Model | What it is | Test accuracy |
|---|---|---|
| **SVM** | Counts words (TF-IDF), then separates the emotions | 88.9% |
| **DistilBERT** | A small neural network that already knows English and reads words in context | 93.0% |

![SVM vs DistilBERT](results/readme/svm_vs_distilbert.png)

DistilBERT was also trained on extra data (Reddit comments and negation sentences), so its gain
comes from both the model and the data. The training itself is in the notebooks and in `scripts/`.

**DistilBERT is not stored in Git** because it is 256 MB. On a new computer, create it with:

```bash
python scripts/train_distilbert.py
```

Without it, the app uses the SVM, which gives no confidence score. So there is no mixed
detection and no highlighted words.

## 4. What the web interface shows

**Reviews tab**

| Part | What it tells you |
|---|---|
| Overview | How many reviews are positive, negative or mixed, and each emotion |
| In short | A few sentences summing up the results |
| Fix these first | The three topics with the most complaints, with a real quote |
| What changed | The latest period compared with the one before |
| What is behind the complaints | Phrases that come back, such as "battery life". Click to read the reviews |
| Is it getting better? | Negative, mixed and positive reviews over time |
| Which feeling, about what | Topics against emotions |
| What they talk about | Good and bad share of each topic |
| Review list | 10 per page, with filters and CSV download |

**Try a sentence tab:** one text, with its parts, the words that mattered and all six scores.

**The model tab:** how reliable DistilBERT is.

## 5. The CSV file

```text
date,review
2026-11-02,"The delivery was late and I am furious"
2026-11-09,"Your support team was very helpful"
```

- Keep the **header row**. Column names can be anything.
- The **date** column is optional: `2026-11-25` or `25/11/2026`. "What changed" needs two weeks or more.
- Extra columns are ignored. Up to 2,000 reviews are analyzed.
- **English only.** Other languages get wrong answers without a warning.

## 6. The role of each file

### Main files

| File | Role |
|---|---|
| `server.py` | Starts the app and answers its requests (analyze a text, analyze reviews, model information) |
| `requirements.txt` | The Python packages and their versions |
| `test_prediction.py` | Quick check: prints predictions for six sentences |
| `README.md` | This document |
| `.gitignore` | Files Git must not save (environment, DistilBERT, downloads) |

### `web/`: the web interface, seen in the browser

| File | Role |
|---|---|
| `index.html` | The structure: tabs, buttons and empty boxes |
| `app.js` | The behaviour: reads the CSV, calls the server, draws the charts, pages and filters |
| `style.css` | The look: colors, layout, print version |

### `src/`: the Python logic

| File | Role |
|---|---|
| `preprocessing.py` | Cleans the text. The app uses `preprocess_v2` |
| `prediction.py` | Loads the models and predicts. Also handles mixed reviews and important words |
| `topics.py` | Finds topics and complaint phrases. **Add your own words here** |
| `__init__.py` | Tells Python that `src` is a package |

### `notebooks/`: the study, in order

| Notebook | Role |
|---|---|
| `01_data_analysis` | Explores the data |
| `02_preprocessing` | Cleans the text |
| `03_vectorization` | Turns text into numbers (TF-IDF) |
| `04_model_training` | Compares four models and tunes the SVM |
| `05_model_improvement` | Improves the SVM |

The notebooks contain Windows paths (`D:\EMSI\...`). Change them before running on another computer.

### `scripts/`: tools you run by hand

| Script | Role |
|---|---|
| `build_dataset.py` | Creates the bigger training set (original data plus Reddit comments) |
| `negation.py` | Creates sentences like "i am not happy". Used by the training script |
| `train_distilbert.py` | Trains DistilBERT and saves its scores |
| `model_evidence.py` | Computes the proof shown in "The model" tab |
| `make_readme_charts.py` | Draws the pictures in this README |

### Data, models and results

| Folder or file | Content |
|---|---|
| `dataset/` | Original data: 16,000 train, 2,000 validation, 2,000 test |
| `dataset_clean/`, `dataset_processed/`, `dataset_vectorized/` | The data after each notebook step |
| `dataset_augmented/` | Training set made by `build_dataset.py` |
| `dataset_external/` | Downloaded Reddit data (GoEmotions) |
| `data/sample_reviews.csv`, `data/demo_reviews.csv` | **Invented** reviews for trying the app |
| `models/best_model_improved.pkl` | The SVM the app uses |
| `models/distilbert/` | The DistilBERT model |
| `models/best_model.pkl`, `svm_optimized.pkl`, `vectorizer.pkl` | Older models from the notebooks, not used by the app |
| `results/` | Scores and charts from the training |

## 7. Limits

- English only, and no "neutral" answer: "The package arrived on Tuesday" still gets an emotion.
- The model was not trained on customer reviews, and its accuracy on them was never measured.
- Negation is only partly handled: DistilBERT got 7 of 24 new negated sentences right.
- Surprise is the weakest emotion.
- A review that uses words missing from `topics.py` gets no topic.
