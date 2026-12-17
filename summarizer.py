import re
import threading
import torch
import torch.nn as nn
import networkx as nx
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
from preprocessor import segment_sentences, clean_text_for_extractive

MODEL_LOCK = threading.Lock()
MODEL_NAME = "sshleifer/distilbart-cnn-12-6"

tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
model = AutoModelForSeq2SeqLM.from_pretrained(MODEL_NAME)

def _focus_on_headline(headline, article_text):
    sentences = segment_sentences(article_text)
    if len(sentences) <= 4:
        return article_text

    head_words = set(re.findall(r"\b[a-zA-Z]{3,}\b", headline.lower()))
    scored = []
    for idx, sent in enumerate(sentences):
        sent_words = set(re.findall(r"\b[a-zA-Z]{3,}\b", sent.lower()))
        overlap = len(head_words.intersection(sent_words))
        score = overlap * 2 + (4 - idx if idx < 4 else 0)
        scored.append((score, idx, sent))

    top_sents = sorted(scored, key=lambda x: x[0], reverse=True)[:7]
    ordered = [s for _, _, s in sorted(top_sents, key=lambda x: x[1])]
    return " ".join(ordered)

def format_as_bullet_points(text, max_points=4):
    sentences = [s.strip() for s in segment_sentences(text) if len(s.strip()) > 18]
    if not sentences:
        return [text.strip()]
    return sentences[:max_points]

def generate_bart_summary(headline, article_text):
    focused_text = _focus_on_headline(headline, article_text)
    input_text = f"{headline}. {focused_text}".strip()
    with MODEL_LOCK:
        inputs = tokenizer(
            [input_text],
            max_length=115,
            truncation=True,
            return_tensors="pt"
        )
        with torch.no_grad():
            summary_ids = model.generate(
                inputs["input_ids"],
                num_beams=1,
                max_length=115,
                min_length=60,
                no_repeat_ngram_size=3
            )
    return tokenizer.decode(summary_ids[0], skip_special_tokens=True).strip()

def generate_textrank_summary(text, top_n=4):
    sentences = segment_sentences(text)
    if len(sentences) <= top_n:
        return " ".join(sentences)

    cleaned_sentences = [clean_text_for_extractive(s) for s in sentences]
    vectorizer = TfidfVectorizer()
    tfidf_matrix = vectorizer.fit_transform(cleaned_sentences)
    sim_matrix = cosine_similarity(tfidf_matrix)

    nx_graph = nx.from_numpy_array(sim_matrix)
    scores = nx.pagerank(nx_graph)
    ranked = sorted(((scores[i], i, s) for i, s in enumerate(sentences)), reverse=True)[:top_n]
    ordered = [s for _, _, s in sorted(ranked, key=lambda x: x[1])]
    return " ".join(ordered)


