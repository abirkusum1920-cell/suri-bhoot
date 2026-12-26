"""একটা ভিডিওর পুরো তৈরি।  python -m studio.main --kind short|long [--dry]"""
import argparse
import datetime as dt
import json
import random
import shutil

from . import config, gemini, music, music_library, publish, render, tts, visuals, writer

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
TODAY = config.ROOT / "state" / "today_story.json"
USED = config.ROOT / "state" / "used_stories.json"


def read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def plain(text, mood="mystery", on_screen="", search="foggy dark alley night"):
    return {"narration": text, "on_screen": on_screen, "mood": mood, "search_en": search}


def script_for(kind, dry):
    """(দৃশ্যসহ স্ক্রিপ্ট, পাড়া)"""
    today = dt.datetime.now(IST).strftime("%Y-%m-%d")
    used = read(USED, [])
    if dry:
        n = 4 if kind == "short" else 16
        return {"title": "ভয়ংকর টোকা: মাঝরাতে কে ডাকে?", "thumbnail_text": "মাঝরাতে কে?", "description": "পরীক্ষা।",
                "scenes": [plain("রাত দুটোয় বন্ধ দরজায় কে তিনবার টোকা দিল?", on_screen="কে ডাকে?")] * n}, "বড়বাগান"
    story = read(TODAY, {})
    if kind == "long" and story.get("date") == today:
        return writer.long_story(story), story["para"]
    story = writer.short_story(used)
    story["date"] = today
    write(TODAY, story)
    write(USED, used + [{"date": today, "para": story["para"], "idea": story["idea"]}])
    if kind == "long":  # সকালের ভিডিও না হলে নতুন গল্প দিয়েই বড় ভিডিও
        return writer.long_story(story), story["para"]
    return story, story["para"]


def produce(kind, dry=False):
    f = config.FORMATS[kind]
    script, para = script_for(kind, dry)
    scenes = [plain(config.DISCLAIMER, on_screen="কাল্পনিক গল্প")] + [dict(s) for s in script["scenes"]]
    if kind == "short":
        scenes.append(plain("তারপর কী হল? পুরো গল্প আজ সন্ধ্যে সাতটায়, ইউটিউব আর ফেসবুকে। লিংক বায়োতে।", "calm", "সন্ধ্যে ৭টায়", "old lantern night"))

    out = config.OUT / f"{dt.datetime.now(IST):%Y%m%d-%H%M}-{kind}"
    work = out / "work"
    work.mkdir(parents=True, exist_ok=True)
    render.check_text_engine()

    texts = [s["narration"] for s in scenes]
    if dry:
        from .testdata import fake_voice
        voices = [work / f"voice{i:02d}.mp3" for i in range(len(texts))]
        speech = [fake_voice(t, v) for t, v in zip(texts, voices)]
    else:
        voices, speech = tts.speak_all(texts, "male", work, chunk=9)

    pad = 0.3 if kind == "short" else 0.5
    total = sum(speech) + pad * len(speech)
    limit = f["max_sec"] - 1
    if total > limit:  # সময়সীমার বেশি হলে কথা একটু দ্রুত (সর্বোচ্চ ১.২৫ গুণ)
        speed = min(1.25, (total - pad * len(speech)) / (limit - pad * len(speech)))
        for i, v in enumerate(voices):
            fast = v.with_name("fast_" + v.name)
            render.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(v), "-af", f"atempo={speed:.3f}", str(fast)])
            voices[i], speech[i] = fast, tts.duration(fast)
    durs = [s + pad for s in speech]
    total = sum(durs)
    print(f"দৈর্ঘ্য: {total:.1f} সেকেন্ড")
    if not dry and total > f["max_sec"] + 1:
        raise RuntimeError(f"ভিডিও {total:.0f} সেকেন্ড হয়ে যাচ্ছে — সীমা {f['max_sec']}")

    clips, srt, t0, thumb_src, sources = [], [], 0.0, None, []
    for i, (s, d, sd) in enumerate(zip(scenes, durs, speech)):
        if dry:
            src, sk = visuals.dark_card(f["w"], f["h"], work / f"v{i:02d}.jpg", i), "image"
        else:
            visuals.LAST_SOURCE.clear()
            src, sk = visuals.get_visual(s, i, f["w"], f["h"], work, d)
        so = dict(visuals.LAST_SOURCE)
        sources.append(f"দৃশ্য {i + 1}: {so.get('name', 'নিজের আঁকা পটভূমি')} {so.get('url', '')}".rstrip())
        chunks = render.time_subs(render.split_subs(s["narration"], kind), sd)
        overlays = []
        for j, (txt, a, b) in enumerate(chunks):
            png = render.overlay_png(work / f"o{i:02d}_{j:02d}.png", kind, s.get("on_screen", ""), txt, "")
            overlays.append((png, a, (b if j < len(chunks) - 1 else d) + 0.02))
            srt.append((txt, t0 + a, t0 + b))
        clips.append(render.scene_clip(src, sk, d, kind, overlays, work / f"c{i:02d}.mp4", i))
        if i == 1:  # থাম্বনেইল: গল্পের প্রথম দৃশ্য
            thumb_src = work / "thumb_src.jpg"
            seek = ["-ss", "0.5"] if sk == "video" else []
            render.run(["ffmpeg", "-y", "-loglevel", "error", *seek, "-i", str(src), "-frames:v", "1", str(thumb_src)])
        t0 += d
        print(f"দৃশ্য {i + 1}/{len(scenes)} ✓ ({sk})")

    names, mpath = [], None
    if not dry:
        moods = [s["mood"] for s in scenes]
        moods[-1] = "calm"
        mpath, names = music_library.build(moods, durs, work / "music.wav", max_segments=3 if kind == "short" else 8)
    if not mpath:  # সংগীত না পেলে নিজের তৈরি সুর
        mpath = music.make(total + 1, [sum(durs[:i]) for i in range(1, len(durs))], work / "own.wav",
                           seed=random.randint(0, 10 ** 6), calm=True)
    audio = render.build_audio(voices, durs, mpath, work / "audio.m4a", work)
    render.concat_video(clips, audio, out / "video.mp4", work)
    render.thumbnail(thumb_src, script.get("thumbnail_text") or script["title"], out / "thumbnail.jpg",
                     vertical=(kind == "short"))

    title = " ".join(w for w in script["title"].split() if not w.startswith("#"))[:100]
    credit = music_library.credit_line(names)
    head = f"{config.DISCLAIMER}\n\n{script.get('description', '')}"
    L = publish.links()
    where = [f"{n}: {L[k]}" for n, k in (("YouTube", "youtube"), ("Facebook", "facebook")) if L[k]]
    if where:
        head += "\n\n" + ("▶️ পুরো ভিডিও সন্ধ্যে ৭টায়:" if kind == "short" else "▶️ আমাদের সঙ্গে থাকুন:") + "\n" + "\n".join(where)
    foot = ((f"\n\n{credit}" if credit else "") + f"\n\nকণ্ঠ AI-তৈরি।\n\n#ভূতেরগল্প #সিউড়ি "
            + ("#Shorts" if kind == "short" else "#বাংলাভূতেরগল্প"))
    lines = [f"- {s}" for s in sources]
    clip_text = "\n\n🎥 দৃশ্যের উৎস:\n" + "\n".join(lines)
    while len(head + clip_text + foot) > 4800 and lines:
        lines.pop()
        clip_text = "\n\n🎥 দৃশ্যের উৎস:\n" + "\n".join(lines)
    desc = head + clip_text + foot

    (out / "subtitles_bn.srt").write_text("".join(
        f"{n}\n{render.srt_time(a)} --> {render.srt_time(b)}\n{t}\n\n" for n, (t, a, b) in enumerate(srt, 1)),
        encoding="utf-8")
    (out / "script_bn.txt").write_text(f"{title}\nপাড়া: {para}\n\n" + "\n\n".join(texts), encoding="utf-8")
    (out / "title_description.txt").write_text(f"{title}\n\n{desc}", encoding="utf-8")
    (out / "sources.txt").write_text("\n".join(sources) + ("\n\n" + credit if credit else ""), encoding="utf-8")
    write(out / "info.json", {"title": title, "kind": kind, "description": desc, "seconds": round(total, 1),
                              "tags": ["ভূতের গল্প", "সিউড়ি", "bangla horror story"], "voice_used": tts.LAST_VOICE})
    shutil.rmtree(work, ignore_errors=True)
    print(f"✅ তৈরি: {title} → {out}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", default="short", choices=["short", "long"])
    ap.add_argument("--dry", action="store_true", help="ইন্টারনেট ছাড়া পরীক্ষা")
    a = ap.parse_args()
    gemini.BUSY_WAITS = [300, 600, 900]
    produce(a.kind, a.dry)
