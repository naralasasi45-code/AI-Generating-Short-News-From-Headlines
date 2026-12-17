# AI Generating Short News from Headlines (*CAPS-AI NEWS*)

A real-time news aggregation and AI-powered short-news synthesis platform that transforms live breaking headlines across global, national, and regional Telangana sources into verified, concise bullet-point briefs.

## Key Features
- **Real-Time Multi-Source Ingestion (
ews_fetcher.py):** Concurrently aggregates live RSS/XML streams across 6 categories (*Top Stories, Telangana, Science & Tech, Business & Markets, Sports, Entertainment*) using ThreadPoolExecutor.
- **Smart Deduplication & Time-Decay Ranking:** Clusters duplicate cross-publisher headlines using TF-IDF cosine similarity (	hreshold >= 0.45) and ranks stories dynamically by freshness and source coverage.
- **Hybrid AI Summarization (summarizer.py):** Combines INT8-quantized distilBART-CNN (sshleifer/distilbart-cnn-12-6) abstractive generation with TextRank extractive fallback and background RAM pre-warming (< 0.05s cached response).
- **Automated Factual Verification (act_verifier.py):** Uses spaCy (en_core_web_sm) Named Entity Recognition (NER) to prevent model hallucinations, extract key entities/tone, and trigger TextRank fallback on entity mismatches.
- **Interactive Web Portal (pp.py, 	emplates/index.html):** Features Server-Sent Events (/api/stream) live updates, cross-category search (/api/search), Web Speech API audio read-aloud (Listen), persistent localStorage bookmarks (Saved), dynamic category availability, and hotlink-safe /api/img-proxy rendering.

## System Architecture
    [Live RSS Feeds (Global, National & Telangana Sources)]
                            |
                            v
    [Ingestion, TF-IDF Deduplication & Time-Decay Ranking (news_fetcher.py)]
                            |
                            v
    [Full-Article Extraction (trafilatura + BeautifulSoup) & RAM Pre-Warmer (app.py)]
                            |
                            v
    [Hybrid Summarizer: INT8 distilBART-CNN + TextRank Fallback (summarizer.py)]
                            |
                            v
    [Factual Consistency Guardrail & ROUGE-L Evaluator (fact_verifier.py, evaluator.py)]
                            |
                            v
    [CAPS-AI NEWS Interactive Web UI: SSE Live Feed, Audio TTS, Bookmarks (index.html)]

## Local Setup & Installation
1. Clone the repository:
   git clone https://github.com
   cd AI-Generating-Short-News-From-Headlines

2. Create and activate a virtual environment:
   python -m venv venv
   .\venv\Scripts\activate

3. Install dependencies and the spaCy NLP model:
   pip install -r requirements.txt
   python -m spacy download en_core_web_sm

4. Run the application:
   python app.py

5. Open http://127.0.0.1:10000 (or http://127.0.0.1:8080) in your browser.

## Tech Stack
- **Backend:** Python 3, Flask, Gunicorn, ThreadPoolExecutor, Server-Sent Events (SSE)
- **AI / NLP:** PyTorch (Dynamic INT8 Quantization), Hugging Face Transformers (distilBART-CNN), spaCy (en_core_web_sm), scikit-learn (TF-IDF & Cosine Similarity), 	rafilatura, BeautifulSoup4
- **Frontend:** HTML5, CSS3, Vanilla JavaScript, Web Speech API (Text-to-Speech)
