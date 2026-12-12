
import streamlit as st
import pandas as pd
import json

from pathlib import Path

from src import dashboard, detection_page, feedback_page
from src.prediction import MODEL_NAME

from src.history import (
    load_history,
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
            "📥 Feedback Analysis",
            "🔍 Emotion Detection",
            "📋 History",
            "📊 Model Performance",
            "ℹ️ About"
        ]
    )

    st.divider()

    if MODEL_NAME == "DistilBERT":
        st.success("DistilBERT Model Active")
    else:
        st.warning(
            "Backup SVM model active. For DistilBERT, start the app with: "
            ".venv/bin/python -m streamlit run app.py"
        )

    st.caption("Academic Project | 2026-2027")


# ======================================
# DASHBOARD
# ======================================

if page == "🏠 Dashboard":

    dashboard.home(
        load_history(), emotions, MODEL_NAME, active_accuracy, active_f1
    )


# ======================================
# FEEDBACK ANALYSIS
# ======================================

elif page == "📥 Feedback Analysis":

    feedback_page.render(emotions)


# ======================================
# EMOTION DETECTION
# ======================================

elif page == "🔍 Emotion Detection":

    detection_page.render(emotions)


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

        counts = history["Emotion"].value_counts()

        dashboard.tiles([
            ("📝", "Analyses", len(history), "in your history"),
            ("🏆", "Most frequent", counts.index[0], f"{counts.iloc[0]} times"),
            ("🎨", "Emotions seen", len(counts), "out of 6")
        ])

        left, right = st.columns(2, gap="large")

        with left:
            st.subheader("Distribution")
            dashboard.emotion_bars(history, emotions)

        with right:
            st.subheader("Over time")
            dashboard.timeline(history, emotions)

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

    dashboard.performance(svm, bert)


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
