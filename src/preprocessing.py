
import re
import nltk

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
from nltk.stem import WordNetLemmatizer
from nltk.corpus import wordnet


lemmatizer = WordNetLemmatizer()

# Liste des stop words
stop_words = set(ENGLISH_STOP_WORDS)

# Conservation des négations
stop_words = stop_words - {
    "not", "no", "never", "nor",
    "didnt", "dont", "doesnt",
    "cant", "couldnt", "wont"
}


# 1. Nettoyage du texte
def clean_text(text):

    text = text.lower()

    text = re.sub(r"http\S+|www\S+", "", text)

    text = re.sub(r"[^a-z\s']", " ", text)

    text = re.sub(r"\s+", " ", text).strip()

    return text


# 2. Suppression des stop words
def remove_stopwords(tokens):

    return [
        word for word in tokens
        if word not in stop_words
    ]


# 3. Identification grammaticale
def get_wordnet_pos(tag):

    if tag.startswith("J"):
        return wordnet.ADJ
    elif tag.startswith("V"):
        return wordnet.VERB
    elif tag.startswith("R"):
        return wordnet.ADV
    else:
        return wordnet.NOUN


# 4. Lemmatisation
def lemmatize_tokens(tokens):

    tagged_words = nltk.pos_tag(tokens)

    return [
        lemmatizer.lemmatize(word, get_wordnet_pos(tag))
        for word, tag in tagged_words
    ]


# 5. Fonction globale de prétraitement
def preprocess_text(text):

    text = clean_text(text)

    tokens = text.split()

    tokens = remove_stopwords(tokens)

    tokens = lemmatize_tokens(tokens)

    return " ".join(tokens)

# Prétraitement du modèle amélioré V2
def preprocess_v2(text):

    # Les données d'entraînement écrivent "dont" et "im" sans apostrophe
    text = re.sub(r"['’]", "", text)

    return clean_text(text)