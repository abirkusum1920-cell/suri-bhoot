"""সিউড়ির ভূতের গল্প — সাধারণ সেটিংস।"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
OUT = ROOT / "out"

CHANNEL_NAME = os.environ.get("CHANNEL_NAME", "").strip() or "সিউড়ির রাত"
CHANNEL_HANDLE = CHANNEL_NAME

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
PEXELS_API_KEY = os.environ.get("PEXELS_API_KEY", "").strip()
PIXABAY_API_KEY = os.environ.get("PIXABAY_API_KEY", "").strip()

GEMINI_MODELS = ["gemini-flash-latest", "gemini-3.5-flash", "gemini-flash-lite-latest", "gemini-3.5-flash-lite"]

MALE_VOICE = os.environ.get("MALE_VOICE", "").strip() or "Charon"
VOICES = {"male": [("gemini", MALE_VOICE), ("edge", "bn-IN-BashkarNeural")]}

FPS = 30
FORMATS = {
    "short": {"w": 1080, "h": 1920, "min_sec": 35, "max_sec": 55},
    "long": {"w": 1920, "h": 1080, "min_sec": 180, "max_sec": 300},
}

DISCLAIMER = "এই গল্পটি সম্পূর্ণ কাল্পনিক। বাস্তবের কোনো মানুষ, বাড়ি বা ঘটনার সঙ্গে এর কোনো মিল নেই।"

# সিউড়ির পাড়া (ডাকঘর/সরকারি তালিকা ও বিশ্বকোষে পাওয়া নাম) — ইচ্ছে মতো বদলানো যাবে
PARAS = ["বড়বাগান", "ডাঙ্গালপাড়া", "হাটজন বাজার", "সবুজপল্লী", "সেহারাপাড়া", "রবীন্দ্রপল্লী", "কেন্দুয়া"]
