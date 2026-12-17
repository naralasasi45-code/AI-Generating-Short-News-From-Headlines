from rouge_score import rouge_scorer

scorer = rouge_scorer.RougeScorer(["rouge1", "rougeL"], use_stemmer=True)

def evaluate_summaries(reference_text, bart_summary, textrank_summary):
    bart_scores = scorer.score(reference_text, bart_summary)
    tr_scores = scorer.score(reference_text, textrank_summary)

    orig_words = max(1, len(reference_text.split()))
    bart_words = len(bart_summary.split())

    return {
        "bart_rouge1": round(bart_scores["rouge1"].fmeasure * 100, 1),
        "bart_rougeL": round(bart_scores["rougeL"].fmeasure * 100, 1),
        "tr_rouge1": round(tr_scores["rouge1"].fmeasure * 100, 1),
        "tr_rougeL": round(tr_scores["rougeL"].fmeasure * 100, 1),
        "compression_pct": round((1 - (bart_words / orig_words)) * 100, 1)
    }
