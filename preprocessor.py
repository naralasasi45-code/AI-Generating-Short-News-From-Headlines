import re
import nltk
import spacy
from nltk.tokenize import sent_tokenize

nltk.download("punkt", quiet=True)
nltk.download("punkt_tab", quiet=True)

nlp = spacy.load("en_core_web_sm", disable=["ner", "parser"])

def segment_sentences(text):
    text = re.sub(r"\[\+\d+\schars\]", "", text).strip()
    return sent_tokenize(text)

def clean_text_for_extractive(text):
    doc = nlp(text.lower())
    tokens = [
        token.lemma_ for token in doc
        if not token.is_stop and not token.is_punct and not token.is_space
    ]
    return " ".join(tokens)
