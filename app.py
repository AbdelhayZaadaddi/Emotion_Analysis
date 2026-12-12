
import streamlit as st
import pandas as pd
import json

from pathlib import Path

from src.preprocessing import preprocess_v2
from src.prediction import analyze, MODEL_NAME

from src.history import (
    load_history,
    save_analysis,
    clear_history
)


# ======================================
# CONFIGURATION
# ======================================

st.set_page_config(
    page_title="EmotionAI",
    page_icon="🧠",
    layout="wide"
)

BASE_DIR = Path(__file__).resolve().parent


# Chargement du CSS
css_path = BASE_DIR / "assets" / "style.css"

with open(css_path, encoding="utf-8") as f:

    st.markdown(
        f"<style>{f.read()}</style>",
        unsafe_allow_html=True
    )


# ======================================
# INFORMATIONS SUR LES EMOTIONS
# ======================================

emotions = {
    "Joy": ("😊", "#EAB308"),
    "Sadness": ("😢", "#3B82F6"),
    "Love": ("❤️", "#EC4899"),
    "Anger": ("😡", "#EF4444"),
    "Fear": ("😨", "#8B5CF6"),
    "Surprise": ("😲", "#F97316")
}


# ======================================
# RESULTATS DES MODELES
# ======================================

METRICS = ["Accuracy", "Precision", "Recall", "F1-score"]

IMPROVEMENT_DIR = BASE_DIR / "results" / "improvement"


def svm_results():

    validation = pd.read_csv(
        IMPROVEMENT_DIR / "improved_models_comparison.csv"
    ).set_index("Version")

    test = pd.read_csv(
        IMPROVEMENT_DIR / "final_comparison.csv"
    ).set_index("Model")

    return {
        "Validation": pd.DataFrame({
            "Previous SVM": validation.loc["V1 - Preprocessing complet", METRICS],
            "Improved SVM": validation.loc["V2 - TF-IDF optimisé", METRICS]
        }).astype(float),
        "Test": pd.DataFrame({
            "Previous SVM": test.loc["Ancien SVM", METRICS],
            "Improved SVM": test.loc["SVM amélioré", METRICS]
        }).astype(float)
    }


def bert_results():

    path = IMPROVEMENT_DIR / "distilbert_results.json"

    if not path.exists():
        return None

    return json.loads(path.read_text(encoding="utf-8"))


svm = svm_results()

bert = bert_results()

if MODEL_NAME == "DistilBERT" and bert:

    active_accuracy = bert["test"]["accuracy"]
    active_f1 = bert["test"]["macro_f1"]

else:

    active_accuracy = svm["Test"].loc["Accuracy", "Improved SVM"]
    active_f1 = svm["Test"].loc["F1-score", "Improved SVM"]


# ======================================
# NAVIGATION
# ======================================

with st.sidebar:

    st.title("🧠 EmotionAI")

    st.caption("Intelligent Emotion Analysis")

    st.divider()

    page = st.radio(
        "NAVIGATION",
        [
            "🏠 Dashboard",
            "🔍 Emotion Detection",
            "📋 History",
            "📊 Model Performance",
            "ℹ️ About"
        ]
    )

    st.divider()

    st.success(f"{MODEL_NAME} Model Active")

    st.caption("Academic Project | 2026-2027")


# ======================================
# DASHBOARD
# ======================================

if page == "🏠 Dashboard":

    history = load_history()

    st.markdown("""
    <div class="hero">
        <h1>Understand human emotions.</h1>
        <p>
            Discover the emotions behind your words
            using Artificial Intelligence,
            Natural Language Processing and Machine Learning.
        </p>
    </div>
    """, unsafe_allow_html=True)

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Analyses", len(history))
    col2.metric("Emotion Classes", "6")
    col3.metric("Test Accuracy", f"{active_accuracy:.1%}")
    col4.metric("Test F1-score", f"{active_f1:.1%}")

    st.divider()

    st.subheader("Supported Emotions")

    cols = st.columns(3)

    for i, (emotion, info) in enumerate(emotions.items()):

        emoji, color = info

        with cols[i % 3]:

            st.markdown(
                f"""
                <div class="emotion-card">
                    <div style="font-size:40px;">
                        {emoji}
                    </div>
                    <h3 style="color:{color};">
                        {emotion}
                    </h3>
                </div>
                """,
                unsafe_allow_html=True
            )

    st.divider()

    st.subheader("Emotion Distribution")

    if not history.empty:

        distribution = (
            history["Emotion"]
            .value_counts()
            .reindex(emotions.keys(), fill_value=0)
        )

        st.bar_chart(distribution)

        st.subheader("Recent Analyses")

        st.dataframe(
            history.tail(5).iloc[::-1],
            hide_index=True,
            width="stretch"
        )

    else:

        st.info("No analyses recorded yet.")


# ======================================
# EMOTION DETECTION
# ======================================

elif page == "🔍 Emotion Detection":

    st.title("🔍 Emotion Detection")

    st.write(
        "Enter an English text to discover "
        "its dominant emotion."
    )

    text = st.text_area(
        "Your text",
        placeholder="Write something here...",
        height=200
    )

    col1, col2 = st.columns(2)

    col1.caption(f"Words: {len(text.split())}")
    col2.caption(f"Characters: {len(text)}")

    save_to_history = st.checkbox(
        "Save this analysis to history",
        value=True
    )

    st.caption(
        "Saved texts are stored locally in a CSV file."
    )

    if st.button(
        "✨ Analyze Emotion",
        width="stretch"
    ):

        if not text.strip():

            st.warning("Please enter a text.")

        else:

            with st.spinner("Analyzing your text..."):

                emotion, confidence = analyze(text)

                if emotion in emotions:

                    emoji, color = emotions[emotion]

                    if save_to_history:
                        save_analysis(text, emotion)

                    st.markdown(
                        f"""
                        <div class="result-card"
                             style="border:2px solid {color};">

                            <div class="result-emoji">
                                {emoji}
                            </div>

                            <p>Detected Emotion</p>

                            <div class="result-name"
                                 style="color:{color};">
                                {emotion}
                            </div>

                        </div>
                        """,
                        unsafe_allow_html=True
                    )

                    if confidence:

                        if confidence[emotion] < 0.6:
                            st.info(
                                "The model is not sure. This text may be "
                                "ambiguous or mix several emotions."
                            )

                        st.subheader("Confidence per emotion")

                        for name, value in sorted(
                            confidence.items(),
                            key=lambda item: item[1],
                            reverse=True
                        ):

                            st.progress(value, text=f"{name}: {value:.1%}")

                    if save_to_history:
                        st.success("Analysis saved successfully.")

                    with st.expander("Preprocessed Text"):

                        st.write(preprocess_v2(text))

                else:

                    st.warning(emotion)


# ======================================
# HISTORY
# ======================================

elif page == "📋 History":

    st.title("📋 Analysis History")

    st.write(
        "Explore your previous emotion analyses."
    )

    history = load_history()

    if history.empty:

        st.info("No analyses available.")

    else:

        col1, col2, col3 = st.columns(3)

        col1.metric("Total Analyses", len(history))

        dominant = history["Emotion"].mode()[0]

        col2.metric("Most Frequent Emotion", dominant)

        col3.metric(
            "Detected Classes",
            history["Emotion"].nunique()
        )

        st.divider()

        # Filtres
        col1, col2 = st.columns(2)

        with col1:

            selected_emotion = st.selectbox(
                "Filter by emotion",
                ["All"] + list(emotions.keys())
            )

        with col2:

            search = st.text_input(
                "Search in texts",
                placeholder="Enter a keyword..."
            )

        filtered = history.copy()

        if selected_emotion != "All":

            filtered = filtered[
                filtered["Emotion"] == selected_emotion
            ]

        if search.strip():

            filtered = filtered[
                filtered["Text"].str.contains(
                    search,
                    case=False,
                    na=False,
                    regex=False
                )
            ]

        st.caption(
            f"{len(filtered)} analysis(es) found"
        )

        st.dataframe(
            filtered.iloc[::-1],
            width="stretch",
            hide_index=True
        )

        st.divider()

        st.subheader("Emotion Statistics")

        distribution = (
            history["Emotion"]
            .value_counts()
            .reindex(emotions.keys(), fill_value=0)
        )

        st.bar_chart(distribution)

        st.divider()

        # Export CSV
        st.download_button(
            label="⬇️ Export filtered history (CSV)",
            data=filtered.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name="emotion_history.csv",
            mime="text/csv"
        )

        # Suppression avec confirmation
        with st.expander("Delete History"):

            confirm = st.checkbox(
                "I confirm the deletion of all analyses."
            )

            if st.button(
                "🗑️ Clear History",
                disabled=not confirm
            ):

                clear_history()

                st.rerun()


# ======================================
# MODEL PERFORMANCE
# ======================================

elif page == "📊 Model Performance":

    st.title("📊 Model Performance")

    if bert:

        st.subheader("DistilBERT compared with the SVM")

        comparison = pd.DataFrame({
            "Improved SVM": [
                svm[split].loc["Accuracy", "Improved SVM"]
                for split in ("Validation", "Test")
            ],
            "DistilBERT": [
                bert["validation"]["accuracy"],
                bert["test"]["accuracy"]
            ]
        }, index=["Validation", "Test"])

        st.bar_chart(comparison, stack=False)

        st.dataframe(comparison.style.format("{:.1%}"))

        st.caption("Accuracy. DistilBERT was also trained on extra Reddit comments.")

        st.subheader("DistilBERT per emotion (test set)")

        st.dataframe(
            pd.DataFrame(bert["per_emotion"]).T.style.format("{:.1%}")
        )

        st.subheader("DistilBERT confusion matrix (test set)")

        st.caption("Rows are the true emotion, columns are the prediction.")

        names = list(bert["per_emotion"])

        st.dataframe(
            pd.DataFrame(bert["confusion_matrix"], index=names, columns=names)
        )

        st.divider()

    st.subheader("SVM improvement")

    for split, table in svm.items():

        st.markdown(f"**{split} results** (precision, recall and F1 are macro-averaged)")

        st.bar_chart(table, stack=False)

        st.dataframe(table.style.format("{:.2%}"))

    st.caption(
        "The improved SVM scores higher on validation, "
        "but the gain does not carry over to the test set."
    )

    st.divider()

    # Graphiques générés dans les notebooks
    charts = {
        "Preprocessing Comparison":
            "preprocessing_comparison.png",

        "TF-IDF Optimization":
            "tfidf_optimization.png",

        "Improved Models Comparison":
            "improved_models_comparison.png",

        "Test Set Comparison":
            "final_comparison.png"
    }

    for title, filename in charts.items():

        path = (
            BASE_DIR
            / "results"
            / "improvement"
            / filename
        )

        if path.exists():

            st.subheader(title)

            st.image(str(path))

    st.info(
        "The model can make mistakes, especially "
        "on long or emotionally ambiguous texts."
    )


# ======================================
# ABOUT
# ======================================

elif page == "ℹ️ About":

    st.title("ℹ️ About EmotionAI")

    st.markdown("""
    <div class="hero">
        <h1>EmotionAI</h1>
        <p>
            An intelligent emotion classification system
            based on Natural Language Processing
            and Machine Learning.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.subheader("Project Objective")

    st.write(
        "Detect and classify emotions expressed "
        "in English texts."
    )

    st.subheader("Technologies")

    st.markdown("""
    - Python
    - Pandas and NumPy
    - Scikit-learn
    - Natural Language Processing
    - TF-IDF
    - Support Vector Machine
    - DistilBERT (PyTorch and Transformers)
    - Streamlit
    - CSS
    """)

    st.subheader("Dataset")

    st.write(
        "Hugging Face Emotion Dataset — "
        "20,000 original texts and 6 emotion classes. "
        "DistilBERT also uses 3,000 Reddit comments from GoEmotions."
    )

    st.subheader("Selected Model")

    st.success(
        "DistilBERT (fine-tuned)" if MODEL_NAME == "DistilBERT"
        else "SVM V2 — Optimized TF-IDF"
    )

    st.subheader("Application Features")

    st.markdown("""
    - Automatic emotion detection
    - Text preprocessing
    - Persistent analysis history
    - Emotion statistics
    - Search and filtering
    - CSV export
    - Model performance dashboard
    """)


# ======================================
# FOOTER
# ======================================

st.divider()

st.markdown("""
<div class="footer">
    EmotionAI © 2026 |
    Machine Learning & NLP |
    Academic Project
</div>
""", unsafe_allow_html=True)
