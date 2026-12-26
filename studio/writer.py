"""গল্প লেখা — সকালে Short (গল্পের শুরু), সন্ধ্যায় একই গল্পের পুরোটা।"""
import json
import random
import re

from . import config, gemini

RULES = """কড়া নিয়ম:
- সম্পূর্ণ কাল্পনিক, খুব ভয়ের ও শিউরে ওঠার মতো গল্প। স্থান সিউড়ি শহরের একটি পাড়া; পাড়ার নাম নিচে লেখা আছে, গল্পে ঠিক সেই নামটিই বলতে হবে।
- বাড়ি, মানুষ, ঘটনা সব কাল্পনিক। কোনো বাস্তব মানুষ, দোকান, স্কুল, হাসপাতাল, মন্দির বা প্রতিষ্ঠানের নাম নয়।
- রক্ত, বীভৎস দৃশ্য, আত্মহত্যা বা আত্মক্ষতির কোনো কথা বা ইঙ্গিত নয়।
- কোনো ধর্ম, জাতি বা সম্প্রদায় নিয়ে কিছু নয়। বাস্তব অপরাধ বা ঘটনাকে সত্য বলা নয়।
- ভূত বা অলৌকিক কিছু বৈজ্ঞানিকভাবে প্রমাণিত, এমন দাবি নয়।
- সহজ বাংলা, ছোট বাক্য।"""

SCENE = ('{"narration": "...", "on_screen": "২-৪ শব্দ", "mood": "রহস্য|জোরালো|শান্ত", '
         '"search_en": "2-3 English words for stock footage of a PLACE or OBJECT, never people, e.g. old wooden door"}')

BAD = re.compile("(?<![\u0980-\u09FF])রক্ত|আত্মহত্যা|আত্মঘাতী|ফাঁসি|গলায় দড়ি|গলায় দড়ি|লাশ|মৃতদেহ|শবদেহ|কাটা (মাথা|হাত|গলা)")

MOOD = {"রহস্য": "mystery", "জোরালো": "epic", "শান্ত": "calm"}


def words(script):
    return sum(len(s["narration"].split()) for s in script["scenes"])


def _ask(prompt, check, tries=3):
    why = ""
    for _ in range(tries):
        text, _src = gemini.generate(prompt + why, json_mode=True, temperature=0.95)
        data = gemini.parse_json(text)
        data["scenes"] = [s for s in data.get("scenes", []) if (s.get("narration") or "").strip()]
        problem = check(data)
        if not problem:
            for s in data["scenes"]:
                s["mood"] = MOOD.get(s.get("mood"), "mystery")
            return data
        print(f"  [গল্প] আবার লেখা হচ্ছে: {problem}")
        why = f"\n\nআগের খসড়ায় সমস্যা ছিল: {problem}। ঠিক করে আবার লিখুন।"
    raise RuntimeError(f"নিয়ম মেনে গল্প লেখা গেল না: {problem}")


def review(data):
    """আলাদা একবার পড়ে নিয়ম যাচাই। সমস্যা থাকলে কারণ, না থাকলে খালি।"""
    text, _ = gemini.generate(
        RULES + "\n\nনিচের লেখাটি শুধু নিয়ম ভাঙছে কি না যাচাই করুন। JSON দিন: "
        '{"ok": true/false, "why": "..."}\n\n' + json.dumps(data, ensure_ascii=False), json_mode=True, temperature=0.1)
    r = gemini.parse_json(text)
    return "" if r.get("ok") is True else (r.get("why") or "নিয়ম যাচাইয়ে আটকেছে")


def _check(data, lo, hi, nmin, nmax):
    n = len(data["scenes"])
    if not nmin <= n <= nmax:
        return f"দৃশ্য {nmin} থেকে {nmax}টি হতে হবে (এখন {n})"
    w = words(data)
    if not lo <= w <= hi:
        return f"মোট শব্দ {lo} থেকে {hi} হতে হবে (এখন {w})"
    m = BAD.search(json.dumps(data, ensure_ascii=False))
    if m:
        return f"নিষিদ্ধ শব্দ আছে: {m.group(0)}"
    if not (data.get("title") or "").strip():
        return "শিরোনাম নেই"
    return review(data)


def short_story(used):
    para = random.choice([p for p in config.PARAS if p not in [u.get("para") for u in used[-4:]]])
    old = "; ".join(u.get("idea", "") for u in used[-30:]) or "নেই"
    prompt = f"""আপনি বাংলা ভূতের গল্পের লেখক। {RULES}

পাড়া: সিউড়ির {para}।
আগে হয়ে যাওয়া গল্প (এগুলোর মতো লিখবেন না): {old}

একটি নতুন গল্প ভাবুন। চার ধাপ: ভয়ের শুরু, পাড়ার পরিবেশ, চরম মুহূর্ত, শীতল শেষ।
তারপর তার ছোট ভিডিও লিখুন: ঠিক ৪ বা ৫টি দৃশ্য, সব মিলিয়ে ৫০ থেকে ৭০ শব্দ।
প্রথম দৃশ্য একটা ভয়ের প্রশ্ন বা দৃশ্য। শেষ দৃশ্যে চরম মুহূর্তে থামুন — রহস্য খুলবেন না।
"সন্ধ্যায় বড় ভিডিও" কথাটা লিখবেন না, ওটা আলাদা যোগ হবে।

JSON দিন:
{{"idea": "পুরো গল্পের সারাংশ, শেষসহ, ৮০-১২০ শব্দ",
"title": "ভয়ের শব্দ দিয়ে শুরু, hashtag ছাড়া, ৭০ অক্ষরের মধ্যে",
"thumbnail_text": "২-৪ শব্দ", "description": "২ বাক্য, শেষটা না বলে",
"scenes": [{SCENE}]}}"""
    def check(d):
        if para not in " ".join(s["narration"] for s in d["scenes"]):
            return f"কোনো একটি দৃশ্যের কথায় পাড়ার নাম \"{para}\" থাকতে হবে"
        return _check(d, 45, 80, 4, 5) or ("" if d.get("idea") else "idea নেই")

    data = _ask(prompt, check)
    data["para"] = para
    return data


def long_story(story):
    prompt = f"""আপনি বাংলা ভূতের গল্পের লেখক। {RULES}

সকালের ছোট ভিডিওতে এই গল্পের শুরু দেখানো হয়েছে। এবার পুরো গল্পটি শেষসহ লিখুন।
পাড়া: সিউড়ির {story['para']}। সারাংশ: {story['idea']}
সকালের দৃশ্য: {" ".join(s['narration'] for s in story['scenes'])}

১৬ থেকে ২২টি দৃশ্য, প্রতি দৃশ্যে ২০ থেকে ৩০ শব্দ, সব মিলিয়ে ৪০০ থেকে ৫০০ শব্দ।
প্রথম দৃশ্য ভয়ের প্রশ্ন বা দৃশ্য। চার ধাপ মেনে, শেষ লাইনটি শীতল ও মনে থেকে যাওয়ার মতো।

JSON দিন:
{{"title": "ভয়ের শব্দ দিয়ে শুরু, hashtag ছাড়া, ৭০ অক্ষরের মধ্যে", "thumbnail_text": "২-৪ শব্দ",
"description": "২-৩ বাক্য, শেষটা না বলে", "scenes": [{SCENE}]}}"""
    return _ask(prompt, lambda d: _check(d, 370, 540, 14, 24))
