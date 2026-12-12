"""Dashboard, history statistics and model performance views."""
import html

import altair as alt
import pandas as pd
import streamlit as st

SURFACE, INK, MUTED, GRID = "#172236", "#F1F5F9", "#9FB0C9", "#293850"
SVM_COLOR, BERT_COLOR = "#7965D5", "#2E9E6B"


def style(chart, height):
    return (
        chart.properties(height=height, background=SURFACE,
                         padding={"left": 16, "right": 16, "top": 16, "bottom": 16})
        .configure_view(stroke=None)
        .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor=GRID,
                        domainColor=GRID, tickColor=GRID, labelFontSize=12)
        .configure_legend(labelColor=INK, title=None, orient="top")
    )


def show(chart, height=260):
    st.altair_chart(style(chart, height), width="stretch", theme=None)


def tiles(items):
    """Row of statistic cards: (icon, label, value, note)."""
    cards = "".join(
        f'<div class="tile"><div class="tile-label">{icon} {label}</div>'
        f'<div class="tile-value">{value}</div>'
        f'<div class="tile-note">{note}</div></div>'
        for icon, label, value, note in items
    )
    st.markdown(f'<div class="tiles">{cards}</div>', unsafe_allow_html=True)


def emotion_bars(history, emotions):
    data = (
        history["Emotion"].value_counts()
        .reindex(list(emotions), fill_value=0)
        .rename_axis("Emotion").reset_index(name="Analyses")
    )
    data["Share"] = data["Analyses"] / max(data["Analyses"].sum(), 1)
    base = alt.Chart(data).encode(
        y=alt.Y("Emotion:N", sort="-x", title=None),
        x=alt.X("Analyses:Q", title=None, axis=alt.Axis(tickMinStep=1, format="d")),
        tooltip=["Emotion", "Analyses", alt.Tooltip("Share:Q", format=".0%")],
    )
    color = alt.Color("Emotion:N", legend=None, scale=alt.Scale(
        domain=list(emotions), range=[c for _, c in emotions.values()]))
    show(base.mark_bar(cornerRadiusEnd=4, size=20).encode(color=color)
         + base.mark_text(align="left", dx=6, color=INK).encode(text="Analyses:Q"))


def timeline(history, emotions):
    data = history.assign(Day=pd.to_datetime(history["Date"]).dt.strftime("%d %b %Y"))
    days = list(dict.fromkeys(data.sort_values("Date")["Day"]))[-14:]
    data = data[data["Day"].isin(days)]
    show(alt.Chart(data).mark_bar(size=34, stroke=SURFACE, strokeWidth=2).encode(
        x=alt.X("Day:N", sort=days, title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("count():Q", title="Analyses", axis=alt.Axis(tickMinStep=1, format="d")),
        color=alt.Color("Emotion:N", scale=alt.Scale(
            domain=list(emotions), range=[c for _, c in emotions.values()])),
        tooltip=["Day", "Emotion", alt.Tooltip("count():Q", title="Analyses")],
    ), 240)


def feed(history, emotions):
    rows = ""
    for _, row in history.tail(6).iloc[::-1].iterrows():
        emoji, color = emotions.get(row["Emotion"], ("💬", MUTED))
        rows += (
            f'<div class="feed-row" style="border-color:{color};">'
            f'<span class="feed-emoji">{emoji}</span>'
            f'<span class="feed-text">{html.escape(str(row["Text"]))}</span>'
            f'<span class="feed-date">{html.escape(str(row["Date"])[:16])}</span></div>'
        )
    st.markdown(f'<div class="panel">{rows}</div>', unsafe_allow_html=True)


def home(history, emotions, model, accuracy, f1):
    chips = "".join(
        f'<span class="chip" style="background:{color}26;">{emoji} {name}</span> '
        for name, (emoji, color) in emotions.items()
    )
    st.markdown(
        '<div class="hero"><h1>Understand your customers.</h1>'
        f'<p>Find out how people feel in reviews and feedback written in English.</p>{chips}</div>',
        unsafe_allow_html=True
    )

    if history.empty:
        top, share = "–", "no analyses yet"
    else:
        counts = history["Emotion"].value_counts()
        top = f"{emotions.get(counts.index[0], ('💬',))[0]} {counts.index[0]}"
        share = f"{counts.iloc[0] / len(history):.0%} of analyses"

    tiles([
        ("📝", "Analyses", len(history), "saved on this computer"),
        ("🏆", "Top emotion", top, share),
        ("🎯", "Test accuracy", f"{accuracy:.1%}", model),
        ("⚖️", "Test macro F1", f"{f1:.1%}", "all emotions weigh the same"),
    ])

    if history.empty:
        st.info("No analyses yet. Open Emotion Detection to make the first one.")
        return

    left, right = st.columns([2, 3], gap="large")
    with left:
        st.subheader("Emotion distribution")
        emotion_bars(history, emotions)
    with right:
        st.subheader("Recent analyses")
        feed(history, emotions)

    st.subheader("Activity")
    timeline(history, emotions)


def performance(svm, bert):
    old = svm["Test"]["Improved SVM"]

    if not bert:
        st.info("DistilBERT results not found. Run scripts/train_distilbert.py.")
    else:
        test = bert["test"]
        negation = bert.get("negation", {}).get("accuracy")
        items = [
            ("🎯", "Test accuracy", f"{test['accuracy']:.1%}",
             f"▲ {(test['accuracy'] - old['Accuracy']) * 100:.1f} points vs SVM"),
            ("⚖️", "Test macro F1", f"{test['macro_f1']:.1%}",
             f"▲ {(test['macro_f1'] - old['F1-score']) * 100:.1f} points vs SVM"),
            ("💬", "Unseen Reddit comments", f"{bert['reddit_unseen']['accuracy']:.1%}",
             "accuracy on another writing style"),
        ]
        if negation is not None:
            items.append(("🚫", "New negation sentences", f"{negation:.0%}", "a known weak point"))
        tiles(items)

        st.subheader("DistilBERT vs SVM")
        data = pd.DataFrame([
            {"Set": split, "Model": model, "Accuracy": value}
            for split in ("Validation", "Test")
            for model, value in (
                ("SVM", svm[split].loc["Accuracy", "Improved SVM"]),
                ("DistilBERT", bert[split.lower()]["accuracy"]))
        ])
        base = alt.Chart(data).encode(
            x=alt.X("Set:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
            xOffset=alt.XOffset("Model:N", sort=["SVM", "DistilBERT"]),
            y=alt.Y("Accuracy:Q", title=None, scale=alt.Scale(domain=[0, 1]),
                    axis=alt.Axis(format="%")),
            tooltip=["Set", "Model", alt.Tooltip("Accuracy:Q", format=".1%")],
        )
        color = alt.Color("Model:N", sort=["SVM", "DistilBERT"], scale=alt.Scale(
            domain=["SVM", "DistilBERT"], range=[SVM_COLOR, BERT_COLOR]))
        show(base.mark_bar(cornerRadiusEnd=4).encode(color=color)
             + base.mark_text(dy=-8, color=INK).encode(text=alt.Text("Accuracy:Q", format=".1%")), 280)

        names = list(bert["per_emotion"])
        left, right = st.columns(2, gap="large")

        with left:
            st.subheader("F1 per emotion")
            scores = pd.DataFrame(
                [{"Emotion": n, **bert["per_emotion"][n]} for n in names])
            base = alt.Chart(scores).encode(
                y=alt.Y("Emotion:N", sort="-x", title=None),
                x=alt.X("f1-score:Q", title=None, scale=alt.Scale(domain=[0, 1.1]),
                        axis=alt.Axis(format="%", values=[0, .25, .5, .75, 1])),
                tooltip=["Emotion",
                         alt.Tooltip("precision:Q", format=".1%"),
                         alt.Tooltip("recall:Q", format=".1%"),
                         alt.Tooltip("f1-score:Q", format=".1%")],
            )
            show(base.mark_bar(cornerRadiusEnd=4, size=22, color=BERT_COLOR)
                 + base.mark_text(align="left", dx=6, color=INK)
                 .encode(text=alt.Text("f1-score:Q", format=".0%")), 300)

        with right:
            st.subheader("Where it gets confused")
            matrix = bert["confusion_matrix"]
            cells = pd.DataFrame([
                {"True": names[i], "Predicted": names[j], "Texts": v,
                 "Share": v / max(sum(row), 1)}
                for i, row in enumerate(matrix) for j, v in enumerate(row)
            ])
            base = alt.Chart(cells).encode(
                x=alt.X("Predicted:N", sort=names, axis=alt.Axis(labelAngle=-40)),
                y=alt.Y("True:N", sort=names),
                tooltip=["True", "Predicted", "Texts", alt.Tooltip("Share:Q", format=".1%")],
            )
            show(base.mark_rect(stroke=SURFACE, strokeWidth=2).encode(
                color=alt.Color("Share:Q", legend=None,
                                scale=alt.Scale(range=["#1E2C45", "#8FE3BB"])))
                 + base.mark_text(fontSize=12).encode(
                     text="Texts:Q",
                     color=alt.condition("datum.Share > 0.5", alt.value("#0B1120"),
                                         alt.value(INK))), 300)

    with st.expander("SVM history: what changed between the two versions"):
        for split, table in svm.items():
            st.markdown(f"**{split}**")
            st.dataframe(table.style.format("{:.2%}"), width="stretch")
        st.caption("The improved SVM scores higher on validation, "
                   "but the gain does not carry over to the test set.")
