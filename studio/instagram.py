"""Instagram-এ শুধু Short, Reel হিসেবে। চাবি: FB_PAGE_TOKEN (Instagram ওই Facebook পেজের সাথে জোড়া থাকতে হবে)।"""
import json
import os
import re
import sys
import time
from pathlib import Path

import requests

VER = "v21.0"
GRAPH = f"https://graph.facebook.com/{VER}"
RUPLOAD = f"https://rupload.facebook.com/ig-api-upload/{VER}"


class IGError(RuntimeError):
    pass


def token():
    t = os.environ.get("FB_PAGE_TOKEN", "").strip()
    if not t:
        raise IGError("GitHub secret FB_PAGE_TOKEN নেই")
    return t


def _ok(r, what):
    try:
        j = r.json()
    except Exception:
        j = {"raw": r.text[:300]}
    if r.status_code >= 300 or (isinstance(j, dict) and j.get("error")):
        err = j.get("error", {}) if isinstance(j, dict) else {}
        msg = err.get("error_user_msg") or err.get("message") or str(j)[:300]
        raise IGError(f"{what} ব্যর্থ ({r.status_code}): {msg}")
    return j


_IG = {}


def account():
    j = _ok(requests.get(f"{GRAPH}/me", timeout=30, params={
        "fields": "instagram_business_account{id,username}", "access_token": token()}), "Instagram অ্যাকাউন্ট খোঁজা")
    ig = j.get("instagram_business_account")
    if not ig:
        raise IGError("Facebook পেজের সাথে কোনো Instagram Professional অ্যাকাউন্ট জোড়া পাওয়া যায়নি")
    return ig


def container_status(cid):
    return _ok(requests.get(f"{GRAPH}/{cid}", timeout=30, params={
        "fields": "status_code,status", "access_token": token()}), "অবস্থা দেখা")


def _wait(cid):
    """Instagram ভিডিও প্রসেস করা পর্যন্ত অপেক্ষা (সর্বোচ্চ ~১০ মিনিট)"""
    for _ in range(40):
        time.sleep(15)
        st = container_status(cid)
        code = st.get("status_code")
        print("   Instagram প্রসেসিং:", code)
        if code == "FINISHED":
            return
        if code in ("ERROR", "EXPIRED"):
            raise IGError(f"Instagram ভিডিওটা নিতে পারেনি ({code}): {st.get('status', '')}")
    raise IGError("Instagram-এ প্রসেসিং ১০ মিনিটেও শেষ হয়নি")


def _container_upload(ig, video_path, cap, thumb_ms):
    """পদ্ধতি ১: ভিডিও সরাসরি Meta-র সার্ভারে পাঠানো (resumable upload)"""
    c = _ok(requests.post(f"{GRAPH}/{ig['id']}/media", timeout=60, data={
        "media_type": "REELS", "upload_type": "resumable", "caption": cap,
        "share_to_feed": "true", "thumb_offset": str(thumb_ms), "access_token": token()}), "Reel তৈরি শুরু")
    cid = c["id"]
    uri = c.get("uri") or f"{RUPLOAD}/{cid}"
    size = Path(video_path).stat().st_size
    with open(video_path, "rb") as f:
        _ok(requests.post(uri, data=f, timeout=900, headers={
            "Authorization": f"OAuth {token()}", "offset": "0", "file_size": str(size),
            "Content-Type": "application/octet-stream"}), "Reel আপলোড")
    _wait(cid)
    return cid


def _container_url(ig, video_url, cap, thumb_ms):
    """পদ্ধতি ২: Instagram নিজে পাবলিক লিংক (GitHub Release) থেকে ভিডিও নিয়ে যায়"""
    c = _ok(requests.post(f"{GRAPH}/{ig['id']}/media", timeout=60, data={
        "media_type": "REELS", "video_url": video_url, "caption": cap,
        "share_to_feed": "true", "thumb_offset": str(thumb_ms), "access_token": token()}), "Reel তৈরি (লিংক থেকে)")
    _wait(c["id"])
    return c["id"]


def post_reel(ig, video_path, cap, thumb_ms=9000, video_url=""):
    # পাবলিক লিংক থাকলে সেটাই আগে (পরীক্ষায় এটা কাজ করেছে); না হলে সরাসরি আপলোড
    if video_url:
        try:
            cid = _container_url(ig, video_url, cap, thumb_ms)
        except IGError as e:
            print(f"⚠️ লিংক থেকে হয়নি ({e}) — এবার সরাসরি আপলোড করে দেখছি")
            cid = _container_upload(ig, video_path, cap, thumb_ms)
    else:
        cid = _container_upload(ig, video_path, cap, thumb_ms)
    pub = _ok(requests.post(f"{GRAPH}/{ig['id']}/media_publish", timeout=60, data={
        "creation_id": cid, "access_token": token()}), "Reel প্রকাশ")
    mid = pub["id"]
    link = ""
    try:
        link = _ok(requests.get(f"{GRAPH}/{mid}", timeout=30, params={
            "fields": "permalink", "access_token": token()}), "লিংক").get("permalink", "")
    except IGError:
        pass
    return {"media_id": mid, "username": ig.get("username", ""),
            "url": link or f"https://www.instagram.com/{ig.get('username', '')}/"}
