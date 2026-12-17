import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["OMP_NUM_THREADS"] = "4"

import re
import time
import json
import threading
import requests
import spacy
from datetime import datetime, timezone, timedelta
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, render_template, request, jsonify, Response
from news_fetcher import fetch_fast_live_news, LIVE_RSS_FEEDS, TELANGANA_KEYWORDS
from summarizer import generate_bart_summary, generate_textrank_summary, format_as_bullet_points
from fact_verifier import verify_factual_consistency
from evaluator import evaluate_summaries

app = Flask(__name__)
IST = timezone(timedelta(hours=5, minutes=30))

HEADLINES_CACHE = {}
ARTICLES_BY_ID = {}
SUMMARIES_CACHE = {}

try:
    _NLP_UI = spacy.load("en_core_web_sm")
except Exception:
    _NLP_UI = None

BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
}

def _extract_rich_article(url, headline, fallback_text, default_img):
    best_img = default_img
    collected_chunks = []
    if fallback_text and fallback_text.lower() != headline.lower() and len(fallback_text.split()) >= 15:
        collected_chunks.append(fallback_text)

    target_url = url
    if "google.com" in target_url:
        try:
            from googlenewsdecoder import new_decoderv1
            dec = new_decoderv1(target_url, interval=0.1)
            if dec.get("status") and dec.get("decoded_url"):
                target_url = dec["decoded_url"]
        except Exception:
            pass

    if "google.com" not in target_url and "bing.com" not in target_url:
        try:
            r = requests.get(target_url, headers=BROWSER_HEADERS, timeout=2.5, allow_redirects=True)
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, "html.parser")
                og = soup.find("meta", property="og:image")
                if og and str(og.get("content", "")).startswith("http"):
                    best_img = str(og.get("content", ""))

                import trafilatura
                extracted = trafilatura.extract(r.text, include_comments=False, include_tables=False)
                if extracted and len(extracted.split()) >= 40:
                    collected_chunks.append(extracted)
                else:
                    container = soup.find("article") or soup
                    for p in container.find_all("p")[:12]:
                        txt = re.sub(r"\s+", " ", p.get_text(" ", strip=True))
                        if len(txt.split()) >= 8 and not any(b in txt.lower() for b in ["subscribe", "subscription", "premium stories", "unlock these", "copyright", "read also", "follow us", "cookie", "sign in"]):
                            collected_chunks.append(txt)
        except Exception:
            pass

    merged = " ".join(dict.fromkeys(collected_chunks)).strip()
    return (merged[:2200] if len(merged.split()) >= 35 else f"{headline}. {merged}".strip()), best_img
def _extract_nlp_insights(text, orig_words, brief_words):
    entities = []
    if _NLP_UI:
        doc = _NLP_UI(text[:1200])
        seen = set()
        for ent in doc.ents:
            if ent.label_ in ("PERSON", "ORG", "GPE", "LOC") and len(ent.text.strip()) > 2:
                clean_e = ent.text.strip()
                if clean_e.lower() not in seen:
                    seen.add(clean_e.lower())
                    if clean_e.lower() not in ("premium stories", "subscription", "editorials", "opinions", "subscribe"): entities.append(clean_e)
                if len(entities) >= 4:
                    break
    pos_words = {"growth", "surge", "win", "launch", "boost", "record", "success", "approve", "rise", "gain", "innovation", "breakthrough"}
    neg_words = {"crash", "crisis", "fall", "drop", "warn", "attack", "delay", "loss", "threat", "risk", "ban", "strike", "accident"}
    tokens = set(re.findall(r"[a-z]+", text.lower()))
    p_cnt = len(tokens & pos_words)
    n_cnt = len(tokens & neg_words)
    tone = "Positive" if p_cnt > n_cnt else ("Critical / Alert" if n_cnt > p_cnt else "Informative")
    brief_sec = max(8, int((brief_words / 200.0) * 60))
    orig_sec = max(int((orig_words / 200.0) * 60), brief_sec + 22)
    return entities, tone, f"{orig_sec}s article -> {brief_sec}s brief"
def _build_summary_for_article(art):
    art_id = art["id"]
    if art_id in SUMMARIES_CACHE:
        return SUMMARIES_CACHE[art_id]

    t0 = time.time()
    valid_text, hd_img = _extract_rich_article(art["url"], art["title"], art["raw_text"], art["image_url"])

    valid_text = re.split(r"Account subscription benefits|Unlock these with Subscription|Premium Stories, Editorials", valid_text, flags=re.IGNORECASE)[0].strip()
    if len(valid_text.split()) < 45:
        bart_sum = f"{art['title']}. Click 'Full Article Reference' below to read the complete report on {art['source']}."
    else:
        bart_sum = generate_bart_summary(art["title"], valid_text)
    is_genuine, fact_score = verify_factual_consistency(valid_text, bart_sum)

    tr_sum = None
    if not is_genuine or bart_sum.strip().lower() == art["title"].strip().lower() or len(bart_sum.split()) < 45:
        tr_sum = generate_textrank_summary(valid_text, top_n=4)
        final_text = tr_sum
        fact_score = 100.0
    else:
        final_text = bart_sum

    promo_noise = ("subscription", "premium stories", "unlock these", "subscribe", "sign in", "editorials, opinions", "e-paper")
    bullet_points = [
        b for b in format_as_bullet_points(final_text, max_points=4)
        if b.strip().lower() != art["title"].strip().lower() and not any(p in b.lower() for p in promo_noise)
    ]
    if not bullet_points:
        bullet_points = format_as_bullet_points(final_text, max_points=4)

    word_count = len(" ".join(bullet_points).split())
    metrics = evaluate_summaries(valid_text, " ".join(bullet_points), tr_sum or final_text)
    ents, tone, t_saved = _extract_nlp_insights(valid_text, len(valid_text.split()), word_count)

    elapsed = round(time.time() - t0, 2)
    orig_words = len(valid_text.split())
    comp_pct = round((1 - (word_count / max(orig_words, 1))) * 100, 1)
    print(f"[CAPS-AI METRICS] '{art['title'][:48]}...' | {orig_words}w->{word_count}w ({comp_pct}%) | NER:{fact_score}% | {elapsed}s")

    payload = {
        "points": bullet_points,
        "word_count": word_count,
        "fact_score": fact_score,
        "hd_image": hd_img,
        "published_at": art["published_at"],
        "generated_at": datetime.now(IST).strftime("%d %b %Y, %I:%M:%S %p IST"),
        "entities": ents,
        "tone": tone,
        "time_saved": t_saved,
        "source": art["source"],
        "url": art["url"],
        "metrics": metrics
    }
    bullet_points = [
        re.split(r"Account subscription benefits|Unlock these with Subscription|Premium Stories", b, flags=re.IGNORECASE)[0].strip()
        for b in bullet_points
    ]
    bullet_points = [b for b in bullet_points if len(b.split()) >= 4]
    payload["points"] = bullet_points
    SUMMARIES_CACHE[art_id] = payload
    return payload

def refresh_category_headlines(category):
    items = fetch_fast_live_news(category=category, limit=16)
    if items:
        for art in items:
            art_id = f"{category}_{abs(hash(art['url']))}"
            art["id"] = art_id
            ARTICLES_BY_ID[art_id] = art
        HEADLINES_CACHE[category] = items
        if category != "local":
            tg_matches = [a for a in items if any(tk in (a["title"] + " " + a.get("raw_text", "")).lower() for tk in TELANGANA_KEYWORDS)]
            if tg_matches:
                ex_loc = HEADLINES_CACHE.get("local", [])
                seen_t = {x["title"] for x in ex_loc}
                merged = [x for x in tg_matches if x["title"] not in seen_t] + ex_loc
                merged.sort(key=lambda x: x["published_ts"], reverse=True)
                HEADLINES_CACHE["local"] = merged[:16]
    return HEADLINES_CACHE.get(category, [])

def _prewarm_top_summaries():
    time.sleep(1.0)
    for cat_key in list(LIVE_RSS_FEEDS.keys()):
        for art in HEADLINES_CACHE.get(cat_key, [])[:8]:
            try:
                _build_summary_for_article(art)
            except Exception:
                pass

def background_feed_updater():
    while True:
        time.sleep(10)
        try:
            with ThreadPoolExecutor(max_workers=6) as ex:
                list(ex.map(refresh_category_headlines, LIVE_RSS_FEEDS.keys()))
            for cat_key in list(LIVE_RSS_FEEDS.keys()):
                for art in HEADLINES_CACHE.get(cat_key, [])[:4]:
                    if art["id"] not in SUMMARIES_CACHE:
                        _build_summary_for_article(art)
        except Exception:
            pass

print("[Startup] Pre-loading CAPS-AI NEWS feeds into RAM...")
with ThreadPoolExecutor(max_workers=6) as ex:
    list(ex.map(refresh_category_headlines, LIVE_RSS_FEEDS.keys()))
threading.Thread(target=background_feed_updater, daemon=True).start()
threading.Thread(target=_prewarm_top_summaries, daemon=True).start()

@app.route("/")
def index():
    category = request.args.get("category", "top").lower()
    if category not in LIVE_RSS_FEEDS:
        category = "top"
    return render_template("index.html", categories=list(LIVE_RSS_FEEDS.keys()), selected_category=category)

@app.route("/api/stream")
def api_stream():
    category = request.args.get("category", "top").lower()
    def event_stream():
        last_top_id = None
        while True:
            items = HEADLINES_CACHE.get(category, [])
            if items:
                top_id = items[0]["id"]
                if top_id != last_top_id:
                    last_top_id = top_id
                    payload = [
                        {
                            "id": a["id"],
                            "title": a["title"],
                            "source": a["source"],
                            "image_url": a["image_url"],
                            "published_ts": a["published_ts"],
                            "is_breaking": a.get("is_breaking", False),
                            "source_count": int(a.get("source_count", 1)),
                            "published_at": a["published_at"],
                            "url": a["url"]
                        }
                        for a in items[:6]
                    ]
                    yield f"data: {json.dumps(payload)}\n\n"
            time.sleep(4)
    return Response(event_stream(), mimetype="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

@app.route("/api/img-proxy")
def api_img_proxy():
    img_url = request.args.get("url", "")
    if not img_url.startswith("http"):
        return "", 404
    try:
        r = requests.get(img_url, headers=BROWSER_HEADERS, timeout=4.0)
        if r.status_code == 200 and r.content:
            ctype = r.headers.get("Content-Type", "image/jpeg")
            return Response(r.content, mimetype=ctype, headers={"Cache-Control": "public, max-age=3600"})
    except Exception:
        pass
    return "", 404

@app.route("/api/headlines")
def api_headlines():
    category = request.args.get("category", "top").lower()
    items = HEADLINES_CACHE.get(category) or refresh_category_headlines(category)
    headlines_only = [
        {
            "id": a["id"],
            "title": a["title"],
            "source": a["source"],
            "image_url": a["image_url"],
            "published_ts": a["published_ts"],
            "is_breaking": a.get("is_breaking", False),
            "source_count": int(a.get("source_count", 1)),
            "published_at": a["published_at"],
            "url": a["url"]
        }
        for a in items
    ]
    return jsonify({"status": "ok", "headlines": headlines_only})

@app.route("/api/search")
def api_search():
    q = (request.args.get("q") or "").strip().lower()
    if not q:
        return jsonify({"status": "ok", "headlines": list()})
    seen_urls = set()
    matches = list()
    for cat_key in LIVE_RSS_FEEDS.keys():
        items = HEADLINES_CACHE.get(cat_key) or refresh_category_headlines(cat_key)
        for a in items:
            if a["url"] not in seen_urls and (q in a["title"].lower() or q in a.get("raw_text", "").lower()):
                seen_urls.add(a["url"])
                matches.append({
                    "id": a["id"],
                    "title": a["title"],
                    "source": a["source"],
                    "image_url": a["image_url"],
                    "published_ts": a["published_ts"],
                    "is_breaking": a.get("is_breaking", False),
                    "source_count": int(a.get("source_count", 1)),
                    "published_at": a["published_at"],
                    "url": a["url"]
                })
    matches.sort(key=lambda x: x["published_ts"], reverse=True)
    return jsonify({"status": "ok", "headlines": matches})

@app.route("/api/summarize-headline", methods=["POST"])
def summarize_headline():
    data = request.get_json(force=True)
    art_id = data.get("id", "")
    if art_id in SUMMARIES_CACHE:
        return jsonify({"status": "ok", "summary": SUMMARIES_CACHE[art_id]})
    art = ARTICLES_BY_ID.get(art_id)
    if not art:
        return jsonify({"status": "error", "message": "Headline not found"}), 404
    payload = _build_summary_for_article(art)
    return jsonify({"status": "ok", "summary": payload})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)), debug=False, threaded=True)), debug=False, threaded=True)











