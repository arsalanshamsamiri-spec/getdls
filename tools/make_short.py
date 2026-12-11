"""v5-lite Short builder (rebuilt 2026-12-07 after the container reset).

python3 -I make_short.py spec.json yt,tt
spec = {
  "name": "x", "outdir": "...",
  "segments": [ {"src": path, "t0": s, "t1": s,           # video source window
                 "layout": "full"|"stack"|"stack3",
                 "crop": [x,y,w,h]                        # full: region scaled to fill 1080x1920
                 "top": [x,y,w,h], "bottom": [x,y,w,h],   # stack: top region + bottom region
                 "top_h": 820,                            # stack: height of the top panel
                 "cams": [[x,y,w,h],[x,y,w,h],[x,y,w,h]], # stack3: big cam + two small cams, game below
                 "game": [x,y,w,h],
                 "vsrc"/"vt0": optional other video source/time for a cutaway (audio stays src/t0..t1),
                 "reverse": false, "label": "REWIND"} ...],
  "words": {src_path: whisper_json_path},
  "hook": "TEXT", "hook_dur": 2.6,
  "pops": [{"t": out_s, "dur": s, "text": "..."}],
  "verdict": "...", "question": "...", "end_dur": 2.6,
  "bleep": ["fuck","shit",...]
}
"""
import json, os, subprocess, sys, math, re

W, H, FPS = 1080, 1920, 30
FONT = "Anton"
BAD = ["fuck", "fucking", "shit", "bitch", "nigga", "damn", "ass", "dick", "pussy"]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-3000:]); raise SystemExit("ffmpeg failed")


def sc(r, w, h):
    x, y, cw, ch = r
    return f"crop={cw}:{ch}:{x}:{y},scale={w}:{h}:flags=lanczos,setsar=1"


def seg_video_filter(s):
    L = s.get("layout", "full")
    if L == "full":
        return f"[0:v]{sc(s['crop'], W, H)}[v]"
    if L == "stack":
        th = s.get("top_h", 820)
        return (f"[0:v]split=2[a][b];[a]{sc(s['top'], W, th)}[t];[b]{sc(s['bottom'], W, H - th)}[u];"
                f"[t][u]vstack=2[v]")
    if L == "stack3":
        c0, c1, c2 = s["cams"]; bh = s.get("cam_h", 620); sh = s.get("small_h", 440)
        gh = H - bh - sh
        return (f"[0:v]split=4[a][b][c][d];[a]{sc(c0, W, bh)}[t0];[b]{sc(c1, W//2, sh)}[t1];"
                f"[c]{sc(c2, W//2, sh)}[t2];[d]{sc(s['game'], W, gh)}[g];[t1][t2]hstack=2[row];"
                f"[t0][row][g]vstack=3[v]")
    raise ValueError(L)


def render_segments(spec, tmp):
    parts = []; t_out = 0.0; cuts = []; wordmap = []
    bad = set(spec.get("bleep", BAD))
    for i, s in enumerate(spec["segments"]):
        dur = s["t1"] - s["t0"]
        vsrc = s.get("vsrc", s["src"]); vt0 = s.get("vt0", s["t0"])
        rev = s.get("reverse", False)
        speed = s.get("speed", 2.0 if rev else 1.0)
        out = f"{tmp}/seg{i}.mp4"
        vf = seg_video_filter(s)
        # bleeps inside this segment (source time)
        words = spec["_words"].get(s["src"], [])
        segw = [[w[0], min(w[1], s["t1"]), w[2]] for w in words if w[0] >= s["t0"] - 0.05 and w[0] < s["t1"] - 0.08]
        mg = []
        for w in segw:
            if re.sub(r"[^a-z]", "", w[2].lower()) in ("uh", "um"):
                continue
            if mg and re.match(r"^[,.]?\d", w[2]) and re.search(r"\d$", mg[-1][2]):
                mg[-1] = [mg[-1][0], w[1], mg[-1][2] + w[2]]; continue
            mg.append(list(w))
        segw = mg
        bl = [(w[0] - s["t0"], w[1] - s["t0"]) for w in segw
              if re.sub(r"[^a-z]", "", w[2].lower()) in bad or "*" in w[2]]
        af = "[1:a]aresample=48000,aformat=channel_layouts=stereo"
        for a, b in bl:
            af += f",volume=0:enable='between(t,{a:.2f},{b:.2f})'"
        af += "[a0]"
        if bl:
            beeps = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in bl)
            af += (f";sine=f=1000:d={dur:.2f}:r=48000,volume=0.25,aformat=channel_layouts=stereo,"
                   f"volume='if({beeps},1,0)':eval=frame[bp];[a0][bp]amix=2:normalize=0[a1]")
        else:
            af += ";[a0]anull[a1]"
        if rev:
            vf += f";[v]reverse,setpts=PTS/{speed}[v2]"
            af += f";[a1]areverse,atempo={speed}[a2]"
            vo, ao = "[v2]", "[a2]"
            dur_out = dur / speed
        else:
            vo, ao = "[v]", "[a1]"
            dur_out = dur
        if s.get("label"):
            vf += (f";{vo}drawtext=font={FONT}:text='{s['label']}':fontsize=80:fontcolor=white:"
                   f"borderw=6:bordercolor=black:x=(w-tw)/2:y=150[vl]")
            vo = "[vl]"
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{vt0:.3f}", "-t", f"{dur:.3f}", "-i", vsrc,
             "-ss", f"{s['t0']:.3f}", "-t", f"{dur:.3f}", "-i", s["src"],
             "-filter_complex", vf + ";" + af, "-map", vo, "-map", ao, "-r", str(FPS),
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "192k", "-ar", "48000", out])
        if not rev:
            for w in segw:
                wordmap.append((t_out + w[0] - s["t0"], t_out + w[1] - s["t0"], w[2], i))
        if i:
            cuts.append(t_out)
        parts.append(out); t_out += dur_out
    return parts, t_out, cuts, wordmap


def ass_time(t):
    t = max(0, t); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def esc(t):
    return t.replace("{", "(").replace("}", ")")


def build_ass(spec, total, wordmap, cta, path):
    bad = set(spec.get("bleep", BAD))
    cap_y = spec.get("cap_y", 1180)
    hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{FONT},104,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,1,0,1,7,2,5,60,60,0,1
Style: Hook,{FONT},96,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,1,0,3,18,0,8,50,50,170,1
Style: Pop,{FONT},80,&H0000E5FF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,1,0,1,6,2,5,60,60,0,1
Style: End,{FONT},84,&H00FFFFFF,&H00FFFFFF,&H00000000,&HC0000000,0,0,0,0,100,100,1,0,3,16,0,5,60,60,0,1
Style: Q,{FONT},76,&H0000E5FF,&H00FFFFFF,&H00000000,&HC0000000,0,0,0,0,100,100,1,0,3,16,0,5,60,60,0,1
Style: Cta,{FONT},54,&H00FFFFFF,&H00FFFFFF,&H000000CC,&H000000CC,0,0,0,0,100,100,1,0,3,10,0,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    end_dur = spec.get("end_dur", 2.6); t_end = total - end_dur
    # captions: chunks of up to 3 words, break on long gaps
    chunks = []; cur = []
    for w in wordmap:
        if w[0] >= t_end - 0.05:
            break
        if cur and (len(cur) >= 3 or w[0] - cur[-1][1] > 0.6 or cur[-1][2][-1:] in '.?!' or cur[-1][3] != w[3]):
            chunks.append(cur); cur = []
        cur.append(w)
    if cur: chunks.append(cur)
    for k, c in enumerate(chunks):
        a = c[0][0]; b = min(c[-1][1] + 0.25, t_end)
        if k + 1 < len(chunks):
            b = min(b, chunks[k + 1][0][0] - 0.01)
        txt = " ".join("#@!%" if re.sub(r"[^a-z]", "", x[2].lower()) in bad else x[2] for x in c)
        txt = re.sub(r"\s+([,.?!])", r"\1", txt).upper()
        ev.append((1, a, b, "Cap", f"{{\\pos(540,{cap_y})\\fscx80\\fscy80\\t(0,90,\\fscx100\\fscy100)}}{esc(txt)}"))
    hy = spec.get("hook_y")
    ev.append((2, 0, spec.get("hook_dur", 2.6), "Hook", (f"{{\\an5\\pos(540,{hy})}}" if hy else "") + esc(spec["hook"])))
    for p in spec.get("pops", []):
        y = p.get("y", 460)
        ev.append((3, p["t"], p["t"] + p.get("dur", 2.2), "Pop",
                   f"{{\\pos(540,{y})\\fscx60\\fscy60\\t(0,120,\\fscx105\\fscy105)\\t(120,200,\\fscx100\\fscy100)}}{esc(p['text'])}"))
    ev.append((4, t_end, total, "End", f"{{\\pos(540,700)}}{esc(spec['verdict'])}"))
    ev.append((4, t_end + 0.3, total, "Q", f"{{\\pos(540,1000)}}{esc(spec['question'])}"))
    ev.append((5, total / 2 - 0.5, total, "Cta", f"{{\\pos(540,{spec.get('cta_y',1500)})}}{cta}"))
    with open(path, "w") as f:
        f.write(hdr)
        for l, a, b, st, tx in ev:
            f.write(f"Dialogue: {l},{ass_time(a)},{ass_time(b)},{st},,0,0,0,,{tx}\n")


def main():
    spec = json.load(open(sys.argv[1])); targets = (sys.argv[2] if len(sys.argv) > 2 else "yt,tt").split(",")
    outdir = spec.get("outdir", os.path.dirname(os.path.abspath(sys.argv[1])))
    tmp = f"{outdir}/tmp_{spec['name']}"; os.makedirs(tmp, exist_ok=True)
    spec["_words"] = {}
    for src, jp in spec.get("words", {}).items():
        fx = {k.lower(): v for k, v in spec.get("fix", {}).items()}
        ws = [w for s in json.load(open(jp)) for w in s["w"]]
        for w in ws:
            core = re.sub(r"[^\w$]", "", w[2]).lower()
            if core in fx:
                w[2] = w[2].lower().replace(core, fx[core]) if core in w[2].lower() else fx[core]
        spec["_words"][src] = ws
    parts, total, cuts, wordmap = render_segments(spec, tmp)
    with open(f"{tmp}/list.txt", "w") as f:
        f.writelines(f"file '{p}'\n" for p in parts)
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{tmp}/list.txt", "-c", "copy", f"{tmp}/joined.mp4"])
    # whoosh sfx
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anoisesrc=d=0.4:c=pink:r=48000:a=0.6",
         "-af", "highpass=f=900,lowpass=f=6000,afade=t=in:d=0.15,afade=t=out:st=0.2:d=0.2,aformat=channel_layouts=stereo",
         f"{tmp}/whoosh.wav"])
    flash = "".join(f",drawbox=x=0:y=0:w=iw:h=ih:color=white@0.85:t=fill:enable='between(t,{c - 0.02:.2f},{c + 0.07:.2f})'" for c in cuts)
    cta_txt = {"yt": "LIKE + SUBSCRIBE", "tt": "FOLLOW FOR MORE", "ig": "FOLLOW FOR MORE"}
    done = set()
    for tg in targets:
        key = "yt" if tg == "yt" else "tt"
        if key in done:
            continue
        done.add(key)
        ass = f"{tmp}/{key}.ass"; build_ass(spec, total, wordmap, cta_txt[tg], ass)
        ins = ["-i", f"{tmp}/joined.mp4"]; amix = "[0:a]volume=1.0[m0]"; labels = "[m0]"
        for j, c in enumerate(cuts):
            ins += ["-i", f"{tmp}/whoosh.wav"]
            d = int(max(0, c - 0.18) * 1000)
            amix += f";[{j + 1}:a]adelay={d}|{d},volume=0.7[w{j}]"; labels += f"[w{j}]"
        amix += f";{labels}amix={len(cuts) + 1}:normalize=0,alimiter=limit=0.95,loudnorm=I=-14:TP=-1.5:LRA=11[a]"
        out = f"{outdir}/{spec['name']}_{key}.mp4"
        run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex",
             f"[0:v]eq=contrast=1.06:saturation=1.12{flash},ass={ass}:fontsdir=/usr/share/fonts[v];{amix}",
             "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", out])
        print("wrote", out, f"{total:.2f}s", "cuts", [round(c, 2) for c in cuts])


if __name__ == "__main__":
    main()
