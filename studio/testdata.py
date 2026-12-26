"""ইন্টারনেট ছাড়া পরীক্ষার শব্দ।"""
import subprocess


def fake_voice(text, path):
    dur = max(1.5, len(text) / 12)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"sine=frequency=220:duration={dur:.2f}", "-af", "volume=0.2", str(path)], check=True)
    return dur
