"""দৃশ্য জোগাড় — শুধু Pixabay ও Pexels-এর বিনামূল্যের ক্লিপ/ছবি; না পেলে অন্ধকার পটভূমি।"""
import random

import requests
from PIL import Image, ImageDraw

from . import config

LAST_SOURCE = {}  # শেষ যে দৃশ্য-উৎস নেওয়া হলো (দৃশ্য অনুযায়ী তালিকার জন্য)


def _banned_list():
    try:
        import json
        return [b for b in json.loads((config.ROOT / "knowledge" / "banned_media.json").read_text(
            encoding="utf-8")).get("banned", []) if b]
    except Exception:
        return []


BANNED = _banned_list()


def banned(url):
    """কপিরাইট-দাবি পাওয়া ক্লিপ আর কখনো নয়"""
    u = (url or "").lower()
    return any(b.lower() in u for b in BANNED)

UA = {"User-Agent": "suri-bhoot-studio/1.0"}
CREDITS = []


def _credit(kind, name, url):
    CREDITS.append((kind, name, url))
    LAST_SOURCE.clear()
    LAST_SOURCE.update({"name": name, "url": url})
  # (ধরন, নাম, লিংক) — বর্ণনায় কৃতজ্ঞতা জানাতে
_used = set()


def _download(url, path, timeout=120):
    with requests.get(url, stream=True, timeout=timeout, headers=UA) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(1 << 16):
                f.write(chunk)
    return path


def pexels_video(query, w, h, path, min_dur):
    if not config.PEXELS_API_KEY:
        return None
    orient = "portrait" if h > w else "landscape"
    r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": config.PEXELS_API_KEY},
                     params={"query": query, "orientation": orient, "per_page": 15, "size": "medium"}, timeout=30)
    if r.status_code != 200:
        print(f"  [Pexels ভিডিও] HTTP {r.status_code}")
        return None
    vids = [v for v in r.json().get("videos", []) if v["id"] not in _used and not banned(v.get("url"))]
    vids.sort(key=lambda v: (v.get("duration", 0) < min_dur, random.random()))
    for v in vids[:6]:
        files = [f for f in v.get("video_files", []) if f.get("width") and f.get("height")
                 and f.get("file_type") == "video/mp4"]
        # প্রয়োজনের কাছাকাছি মাপ, কিন্তু খুব বড় নয় (দ্রুত ডাউনলোড)
        files.sort(key=lambda f: abs(min(f["width"], f["height"]) - min(w, h)))
        if not files:
            continue
        try:
            _download(files[0]["link"], path)
            _used.add(v["id"])
            _credit(*("ভিডিও", v.get("user", {}).get("name", "") + " (Pexels)", v.get("url", "https://pexels.com")))
            return path
        except Exception as e:
            print(f"  [Pexels ভিডিও] ডাউনলোড ব্যর্থ: {e}")
    return None


def pexels_photo(query, w, h, path):
    if not config.PEXELS_API_KEY:
        return None
    orient = "portrait" if h > w else "landscape"
    r = requests.get("https://api.pexels.com/v1/search", headers={"Authorization": config.PEXELS_API_KEY},
                     params={"query": query, "orientation": orient, "per_page": 15}, timeout=30)
    if r.status_code != 200:
        return None
    photos = [p for p in r.json().get("photos", []) if p["id"] not in _used and not banned(p.get("url"))]
    random.shuffle(photos)
    for p in photos[:4]:
        try:
            _download(p["src"]["large2x"], path)
            _used.add(p["id"])
            _credit(*("ছবি", p.get("photographer", "") + " (Pexels)", p.get("url", "https://pexels.com")))
            return path
        except Exception as e:
            print(f"  [Pexels ছবি] ডাউনলোড ব্যর্থ: {e}")
    return None


GENERIC = {"photo", "image", "close", "closeup", "macro", "view", "scene", "with", "from", "under", "inside", "glowing",
           "blue", "red", "light", "dark", "background", "realistic", "underwater", "fast", "slow", "shot", "video",
           "footage", "cinematic", "the", "and", "into", "over", "near"}


def keywords(query):
    ks = [k for k in query.lower().split() if len(k) > 3 and k not in GENERIC]
    return ks or query.lower().split()


def relevance(tags, query):
    """কতগুলো খোঁজার-শব্দ ক্লিপের ট্যাগে মিলছে"""
    t = (tags or "").lower()
    return sum(1 for k in keywords(query) if k in t or k.rstrip("s") in t)


PEOPLE = {"man", "woman", "girl", "boy", "face", "person", "people", "portrait", "child", "model", "blood"}


def relevant(tags, query):
    words = {t.strip() for part in (tags or "").lower().split(",") for t in part.split()}
    return relevance(tags, query) > 0 and not words & PEOPLE


def pixabay_video(query, w, h, path, min_dur):
    """Pixabay — ফ্রি চলমান ভিডিও (বাণিজ্যিক ব্যবহারও বৈধ)।"""
    if not config.PIXABAY_API_KEY:
        return None
    r = requests.get("https://pixabay.com/api/videos/", timeout=30, params={
        "key": config.PIXABAY_API_KEY, "q": query[:90], "per_page": 20, "safesearch": "true"})
    if r.status_code != 200:
        print(f"  [Pixabay ভিডিও] HTTP {r.status_code}")
        return None
    hits = [v for v in r.json().get("hits", []) if ("pb", v["id"]) not in _used and relevant(v.get("tags"), query)
            and not banned(v.get("pageURL"))]
    vertical = h > w
    # খাড়া ভিডিওর জন্য খাড়া ক্লিপ আগে, তারপর যথেষ্ট লম্বা ক্লিপ
    hits.sort(key=lambda v: (-relevance(v.get("tags"), query),  # বেশি শব্দ মেলা ক্লিপ আগে
                             ((v["videos"].get("medium") or {}).get("height", 0) >
                              (v["videos"].get("medium") or {}).get("width", 1)) != vertical,
                             v.get("duration", 0) < min_dur))
    for v in hits[:6]:
        vids = v.get("videos", {})
        f = next((vids[k] for k in ("large", "medium", "small") if vids.get(k, {}).get("url")
                  and min(vids[k].get("width", 0), vids[k].get("height", 0)) >= 540), None)
        if not f:
            continue
        try:
            _download(f["url"], path)
            _used.add(("pb", v["id"]))
            _credit(*("ভিডিও", f"{v.get('user', '')} (Pixabay)", v.get("pageURL", "https://pixabay.com")))
            return path
        except Exception as e:
            print(f"  [Pixabay ভিডিও] ডাউনলোড ব্যর্থ: {e}")
    return None


def pixabay_photo(query, w, h, path):
    if not config.PIXABAY_API_KEY:
        return None
    r = requests.get("https://pixabay.com/api/", timeout=30, params={
        "key": config.PIXABAY_API_KEY, "q": query[:90], "image_type": "photo", "per_page": 20, "safesearch": "true",
        "orientation": "vertical" if h > w else "horizontal"})
    if r.status_code != 200:
        return None
    for p in [x for x in r.json().get("hits", []) if ("pbp", x["id"]) not in _used and not banned(x.get("pageURL"))
              and relevant(x.get("tags"), query)][:4]:
        try:
            _download(p["largeImageURL"], path)
            _used.add(("pbp", p["id"]))
            _credit(*("ছবি", f"{p.get('user', '')} (Pixabay)", p.get("pageURL", "https://pixabay.com")))
            return path
        except Exception as e:
            print(f"  [Pixabay ছবি] ডাউনলোড ব্যর্থ: {e}")
    return None


def dark_card(w, h, path, seed=0):
    """কিছুই না পেলে: রাতের অন্ধকার আকাশ আর চাঁদ (নিজের আঁকা)।"""
    rnd = random.Random(seed)
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        k = y / h
        d.line([(0, y), (w, y)], fill=(int(6 + 8 * k), int(10 + 14 * k), int(28 + 22 * (1 - k))))
    for _ in range(120):
        x, y = rnd.randrange(w), rnd.randrange(h // 2)
        d.point((x, y), fill=(200, 200, 210))
    r = min(w, h) // 12
    cx, cy = int(w * 0.75), int(h * 0.18)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(222, 224, 205))
    im.save(path, quality=92)
    return path


def get_visual(scene, idx, w, h, workdir, min_dur):
    q = (scene.get("search_en") or "dark night street").strip()
    base = workdir / f"v{idx:02d}"
    for query in (q, "dark night rain", "old door dark"):
        for fn, ext, kind in ((pixabay_video, ".mp4", "video"), (pexels_video, ".mp4", "video"),
                              (pexels_photo, ".jpg", "image"), (pixabay_photo, ".jpg", "image")):
            try:
                args = (query, w, h, base.with_suffix(ext)) + ((min_dur,) if kind == "video" else ())
                p = fn(*args)
                if p:
                    return p, kind
            except Exception as e:
                print(f"  [দৃশ্য {idx}] {fn.__name__} ব্যর্থ: {type(e).__name__}")
    return dark_card(w, h, base.with_suffix(".bg.jpg"), idx), "image"
