"""Quick pre-publish check for a finished 9:16 Short (rebuilt 2026-12-08).
usage: python3 -I virality_check.py short.mp4 spec.json
Prints PASS/FAIL lines: duration, resolution, loudness, cuts, hook/pop/verdict/question present,
captions coverage, early loudness (payoff in second 1)."""
import json, subprocess, sys, re

mp4, specp = sys.argv[1], sys.argv[2]
spec = json.load(open(specp))
res = []

def ok(name, cond, info=""):
    res.append(cond); print(("PASS " if cond else "FAIL ") + name + (f"  ({info})" if info else ""))

p = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", mp4],
                              capture_output=True, text=True).stdout)
v = [s for s in p["streams"] if s["codec_type"] == "video"][0]
dur = float(p["format"]["duration"])
ok("duration 10-25 s", 10 <= dur <= 25.5, f"{dur:.1f}s")
ok("1080x1920", (v["width"], v["height"]) == (1080, 1920), f"{v['width']}x{v['height']}")
ok("has audio", any(s["codec_type"] == "audio" for s in p["streams"]))
r = subprocess.run(["ffmpeg", "-hide_banner", "-i", mp4, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r)
lufs = float(m[-1]) if m else -99
ok("loudness -18..-10 LUFS", -18 <= lufs <= -10, f"{lufs} LUFS")
# early energy: mean volume of first 1.5 s vs whole
def meanvol(a, b):
    o = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(a), "-t", str(b - a), "-i", mp4, "-af", "volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    mm = re.search(r"mean_volume: (-?[\d.]+)", o); return float(mm.group(1)) if mm else -99
e1, eall = meanvol(0, 1.5), meanvol(0, dur)
ok("sound in second 1 (not quiet open)", e1 >= eall - 6, f"first1.5s {e1} dB vs all {eall} dB")
segs = spec.get("segments", [])
srcs = {s.get("vsrc", s["src"]) for s in segs}
ok(">=2 cuts or >=2 sources", len(segs) >= 3 or len(srcs) >= 2, f"{len(segs)} segments, {len(srcs)} sources")
ok("hook text", bool(spec.get("hook")) and len(spec["hook"].split()) <= 10, spec.get("hook", ""))
ok("context pop", len(spec.get("pops", [])) >= 1)
ok("verdict + question", bool(spec.get("verdict")) and spec.get("question", "").strip().endswith("?"))
ok("captions source", bool(spec.get("words")))
print("RESULT:", "PASS" if all(res) else f"{res.count(False)} FAIL")
