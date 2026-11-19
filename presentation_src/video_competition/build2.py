"""ประกอบวิดีโอประกวด E-Checksheet (1920×1080 · 30fps)
ฉากสไลด์: ซูมช้า + ซับแถบล่าง · ฉากสาธิต: คลิปหน้าจอจริง แบ่งช่วงตามบทพากย์ ถ้าเสียงยาวกว่าช่วง → ค้างภาพท้ายช่วง (ไม่เร่งเสียง)
เสียงพากย์วางตามเวลา · เพลงสังเคราะห์หรี่ขณะพูด · -16 LUFS
ใช้: python build2.py VOICE_DIR"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
S = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import lines2 as L  # noqa: E402

VOICE = sys.argv[1]
OUT = os.path.join(HERE, "out")
SEG = os.path.join(OUT, "seg")
os.makedirs(SEG, exist_ok=True)
FPS = 30
LEAD, GAP, TAIL, XF = 0.7, 0.45, 1.0, 0.7
PAD = 0.35            # ช่องว่างหลังเสียงในคลิปสาธิต
CLIPS = os.path.join(S, "vid", "clips")
caps = json.load(open(os.path.join(S, "vid", "caps.json")))
dur = json.load(open(os.path.join(VOICE, "durations.json")))


def ts_srt(t):
    ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def ts_ass(t):
    cs = int(round(t * 100)); h, cs = divmod(cs, 360000); m, cs = divmod(cs, 6000); s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def chunks(text, maxlen=46):
    """แบ่งซับยาว ๆ เป็นช่วงสั้นตามตัวคั่น “ · ” แล้วตามช่องว่าง"""
    parts = [p.strip() for p in text.split(" · ")] if " · " in text else [text]
    out = []
    for p in parts:
        if len(p) <= maxlen:
            out.append(p); continue
        buf = ""
        for w in p.split(" "):
            if buf and len(buf) + 1 + len(w) > maxlen:
                out.append(buf); buf = w
            else:
                buf = (buf + " " + w).strip()
        if buf:
            out.append(buf)
    # รวมช่วงที่สั้นมาก
    merged = []
    for c in out:
        if merged and len(merged[-1]) + 3 + len(c) <= maxlen:
            merged[-1] = merged[-1] + " · " + c
        else:
            merged.append(c)
    return merged


def run(cmd):
    subprocess.run(cmd, check=True)


def enc(extra_in, vf, n, out):
    run(["ffmpeg", "-y", "-loglevel", "error", *extra_in, "-vf", vf, "-frames:v", str(n),
         "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-r", str(FPS), out])


plan, t0 = [], 0.0
moves = [("1.0", "1.055", "c"), ("1.055", "1.0", "c"), ("1.0", "1.05", "l"), ("1.0", "1.05", "r")]
for i, sc in enumerate(L.SCENES):
    seg = os.path.join(SEG, f"{i:02d}.mp4")
    if sc[0] == "slide":
        _, sid, img, ls = sc
        t, items = LEAD, []
        for say, sub in ls:
            d = dur[L.key(say)]
            items.append((t, d, say, sub))
            t += d + GAP
        length = t - GAP + TAIL
        n = int(round(length * FPS))
        z0, z1, side = moves[i % len(moves)]
        z = f"({z0}+({z1}-{z0})*on/{n})"
        x = {"c": "(iw-iw/zoom)/2", "l": "(iw-iw/zoom)*0.35", "r": "(iw-iw/zoom)*0.65"}[side]
        enc(["-loop", "1", "-i", img],
            f"scale=3840:2160:flags=lanczos,zoompan=z='{z}':x='{x}':y='(ih-ih/zoom)/2':d={n}:s=1920x1080:fps={FPS},format=yuv420p",
            n, seg)
        plan.append({"id": sid, "kind": "slide", "start": t0, "len": length, "items": items})
    else:
        name = sc[1]
        cl = L.clip_lines(caps, name)
        cdur = caps[name]["dur"]
        bounds = [0.0] + [t for t, _, _ in cl[1:]] + [cdur]   # ช่วงที่ i ครอบบรรทัดที่ i (ช่วงแรกรวมช่วงนำ)
        parts, items, acc = [], [], 0.0
        for j, (tv, say, sub) in enumerate(cl):
            a, b = bounds[j], bounds[j + 1]
            d = dur[L.key(say)]
            need = (tv - a) + d + PAD               # เวลาเริ่มพูดในช่วง + ความยาวเสียง + ช่องว่าง
            hold = max(0.0, need - (b - a))
            p = os.path.join(SEG, f"{i:02d}_{j:02d}.mp4")
            vf = f"trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS"
            if hold > 0:
                vf += f",tpad=stop_mode=clone:stop_duration={hold:.3f}"
            n = int(round((b - a + hold) * FPS))
            enc(["-i", os.path.join(CLIPS, name + ".mp4")], vf + ",format=yuv420p", n, p)
            items.append((acc + (tv - a), d, say, sub))
            acc += n / FPS
            parts.append(p)
        lst = os.path.join(SEG, f"{i:02d}.txt")
        open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", seg])
        plan.append({"id": name, "kind": "clip", "start": t0, "len": acc, "items": items})
    print(f"ฉาก {i + 1:02d} {plan[-1]['id']:<9} {plan[-1]['len']:5.1f}s @ {t0:6.1f}s", flush=True)
    t0 += plan[-1]["len"] - XF
total = t0 + XF

# ── ต่อฉาก (crossfade) ──
files = [os.path.join(SEG, f"{i:02d}.mp4") for i in range(len(plan))]
inp = sum((["-i", f] for f in files), [])
fc, last = [], "[0:v]"
for i in range(1, len(files)):
    fc.append(f"{last}[{i}:v]xfade=transition=fade:duration={XF}:offset={plan[i]['start']:.3f}[x{i}]")
    last = f"[x{i}]"
fc.append(f"{last}fade=t=in:st=0:d=0.6,fade=t=out:st={total - 1.0:.3f}:d=1.0[vout]")
video = os.path.join(OUT, "video_only.mp4")
run(["ffmpeg", "-y", "-loglevel", "error", *inp, "-filter_complex", ";".join(fc), "-map", "[vout]",
     "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS), video])

# ── ซับไตเติล: ฉากสไลด์ฝังในภาพ (แถบล่าง) · ฉากสาธิตมีคำบรรยายบนจออยู่แล้ว → ใส่เฉพาะไฟล์ SRT ──
burn, srt = [], []
for sc in plan:
    for (t, d, say, sub) in sc["items"]:
        cs = chunks(sub)
        tot = sum(len(c) for c in cs)
        a = sc["start"] + t
        for c in cs:
            b = a + d * len(c) / tot
            srt.append((a, b, c))
            if sc["kind"] == "slide":
                burn.append((a, b, c))
            a = b
ass = os.path.join(OUT, "subs.ass")
with open(ass, "w", encoding="utf-8") as fh:
    fh.write("[Script Info]\nScriptType: v4.00+\nPlayResX: 1920\nPlayResY: 1080\nWrapStyle: 2\n\n"
             "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
             "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
             "Style: Sub,Noto Sans Thai,42,&H00FFFFFF,&H00FFFFFF,&H00301A0A,&H00000000,-1,0,0,0,100,100,0,0,1,1,0,2,80,80,22,222\n\n"
             "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    for a, b, c in burn:
        fh.write(f"Dialogue: 0,{ts_ass(a)},{ts_ass(b - 0.04)},Sub,,0,0,0,,{c}\n")
NAME = "E-Checksheet_Competition_Video"
with open(os.path.join(OUT, NAME + ".srt"), "w", encoding="utf-8") as fh:
    for k, (a, b, c) in enumerate(srt, 1):
        fh.write(f"{k}\n{ts_srt(a)} --> {ts_srt(b - 0.04)}\n{c}\n\n")

# ── เสียงพากย์ ──
vin, vf, k = [], [], 0
for sc in plan:
    for (t, d, say, sub) in sc["items"]:
        vin += ["-i", os.path.join(VOICE, L.key(say) + ".wav")]
        ms = int(round((sc["start"] + t) * 1000))
        vf.append(f"[{k}:a]adelay={ms}|{ms},apad[a{k}]")
        k += 1
voice = os.path.join(OUT, "voice_only.wav")
vf.append("".join(f"[a{j}]" for j in range(k)) + f"amix=inputs={k}:normalize=0:duration=longest,atrim=0:{total:.3f}[v]")
run(["ffmpeg", "-y", "-loglevel", "error", *vin, "-filter_complex", ";".join(vf), "-map", "[v]", "-ar", "48000", "-ac", "1", voice])

# ── เพลงประกอบ (สังเคราะห์ ไม่มีลิขสิทธิ์) ──
chords = [(220.00, 277.18, 329.63), (196.00, 246.94, 293.66), (174.61, 220.00, 261.63), (196.00, 246.94, 329.63)]
bar, expr = 4.0, []
for j, (f1, f2, f3) in enumerate(chords):
    win = f"between(mod(t,{bar * 4}),{j * bar},{(j + 1) * bar})"
    env = f"(0.5-0.5*cos(2*PI*mod(t,{bar})/{bar}))"
    tone = "+".join(f"sin(2*PI*{f}*t)+0.3*sin(4*PI*{f}*t)" for f in (f1, f2, f3))
    expr.append(f"{win}*{env}*({tone})")
music = os.path.join(OUT, "music.wav")
run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"aevalsrc=exprs='0.04*({'+'.join(expr)})':s=48000:d={total:.2f}",
     "-af", f"lowpass=f=1600,aecho=0.8:0.7:120|260:0.25|0.18,afade=t=in:d=2,afade=t=out:st={total - 3:.2f}:d=3",
     "-ac", "1", music])

# ── รวม ── (แถบซับเฉพาะช่วงฉากสไลด์)
en = "+".join(f"between(t,{sc['start']:.3f},{sc['start'] + sc['len']:.3f})" for sc in plan if sc["kind"] == "slide")
final = os.path.join(OUT, NAME + ".mp4")
afc = ("[2:a]asplit=2[sc][vo];[1:a]volume=0.45[m];[m][sc]sidechaincompress=threshold=0.02:ratio=12:attack=25:release=600[duck];"
       "[duck][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-16:TP=-1.5:LRA=8,aresample=48000[aout]")
subs = ass.replace("\\", "\\\\").replace(":", "\\:")
run(["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-i", music, "-i", voice, "-filter_complex",
     f"[0:v]drawbox=x=0:y=992:w=iw:h=88:color=0x0F1B3D@1.0:t=fill:enable='{en}',ass='{subs}'[vs];{afc}",
     "-map", "[vs]", "-map", "[aout]", "-c:v", "libx264", "-preset", "slow", "-crf", "19",
     "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-movflags", "+faststart", final])
json.dump([{k: v for k, v in sc.items() if k != "items"} | {"items": [(round(t, 2), round(d, 2), s) for t, d, s, _ in sc["items"]]}
           for sc in plan], open(os.path.join(OUT, "plan.json"), "w"), ensure_ascii=False, indent=1)
print(f"รวม {total:.1f} วินาที → {final}")
