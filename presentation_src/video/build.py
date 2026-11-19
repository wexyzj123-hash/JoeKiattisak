"""ประกอบวิดีโอนำเสนอ E-Checksheet (1920×1080 · 30fps)
ฉาก = สไลด์จากเด็คคณะกรรมการ + ซูมช้า (Ken Burns) · ต่อฉากด้วย crossfade · ซับไตเติลแถบล่าง (ASS) ·
เสียงพากย์วางตามเวลาของแต่ละบรรทัด · เพลงประกอบสังเคราะห์เอง (ไม่มีลิขสิทธิ์) หรี่ลงอัตโนมัติขณะพูด · -16 LUFS
ผลลัพธ์: out/E-Checksheet_Presentation_Video.mp4 · .srt · voice_only.wav"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lines as L  # noqa: E402

OUT = os.path.join(HERE, "out")
SEG = os.path.join(OUT, "seg")
os.makedirs(SEG, exist_ok=True)
FPS = 30
LEAD, GAP, TAIL, XF = 0.7, 0.45, 1.0, 0.7
dur = json.load(open(os.path.join(HERE, "voice", "durations.json")))


def run(cmd):
    subprocess.run(cmd, check=True)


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


# ── เวลาของแต่ละฉาก / บรรทัด ──
plan, t0 = [], 0.0
for i, (sid, slide, ls) in enumerate(L.SCENES):
    t = LEAD
    items = []
    for say, sub in ls:
        d = dur[L.key(say)]
        items.append((t, d, say, sub))
        t += d + GAP
    length = t - GAP + TAIL
    plan.append({"id": sid, "slide": slide, "start": t0, "len": length, "items": items})
    t0 += length - XF
total = t0 + XF

# ── วิดีโอแต่ละฉาก: ซูมช้าจากสไลด์ ──
moves = [("1.0", "1.055", "c"), ("1.055", "1.0", "c"), ("1.0", "1.05", "l"), ("1.0", "1.05", "r")]
for i, sc in enumerate(plan):
    img = os.path.join(HERE, "slides", f"s-{sc['slide']:02d}.png")
    n = int(round(sc["len"] * FPS))
    z0, z1, side = moves[i % len(moves)]
    z = f"({z0}+({z1}-{z0})*on/{n})"
    x = {"c": "(iw-iw/zoom)/2", "l": "(iw-iw/zoom)*0.35", "r": "(iw-iw/zoom)*0.65"}[side]
    y = "(ih-ih/zoom)/2"
    out = os.path.join(SEG, f"{i:02d}.mp4")
    vf = (f"scale=3840:2160:flags=lanczos,zoompan=z='{z}':x='{x}':y='{y}':d={n}:s=1920x1080:fps={FPS},"
          f"format=yuv420p")
    run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", img, "-vf", vf, "-frames:v", str(n),
         "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-r", str(FPS), out])
    print(f"ฉาก {i + 1:02d} {sc['id']:<14} {sc['len']:5.1f}s @ {sc['start']:6.1f}s", flush=True)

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

# ── ซับไตเติล (ASS สำหรับฝังในภาพ + SRT แยกไฟล์) ──
events = []
for sc in plan:
    for (t, d, say, sub) in sc["items"]:
        cs = chunks(sub)
        tot = sum(len(c) for c in cs)
        a = sc["start"] + t
        for c in cs:
            b = a + d * len(c) / tot
            events.append((a, b, c))
            a = b
ass = os.path.join(OUT, "subs.ass")
with open(ass, "w", encoding="utf-8") as fh:
    fh.write("[Script Info]\nScriptType: v4.00+\nPlayResX: 1920\nPlayResY: 1080\nWrapStyle: 2\n\n"
             "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
             "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
             "Style: Sub,Noto Sans Thai,42,&H00FFFFFF,&H00FFFFFF,&H00301A0A,&H00000000,-1,0,0,0,100,100,0,0,1,1,0,2,80,80,22,222\n\n"
             "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    for a, b, c in events:
        fh.write(f"Dialogue: 0,{ts_ass(a)},{ts_ass(b - 0.04)},Sub,,0,0,0,,{c}\n")
with open(os.path.join(OUT, "E-Checksheet_Presentation_Video.srt"), "w", encoding="utf-8") as fh:
    for k, (a, b, c) in enumerate(events, 1):
        fh.write(f"{k}\n{ts_srt(a)} --> {ts_srt(b - 0.04)}\n{c}\n\n")

# ── เสียงพากย์ ──
vin, vf, k = [], [], 0
for sc in plan:
    for (t, d, say, sub) in sc["items"]:
        vin += ["-i", os.path.join(HERE, "voice", L.key(say) + ".wav")]
        ms = int(round((sc["start"] + t) * 1000))
        vf.append(f"[{k}:a]adelay={ms}|{ms},apad[a{k}]"); k += 1
voice = os.path.join(OUT, "voice_only.wav")
vf.append("".join(f"[a{j}]" for j in range(k)) + f"amix=inputs={k}:normalize=0:duration=longest,atrim=0:{total:.3f}[v]")
run(["ffmpeg", "-y", "-loglevel", "error", *vin, "-filter_complex", ";".join(vf), "-map", "[v]", "-ar", "48000", "-ac", "1", voice])

# ── เพลงประกอบ: คอร์ดนุ่ม (สังเคราะห์) ──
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

# ── รวม: ภาพ + ซับ + เสียงพากย์ + เพลง (หรี่อัตโนมัติขณะพูด) → -16 LUFS ──
final = os.path.join(OUT, "E-Checksheet_Presentation_Video.mp4")
afc = ("[2:a]asplit=2[sc][vo];[1:a]volume=0.55[m];[m][sc]sidechaincompress=threshold=0.02:ratio=12:attack=25:release=600[duck];"
       "[duck][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-16:TP=-1.5:LRA=8,aresample=48000[aout]")
subs = ass.replace("\\", "\\\\").replace(":", "\\:")
run(["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-i", music, "-i", voice, "-filter_complex",
     f"[0:v]drawbox=x=0:y=992:w=iw:h=88:color=0x0F1B3D@1.0:t=fill,ass='{subs}'[vs];{afc}", "-map", "[vs]", "-map", "[aout]", "-c:v", "libx264", "-preset", "slow", "-crf", "19",
     "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-movflags", "+faststart", final])
print(f"รวม {total:.1f} วินาที → {final}")
