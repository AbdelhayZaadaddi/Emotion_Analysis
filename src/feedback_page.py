"""Analyze many customer reviews from a CSV file."""
import html
import io
from pathlib import Path

import pandas as pd
import streamlit as st

from src import dashboard
from src.prediction import analyze_many, find_mixed

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample_reviews.csv"
MAX_ROWS = 2000
GROUPS = {
    "Joy": "Positive", "Love": "Positive",
    "Anger": "Negative", "Sadness": "Negative", "Fear": "Negative",
    "Surprise": "Surprise"
}


def read_csv(source):
    try:
        raw = source.read_bytes() if isinstance(source, Path) else source.getvalue()
        text = raw.decode("utf-8-sig")
        header = text.split("\n", 1)[0]
        # Seuls les séparateurs usuels ; une seule colonne donne la virgule
        separator = max(",;\t", key=header.count)
        return pd.read_csv(io.StringIO(text), sep=separator)
    except (ValueError, UnicodeDecodeError, pd.errors.ParserError) as error:
        st.error(f"This file could not be read as a UTF-8 CSV: {error}")
        return None


def analyze_table(table, column):
    texts = table[column].dropna().astype(str)
    texts = texts[texts.str.strip() != ""].head(MAX_ROWS)

    bar = st.progress(0.0, text="Analyzing...")
    results = []

    for start in range(0, len(texts), 25):
        results += analyze_many(texts.iloc[start:start + 25])
        bar.progress(len(results) / len(texts), text=f"Analyzed {len(results)} of {len(texts)}")

    bar.empty()
    mixed = [find_mixed(text) for text in texts]

    # Un avis mixte est classé par son côté négatif, celui à traiter
    results = [m[1] if m else r for m, r in zip(mixed, results)]

    return pd.DataFrame({
        "Mixed with": [m[0][0] if m else "" for m in mixed],
        "Review": texts.values,
        "Emotion": [emotion or "Unreadable" for emotion, _ in results],
        "Confidence": [confidence for _, confidence in results]
    })


def show_report(results, emotions):
    read = results[results["Emotion"] != "Unreadable"]

    if read.empty:
        st.warning("No readable English text was found.")
        return

    group = read["Emotion"].map(GROUPS).mask(read["Mixed with"] != "", "Mixed")
    unsure = int((read["Confidence"] < 0.6).sum())

    dashboard.tiles([
        ("📝", "Reviews", len(read), f"{len(results) - len(read)} unreadable"),
        ("👍", "Positive", f"{(group == 'Positive').mean():.0%}", "joy and love"),
        ("🌀", "Mixed", f"{(group == 'Mixed').mean():.0%}", "good and bad points"),
        ("👎", "Negative", f"{(group == 'Negative').mean():.0%}", "anger, sadness and fear"),
        ("🤔", "To check by hand", unsure, "confidence under 60%")
    ])

    left, right = st.columns([2, 3], gap="large")

    with left:
        st.subheader("Emotions in your reviews")
        dashboard.emotion_bars(read, emotions)

    with right:
        st.subheader("Read these first")
        negative = read[group.isin(["Negative", "Mixed"])].sort_values("Confidence", ascending=False)

        if negative.empty:
            st.success("No negative or mixed review detected.")
        else:
            rows = ""
            for _, row in negative.head(6).iterrows():
                emoji, color = emotions[row["Emotion"]]
                rows += (
                    f'<div class="feed-row" style="border-color:{color};">'
                    f'<span>{emoji}</span><span>{html.escape(row["Review"][:220])}</span></div>'
                )
            st.markdown(f'<div class="panel">{rows}</div>', unsafe_allow_html=True)

    st.subheader("All reviews")
    chosen = st.multiselect("Filter by emotion", list(emotions))
    shown = read[read["Emotion"].isin(chosen)] if chosen else results

    st.dataframe(
        shown[["Review", "Emotion", "Mixed with", "Confidence"]],
        width="stretch", hide_index=True,
        column_config={"Confidence": st.column_config.ProgressColumn(
            format="percent", min_value=0, max_value=1)}
    )

    # Une cellule commençant par = + - @ serait lue comme une formule par Excel
    export = shown.assign(Review=shown["Review"].str.replace(r"^([=+\-@])", r"'\1", regex=True))

    st.download_button(
        "⬇️ Download these results (CSV)",
        export.to_csv(index=False).encode("utf-8-sig"),
        "feedback_emotions.csv", "text/csv"
    )


def render(emotions):
    st.title("📥 Feedback Analysis")
    st.write(
        "Upload customer reviews and see how people feel. "
        "English only. Uploaded files are not saved."
    )

    upload = st.file_uploader("CSV file with one review per row", type="csv")
    sample = st.toggle("Use the sample reviews (invented)", disabled=upload is not None)

    source = upload or (SAMPLE if sample else None)

    if source is None:
        st.session_state.pop("feedback", None)
        st.info("Upload a file, or switch on the sample reviews.")
        return

    table = read_csv(source)

    if table is None or table.empty:
        return

    # Proposer la colonne qui contient les textes les plus longs
    longest = max(table.columns, key=lambda c: table[c].astype(str).str.len().mean())
    column = st.selectbox(
        "Which column holds the review text?",
        list(table.columns), index=list(table.columns).index(longest)
    )

    if len(table) > MAX_ROWS:
        st.warning(f"Only the first {MAX_ROWS} reviews are analyzed.")

    key = (upload.file_id if upload else "sample", column)

    if st.button("✨ Analyze reviews", type="primary"):
        st.session_state["feedback"] = (key, analyze_table(table, column))

    saved = st.session_state.get("feedback")

    if saved and saved[0] == key:
        show_report(saved[1], emotions)
