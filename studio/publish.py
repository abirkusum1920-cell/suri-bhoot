"""links.txt-এ যে লিংক বসানো আছে, শুধু সেখানেই পোস্ট।

লিংক খালি = সেখানে পোস্ট হবে না। লিংক আর অনুমতির চাবি না মিললেও পোস্ট হবে না
(ভুল করে অন্য চ্যানেল/পেজে যাতে না যায়)।
"""
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote

import requests

from . import config, facebook, instagram, youtube


def links(path=None):
    out = {"youtube": "", "facebook": "", "facebook_id": "", "instagram": ""}
    p = Path(path or config.ROOT / "links.txt")
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip().lower() in out:
                out[k.strip().lower()] = v.strip()
    return out


def slug(link):
    """লিংকের শেষ নাম/নম্বর: @handle, চ্যানেল ID, পেজের নাম বা id।"""
    link = unquote(link.strip())
    m = re.search(r"[?&]id=(\d+)", link)
    if m:
        return m.group(1)
    path = re.sub(r"^https?://", "", link).split("?")[0].strip("/")
    parts = [p for p in path.split("/") if p and p not in ("channel", "videos", "featured", "shorts", "about")]
    return parts[-1].lstrip("@").lower() if parts else ""


def youtube_matches(link, ch):
    return slug(link) in {ch["id"].lower(), (ch.get("handle") or "").lstrip("@").lower()} - {""}


def resolve(link):
    """facebook.com/share/... ধরনের ছোট লিংক খুলে আসল ঠিকানা বের করার চেষ্টা।"""
    if "/share/" not in link:
        return link
    try:
        return requests.get(link, timeout=30, allow_redirects=True).url
    except requests.RequestException:
        return link


def facebook_matches(link, pg, page_id=""):
    if page_id and str(pg.get("id", "")) == page_id:
        return True
    s = slug(resolve(link))
    ids = {str(pg.get("id", "")), slug(pg.get("link") or ""), (pg.get("username") or "").lower()} - {""}
    # "facebook.com/people/নাম/123..." বা শেষে -123... ধরনের লিংক
    num = re.search(r"(\d{8,})$", s)
    return s in ids or bool(num and num.group(1) in ids)


def post_youtube(d, link):
    info = json.loads((d / "info.json").read_text(encoding="utf-8"))
    ch = youtube.my_channel()
    if not youtube_matches(link, ch):
        raise youtube.YTError(f"links.txt-এর লিংক আর অনুমতি দেওয়া চ্যানেল \"{ch['title']}\" ({ch['handle']}) "
                              "মিলছে না। কিছু পোস্ট হয়নি।")
    v = youtube.upload(d / "video.mp4", info["title"], info["description"], info["tags"], privacy="public")
    try:
        youtube.set_thumbnail(v["id"], d / "thumbnail.jpg")
    except youtube.YTError as e:
        print("থাম্বনেইল হয়নি:", e)
    res = {"video_id": v["id"], "url": v["url"], "privacy": v.get("privacy")}
    (d / "youtube.json").write_text(json.dumps(res), encoding="utf-8")
    print("✅ YouTube:", v["url"], "|", v.get("privacy"))


def post_facebook(d, link):
    pg = facebook.page()
    if not facebook_matches(link, pg, links()["facebook_id"]):
        raise facebook.FBError(f"links.txt-এর লিংক আর অনুমতি দেওয়া পেজ \"{pg.get('name')}\" মিলছে না। কিছু পোস্ট হয়নি।")
    facebook.publish(d)


def post_instagram(d, link):
    info = json.loads((d / "info.json").read_text(encoding="utf-8"))
    if info.get("kind") != "short":
        print("⏭️ instagram: বড় ভিডিও Instagram-এ যায় না")
        return
    ig = instagram.account()
    if slug(link) != (ig.get("username") or "").lower():
        raise instagram.IGError(f"links.txt-এর লিংক আর পেজের সাথে জোড়া অ্যাকাউন্ট (@{ig.get('username')}) মিলছে না।")
    tag, repo = os.environ.get("RELEASE_TAG", ""), os.environ.get("GITHUB_REPOSITORY", "")
    url = f"https://github.com/{repo}/releases/download/{tag}/{tag}.mp4" if tag and repo else ""
    res = instagram.post_reel(ig, d / "video.mp4", info["description"][:2200], video_url=url)
    print("✅ Instagram:", res["url"])


def main(folder):
    d, L, failed = Path(folder), links(), []
    for name, need, fn in (("youtube", "YT_REFRESH_TOKEN", post_youtube), ("facebook", "FB_PAGE_TOKEN", post_facebook),
                           ("instagram", "FB_PAGE_TOKEN", post_instagram)):
        if not L[name]:
            print(f"⏭️ {name}: links.txt-এ লিংক নেই — পোস্ট হবে না")
            continue
        if not os.environ.get(need, "").strip():
            failed.append(f"{name}: লিংক আছে কিন্তু অনুমতির চাবি ({need}) নেই")
            continue
        try:
            fn(d, L[name])
        except Exception as e:  # একটায় সমস্যা হলেও অন্যটা চলবে
            failed.append(f"{name}: {e}")
    if failed:
        print("❌ " + "\n❌ ".join(failed))
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1])
