import re
import time
import urllib.parse
import requests
import feedparser
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

IST = timezone(timedelta(hours=5, minutes=30))
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache"
}

D = chr(46)
H = "https://www" + D + "thehindu" + D + "com"
T = "https://timesofindia" + D + "indiatimes" + D + "com"
N = "https://feeds" + D + "feedburner" + D + "com"
M = "https://www" + D + "livemint" + D + "com"
ET = "https://economictimes" + D + "indiatimes" + D + "com"
TT = "https://telanganatoday" + D + "com"
BBC = "https://feeds" + D + "bbci" + D + "co" + D + "uk"
AJ = "https://www" + D + "aljazeera" + D + "com"
GRD = "https://www" + D + "theguardian" + D + "com"
NYT = "https://rss" + D + "nytimes" + D + "com"
TC = "https://techcrunch" + D + "com"
VRG = "https://www" + D + "theverge" + D + "com"
CNBC = "https://search" + D + "cnbc" + D + "com"
ESPN = "https://www" + D + "espn" + D + "com"
VAR = "https://variety" + D + "com"
GNEWS = "https://www" + D + "bing" + D + "com/news/search"
UNSP = "https://images" + D + "unsplash" + D + "com/photo-"

LIVE_RSS_FEEDS = {
    "top": [
        ("BBC World", BBC + "/news/world/rss.xml"),
        ("Al Jazeera", AJ + "/xml/rss/all.xml"),
        ("The Guardian", GRD + "/world/rss"),
        ("NYTimes World", NYT + "/services/xml/rss/nyt/World.xml"),
        ("The Hindu", H + "/news/national/feeder/default.rss"),
        ("Times of India", T + "/rssfeedstopstories.cms"),
        ("NDTV News", N + "/ndtvnews-latest"), ("Global Breaking Live", GNEWS + "?format=rss&q=breaking+news+world+OR+India&cc=IN")
    ],
    "local": [
        ("Telangana Today", TT + "/feed"),
        ("The Hans India Telangana", "https://www" + D + "thehansindia" + D + "com/telangana/feed"),
        ("Deccan Chronicle Telangana", "https://www" + D + "deccanchronicle" + D + "com/nation/in-other-news/feed"),
        ("Siasat Hyderabad", "https://www" + D + "siasat" + D + "com/category/hyderabad/feed/"),
        ("Siasat Telangana", "https://www" + D + "siasat" + D + "com/category/telangana/feed/"),
        ("Times of India Hyderabad", T + "/rssfeeds/-2128816011.cms"),
        ("The Hindu Telangana", H + "/news/national/telangana/feeder/default.rss"),
        ("The Hindu Hyderabad", H + "/news/cities/Hyderabad/feeder/default.rss")
    ],
    "technology": [
        ("TechCrunch", TC + "/feed/"),
        ("The Verge", VRG + "/rss/index.xml"),
        ("BBC Tech", BBC + "/news/technology/rss.xml"),
        ("The Hindu Tech", H + "/sci-tech/technology/feeder/default.rss"),
        ("NDTV Gadgets360", N + "/gadgets360-latest"), ("Tech Breaking Live", GNEWS + "?format=rss&q=artificial+intelligence+OR+technology+news&cc=IN")
    ],
    "business": [
        ("CNBC World", CNBC + "/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100727362"),
        ("BBC Business", BBC + "/news/business/rss.xml"),
        ("Economic Times", ET + "/rssfeedstopstories.cms"),
        ("LiveMint Markets", M + "/rss/markets"), ("Markets Breaking Live", GNEWS + "?format=rss&q=stock+market+OR+business+economy+news&cc=IN")
    ],
    "sports": [
        ("ESPN Global", ESPN + "/espn/rss/news"),
        ("BBC Sport", BBC + "/sport/rss.xml"),
        ("The Hindu Sport", H + "/sport/feeder/default.rss"),
        ("Times of India Sports", T + "/rssfeeds/4719148.cms")
    ],
    "movies": [
        ("123Telugu", "https://www" + D + "123telugu" + D + "com/feed"),
        ("Gulte Cinema", "https://www" + D + "gulte" + D + "com/feed"),
        ("Cinema Express", "https://www" + D + "cinemaexpress" + D + "com/rss"), ("M9 Entertainment", "https://www" + D + "m9" + D + "news/category/cinema/feed/"),
        ("Pinkvilla", "https://www" + D + "pinkvilla" + D + "com/rss.xml"),
        ("Variety", VAR + "/feed/"),
        ("The Hindu Movies", H + "/entertainment/movies/feeder/default.rss"),
        ("Times of India Entertainment", T + "/rssfeeds/1081479906.cms"),
        ("NDTV Movies", N + "/ndtvmovies-latest"),
        ("Tollywood & Cinema Live", GNEWS + "?format=rss&q=Tollywood+OR+Telugu+movie+OR+Bollywood+cinema+news&cc=IN")
    ]
}

TOPIC_PHOTOS = {
    "cricket": UNSP + "1531415074968-036ba1b575da?w=900&q=80",
    "football": UNSP + "1574629810360-7efbbe195018?w=900&q=80",
    "tennis": UNSP + "1595435934249-5df7ed86e1c0?w=900&q=80",
    "sports": UNSP + "1461896836934-ffe607ba8211?w=900&q=80",
    "ai": UNSP + "1677442136019-21780ecad995?w=900&q=80",
    "space": UNSP + "1446776811953-b23d57bd21aa?w=900&q=80",
    "technology": UNSP + "1518770660439-4636190af475?w=900&q=80",
    "stock": UNSP + "1611974789855-9c2a0a7236a3?w=900&q=80",
    "business": UNSP + "1486406146926-c627a92ad1ab?w=900&q=80",
    "movies": UNSP + "1489599849927-2ee91cede3ba?w=900&q=80",
    "local": UNSP + "1587474260584-136574528ed5?w=900&q=80",
    "top": UNSP + "1504711434969-e33886168f5c?w=900&q=80"
}

TELANGANA_KEYWORDS = [
    "telangana", "hyderabad", "secunderabad", "cyberabad", "warangal", "hanamkonda",
    "karimnagar", "nizamabad", "khammam", "nalgonda", "mahabubnagar", "adilabad",
    "ranga reddy", "medchal", "malkajgiri", "sangareddy", "siddipet", "medak",
    "mancherial", "peddapalli", "ramagundam", "jagtial", "rajanna sircilla", "sircilla",
    "komaram bheem", "asifabad", "nirmal", "kamareddy", "bhadradri", "kothagudem",
    "mahabubabad", "jangaon", "jayashankar", "bhupalpally", "mulugu", "suryapet",
    "yadadri", "bhuvanagiri", "nagarkurnool", "wanaparthy", "jogulamba", "gadwal",
    "narayanpet", "vikarabad", "tandur", "miryalaguda", "bodhan", "armoor",
    "ghmc", "hmwssb", "tsrtc", "tgsrtc", "hmda", "revanth", "kcr", "ktr",
    "harish rao", "bandi sanjay", "kishan reddy", "owaisi", "singareni", "kaleshwaram"
]

NOISE_KEYWORDS = [
    "horoscope", "astrology", "watch:", "quiz:", "crossword", "sudoku",
    "viral video", "memes", "opinion:", "editorial:", "gallery:", "gallery :", "photos:", "photos :", "photo gallery", "glamorous photos", "stills:", "pics:",
    "how do graphic designers", "pdf", "price today"
]

def _select_topic_photo(title, category):
    t = title.lower()
    if any(w in t for w in ["cricket", "ipl", "test", "odi", "t20", "wicket", "bcci"]):
        return TOPIC_PHOTOS["cricket"]
    if any(w in t for w in ["football", "soccer", "fifa", "premier league", "goal"]):
        return TOPIC_PHOTOS["football"]
    if any(w in t for w in ["tennis", "wimbledon", "atp", "grand slam"]):
        return TOPIC_PHOTOS["tennis"]
    if any(w in t for w in ["cup", "race", "championship", "medal", "olympic", "tournament", "match", "hockey", "badminton"]):
        return TOPIC_PHOTOS["sports"]
    if any(w in t for w in ["ai", "artificial intelligence", "openai", "gemini", "robot", "chip"]):
        return TOPIC_PHOTOS["ai"]
    if any(w in t for w in ["space", "isro", "nasa", "satellite", "rocket", "moon"]):
        return TOPIC_PHOTOS["space"]
    if any(w in t for w in ["stock", "market", "sensex", "nifty", "bank", "economy", "rupee", "fed"]):
        return TOPIC_PHOTOS["stock"]
    return TOPIC_PHOTOS.get(category, TOPIC_PHOTOS["top"])
def _resolve_article_image(item):
    if item.get("has_real_img"):
        return item
    url = item["url"]
    try:
        r = requests.get(url, headers=HEADERS, timeout=3.5, allow_redirects=True)
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "html.parser")
            og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name": "twitter:image"}) or soup.find("meta", attrs={"property": "twitter:image"})
            if og and str(og.get("content", "")).startswith("http"):
                img = str(og.get("content", ""))
                if not any(bad in img.lower() for bad in ["logo", "default", "placeholder", "icon", "gstatic", "google", "bing"]):
                    item["image_url"] = img
                    item["has_real_img"] = True
                    return item
            art_tag = soup.find("article") or soup
            for im in art_tag.find_all("img", src=True):
                src = str(im["src"])
                if src.startswith("http") and not any(bad in src.lower() for bad in ["logo", "icon", "avatar", "spinner", "pixel", "svg"]):
                    item["image_url"] = src
                    item["has_real_img"] = True
                    return item
    except Exception:
        pass
    return item
def _parse_true_timestamp(entry):
    raw_date = entry.get("published") or entry.get("updated")
    if not raw_date:
        return None
    try:
        dt = parsedate_to_datetime(raw_date)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=IST)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None

def _parse_single_feed(args):
    category, source_tuple = args
    source_name, feed_url = source_tuple
    now_utc = datetime.now(timezone.utc)
    items = []

    try:
        sep = "&" if "?" in feed_url else "?"
        live_url = f"{feed_url}{sep}_t={int(time.time())}"
        resp = requests.get(live_url, headers=HEADERS, timeout=3.5)
        parsed = feedparser.parse(resp.content)

        for entry in parsed.entries[:30]:
            title = (entry.get("title") or "").strip()
            link = (entry.get("link") or "").strip()
            raw_summary = entry.get("summary") or entry.get("description") or ""
            if not title or not link.startswith("http"):
                continue

            if len(title.split()) < 5 or any(k in title.lower() for k in NOISE_KEYWORDS):
                continue

            if category == "local":
                t_low = title.lower()
                other_states = ["andhra", "amaravati", "visakhapatnam", "vijayawada", "tirupati", "bengaluru", "karnataka", "chennai", "tamil nadu", "mumbai", "maharashtra", "delhi", "kolkata", "kerala"]
                has_tg = any(tk in t_low for tk in TELANGANA_KEYWORDS)
                has_other = any(os_kw in t_low for os_kw in other_states)
                if not has_tg or (has_other and "telangana" not in t_low and "hyderabad" not in t_low):
                    continue

            # Strictly allow English headlines only (block Telugu/Hindi/non-Latin scripts so BART & spaCy work 100%)
            if re.search(r'[\u0C00-\u0C7F\u0900-\u097F]', title) or sum(1 for c in title if ord(c) < 128) < len(title) * 0.85:
                continue

            pub_dt = _parse_true_timestamp(entry)
            if pub_dt is None:
                continue

            age_seconds = int((now_utc - pub_dt).total_seconds())
            if age_seconds < -60 or age_seconds > 3600:
                continue

            clean_text = BeautifulSoup(raw_summary, "html.parser").get_text(" ", strip=True)
            clean_text = re.split(r"Account subscription benefits|Unlock these with Subscription|Subscribe to The Hindu", clean_text, flags=re.IGNORECASE)[0].strip()
            if len(clean_text) < 25:
                clean_text = title

            publisher = source_name
            if isinstance(entry.get("source"), dict) and entry["source"].get("title"):
                publisher = entry["source"]["title"]

            image_url = None
            has_real_img = False
            if entry.get("news_image"):
                image_url = entry["news_image"]
                has_real_img = str(image_url).startswith("http") and not any(b in str(image_url).lower() for b in ["logo", "default", "placeholder", "icon", "th-online", "watermark"])
            elif entry.get("media_content"):
                image_url = entry["media_content"][0].get("url")
                has_real_img = bool(image_url)
            elif entry.get("media_thumbnail"):
                image_url = entry["media_thumbnail"][0].get("url")
                has_real_img = bool(image_url)
            elif entry.get("enclosures"):
                image_url = entry["enclosures"][0].get("href")
                has_real_img = bool(image_url)
            else:
                img_match = re.search(r'<img[^>]+src="([^">]+)"', raw_summary)
                if img_match:
                    image_url = img_match.group(1)
                    has_real_img = True

            if not image_url or not str(image_url).startswith("http"):
                image_url = _select_topic_photo(title, category)
                has_real_img = False

            items.append({
                "title": title,
                "source": publisher,
                "url": link,
                "image_url": image_url,
                "has_real_img": has_real_img,
                "published_ts": pub_dt.timestamp(),
                "published_at": pub_dt.astimezone(IST).strftime("%d %b %Y, %I:%M:%S %p IST"),
                "raw_text": clean_text[:2000]
            })
    except Exception:
        pass
    return items

def fetch_fast_live_news(category="top", location="Hyderabad, Telangana", limit=16):
    feeds = list(LIVE_RSS_FEEDS.get(category, LIVE_RSS_FEEDS["top"]))
    clean_loc = (location or "Hyderabad").split(",")[0].strip()
    if category == "local" and clean_loc:
        q = urllib.parse.quote(f"{clean_loc} news")
        feeds.insert(0, (f"{clean_loc} Live", f"{GNEWS}?format=rss&q={q}&cc=IN"))

    all_items = []
    with ThreadPoolExecutor(max_workers=12) as executor:
        for batch in executor.map(_parse_single_feed, [(category, f) for f in feeds]):
            all_items.extend(batch)
    if not all_items:
        return []

    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    df = pd.DataFrame(all_items).drop_duplicates(subset=["title"]).reset_index(drop=True)
    if len(df) > 1:
        vec = TfidfVectorizer(stop_words="english").fit_transform(df["title"])
        sim_matrix = cosine_similarity(vec)
        keep_indices = []
        cluster_counts = []
        visited = set()
        for i in range(len(df)):
            if i in visited:
                continue
            dups = [j for j in range(i + 1, len(df)) if sim_matrix[i, j] >= 0.45]
            visited.update(dups)
            keep_indices.append(i)
            cluster_counts.append(len(dups) + 1)
        df = df.iloc[keep_indices].copy()
        df["source_count"] = cluster_counts
    else:
        df["source_count"] = 1
    top_records = df.sort_values(by="published_ts", ascending=False).head(limit).to_dict(orient="records")

    with ThreadPoolExecutor(max_workers=8) as img_exec:
        top_records = list(img_exec.map(_resolve_article_image, top_records))

    return top_records


























