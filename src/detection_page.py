import html

import streamlit as st

from src.history import save_analysis
from src.prediction import (analyze, explain_mixed, find_mixed, preprocess_v2, split_parts,
                            word_influence)


EXAMPLES = {
    "😊 Happy customer": "The delivery was fast and I am so happy with the quality!",
    "🌀 Mixed review": "I love the design. But I am worried the battery will not last.",
    "🚫 Negation": "I am not happy with the support at all.",
    "😡 Complaint": "I want my money back, this is completely unacceptable."
}


def set_example(text):
    st.session_state["text"] = text


def card(content, color="#34445C", extra=""):
    st.markdown(
        f'<div class="panel" style="border-color:{color};{extra}">{content}</div>',
        unsafe_allow_html=True
    )


def show_result(emotion, confidence, emotions):

    emoji, color = emotions[emotion]
    details = ""

    if confidence:
        second, value = sorted(confidence.items(), key=lambda x: -x[1])[1]
        details = f'<div class="result-sub">{confidence[emotion]:.0%} confidence</div>'

        if value >= 0.2:
            details += (
                f'<div class="chip">also {emotions[second][0]} '
                f'{second} {value:.0%}</div>'
            )

    card(
        f'<div class="result-emoji">{emoji}</div>'
        f'<div class="result-name" style="color:{color};">{emotion}</div>'
        f'{details}',
        color,
        f"text-align:center;background:linear-gradient(160deg,{color}26,#172236 70%);"
    )


def show_mixed(mixed, emotions):

    (good, _), (bad, _) = mixed

    card(
        f'<div class="result-emoji">{emotions[good][0]} {emotions[bad][0]}</div>'
        f'<div class="result-name">Mixed</div>'
        f'<div class="result-sub">'
        f'<span style="color:{emotions[good][1]};">{good}</span> and '
        f'<span style="color:{emotions[bad][1]};">{bad}</span></div>',
        emotions[bad][1],
        "text-align:center;"
    )


def show_bars(confidence, emotions):

    rows = ""

    for name, value in sorted(confidence.items(), key=lambda x: -x[1]):
        emoji, color = emotions[name]
        rows += (
            f'<div class="bar-row"><span class="bar-label">{emoji} {name}</span>'
            f'<span class="bar-track"><span class="bar-fill" '
            f'style="width:{value:.1%};background:{color};"></span></span>'
            f'<span class="bar-value">{value:.0%}</span></div>'
        )

    card(rows)


def show_words(influence, emotions):

    spans = []

    for word, strength, emotion in influence:
        style = ""

        if strength > 0.15:
            alpha = int(40 + 160 * min(strength, 1))
            style = f' style="background:{emotions[emotion][1]}{alpha:02x};"'

        spans.append(f'<span class="word"{style}>{html.escape(word)}</span>')

    card(" ".join(spans), extra="line-height:2.4;font-size:17px;")


def show_sentences(sentences, emotions):

    for sentence in sentences:
        emotion, confidence = analyze(sentence)
        emoji, color = emotions[emotion]
        score = f" · {confidence[emotion]:.0%}" if confidence else ""

        card(
            f'<span style="color:{color};font-weight:700;">{emoji} {emotion}{score}</span>'
            f'<div>{html.escape(sentence)}</div>',
            color,
            "border-width:0 0 0 4px;padding:12px 18px;"
        )


def render(emotions):

    st.title("🔍 Emotion Detection")
    st.write("Write in English, or try an example.")

    for column, (label, example) in zip(st.columns(len(EXAMPLES)), EXAMPLES.items()):
        column.button(label, on_click=set_example, args=(example,), width="stretch")

    left, right = st.columns([3, 2], gap="large")

    with left:
        text = st.text_area(
            "Your text",
            key="text",
            placeholder="How are you feeling?",
            height=190
        )
        save = st.checkbox("Save this analysis to history", value=True)
        clicked = st.button("✨ Analyze Emotion", type="primary", width="stretch")

    if not clicked:
        with right:
            card(
                '<div class="result-emoji">💬</div>'
                '<div class="result-sub">Your result will appear here</div>',
                extra="text-align:center;"
            )
        return

    with st.spinner("Analyzing your text..."):
        emotion, confidence = analyze(text)

    if emotion not in emotions:
        right.warning(emotion)
        return

    mixed = find_mixed(text)

    # Un texte mixte est classé par son côté négatif, celui à traiter
    if save:
        save_analysis(text, mixed[1][0] if mixed else emotion)

    with right:
        if mixed:
            show_mixed(mixed, emotions)
        else:
            show_result(emotion, confidence, emotions)

    if mixed:
        st.info(
            "This text says both something positive and something negative. "
            "Each part is read separately. The bars show the average of the parts."
        )
    elif confidence and confidence[emotion] < 0.6:
        st.info("The model is not sure. This text may mix several emotions.")

    if mixed:
        influence, confidence = explain_mixed(text)
        label = f"{mixed[0][0]} and {mixed[1][0]}"
    else:
        found = word_influence(text, emotion)
        influence = found and [(w, s, emotion) for w, s in found]
        label = emotion

    if confidence:
        bars, words = st.columns(2, gap="large")

        with bars:
            st.subheader("All emotions")
            show_bars(confidence, emotions)

        with words:
            st.subheader("Words that mattered")
            if influence:
                show_words(influence, emotions)
                st.caption(
                    f"Highlighted words push the answer towards {label}. "
                    "This is an estimate."
                )
            else:
                st.caption("Shown for texts of 2 to 60 words.")

    sentences = split_parts(text)

    if len(sentences) > 1:
        st.subheader("Part by part")
        show_sentences(sentences, emotions)

    with st.expander("Preprocessed text"):
        st.write(preprocess_v2(text))
