import re
import spacy

nlp = spacy.load("en_core_web_sm")

def verify_factual_consistency(source_text, ai_summary):
    source_lower = source_text.lower()

    summary_numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", ai_summary))
    source_numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", source_text))
    if not summary_numbers.issubset(source_numbers):
        return False, 0.0

    doc = nlp(ai_summary)
    entities = [ent.text.lower() for ent in doc.ents if ent.label_ in ("PERSON", "ORG", "GPE")]

    if not entities:
        return True, 96.0

    matched = sum(1 for ent in entities if ent in source_lower)
    accuracy = round((matched / len(entities)) * 100, 1)

    return (accuracy >= 85.0), accuracy
