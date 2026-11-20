"""ประกอบวิดีโอประกวด v3 (≤ 3 นาที · เสียงย่อหน้าต่อเนื่อง) (1920×1080 · 30fps)
· ภาพนิ่ง ไม่มีการซูม/เลื่อน (ไม่สั่น) · เนื้อหาอยู่ในกรอบ 1600×900 มุมโค้ง พื้นหลังกรมท่า
· ซับ 2 ภาษาใต้กรอบ (ไทยบน · อังกฤษล่าง) ไม่บังเนื้อหา · SRT แยก ไทย / อังกฤษ / 2 ภาษา
· เสียงพากย์ ElevenLabs (มาสเตอร์แล้ว) วางตามเวลา · เพลงประกอบสังเคราะห์ หรี่อัตโนมัติขณะพูด · -16 LUFS"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import script4 as SC  # noqa: E402

OUT = os.path.join(HERE, "out")
SEG = os.path.join(OUT, "seg")
os.makedirs(SEG, exist_ok=True)
W, H, FPS = 1920, 1080, 30
FX, FY, FW, FH, R = 160, 22, 1600, 900, 22          # กรอบเนื้อหา
LEAD, TAIL, XF = 0.55, 0.95, 0.5
TAILMAX = 2.6     # ฉากสาธิต: ช่วงหลังเสียงจบ ถ้ายาวกว่านี้ เร่งภาพ (time-lapse) ให้เหลือเท่านี้
NAME = "E-Checksheet_Competition_Video"
TH_FONT, EN_FONT = "/root/.fonts/NotoSansThai-700.ttf", "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
Z = os.path.join(HERE, "z")
BZ = json.load(open(os.path.join(Z, "bounds.json")))
caps = json.load(open(os.path.join(HERE, "caps4.json")))


def run(cmd):
    subprocess.run(cmd, check=True)


# ── พื้นหลัง + เงา + หน้ากากมุมโค้ง ──
def stage():
    bg = Image.new("RGB", (W, H))
    px = bg.load()
    for y in range(H):
        for x in range(0, W):
            t = (x / W) * 0.55 + (y / H) * 0.45
            r, g, b = (int(11 + 10 * t), int(20 + 18 * t), int(52 + 40 * t))
            px[x, y] = (r, g, b)
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).rounded_rectangle((FX, FY + 10, FX + FW, FY + FH + 10), R, fill=170)
    sh = sh.filter(ImageFilter.GaussianBlur(22))
    bgs = Image.composite(Image.new("RGB", (W, H), (3, 6, 18)), bg, sh)
    ImageDraw.Draw(bgs).rounded_rectangle((FX - 1, FY - 1, FX + FW + 1, FY + FH + 1), R + 1, outline=(64, 86, 150), width=2)
    bgs.save(os.path.join(OUT, "stage.png"))
    hole = Image.new("L", (W, H), 255)
    ImageDraw.Draw(hole).rounded_rectangle((FX, FY, FX + FW - 1, FY + FH - 1), R, fill=0)
    over = bgs.copy().convert("RGBA")
    over.putalpha(hole)
    over.save(os.path.join(OUT, "frame.png"))


stage()
STAGE, FRAME = os.path.join(OUT, "stage.png"), os.path.join(OUT, "frame.png")


def compose(src, n, out, still):
    """ฉาก = พื้นหลัง → เนื้อหา 1600×900 → กรอบมุมโค้ง"""
    inp = ["-loop", "1", "-i", STAGE] + (["-loop", "1", "-i", src] if still else ["-i", src]) + ["-loop", "1", "-i", FRAME]
    fc = (f"[1:v]scale={FW}:{FH}:flags=lanczos,setsar=1,format=rgb24[c];[0:v][c]overlay={FX}:{FY}[a];"
          f"[a][2:v]overlay=0:0,format=yuv420p[v]")
    run(["ffmpeg", "-y", "-loglevel", "error", *inp, "-filter_complex", fc, "-map", "[v]", "-frames:v", str(n),
         "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-tune", "stillimage" if still else "film", out])


# ── แผนเวลา ──
def timelapse(src, ve, out):
    """คลิปสาธิต: ปกติจนเสียงจบ +0.3s → ช่วงกลางเร่งให้เหลือ ≤ TAILMAX-1.5s → 1.2s สุดท้ายปกติ (ค้างภาพผลลัพธ์)"""
    cd = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src]))
    a, c = ve + 0.3, cd - 1.2
    if c - a <= TAILMAX - 1.5:
        return src, cd
    k = (c - a) / (TAILMAX - 1.5)
    fc = (f"[0:v]trim=0:{a:.3f},setpts=PTS-STARTPTS[p0];[0:v]trim={a:.3f}:{c:.3f},setpts=(PTS-STARTPTS)/{k:.4f}[p1];"
          f"[0:v]trim={c:.3f},setpts=PTS-STARTPTS[p2];[p0][p1][p2]concat=n=3:v=1:a=0,fps={FPS}[v]")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-filter_complex", fc, "-map", "[v]", "-c:v", "libx264", "-crf", "16", "-preset", "medium", out])
    print(f"   time-lapse x{k:.1f} ช่วง {a:.1f}-{c:.1f}s", flush=True)
    return out, a + (TAILMAX - 1.5) + 1.2


plan, t0 = [], 0.0
for i, sc in enumerate(SC.SCENES):
    kind, sid, img, ls = sc
    bz = BZ[sid]
    seg = os.path.join(SEG, f"{i:02d}.mp4")
    ends = bz["starts"][1:] + [bz["dur"]]
    if kind == "slide":
        items = [(LEAD + st, en - st, key, say, th, en_) for (key, say, th, en_), st, en in zip(ls, bz["starts"], ends)]
        length = round((LEAD + bz["dur"] + TAIL) * FPS) / FPS
        compose(img, int(round(length * FPS)), seg, True)
    else:
        mk = caps[sid]["marks"]
        v0 = mk[ls[0][0]]
        # ให้เสียงไหลต่อเนื่อง: ช่วงหยุดเพิ่มจากธรรมชาติได้ไม่เกิน 0.35s (ภาพอาจช้ากว่าเสียงเล็กน้อย)
        items = [(min(mk[key], v0 + st + 0.35), en - st, key, say, th, en_) for (key, say, th, en_), st, en in zip(ls, bz["starts"], ends)]
        ve = items[-1][0] + items[-1][1]
        src, cd = timelapse(os.path.join(HERE, "clips4", sid + ".mp4"), ve, os.path.join(SEG, f"{i:02d}_tl.mp4"))
        length = round(cd * FPS) / FPS
        compose(src, int(round(length * FPS)), seg, False)
    plan.append({"id": sid, "kind": kind, "start": t0, "len": length, "items": items, "starts": bz["starts"], "dur": bz["dur"]})
    print(f"ฉาก {i + 1:02d} {sid:<8} {length:5.1f}s @ {t0:6.1f}s", flush=True)
    t0 += length - XF
total = t0 + XF

# ── ต่อฉาก (crossfade) ──
files = [os.path.join(SEG, f"{i:02d}.mp4") for i in range(len(plan))]
inp = sum((["-i", f] for f in files), [])
fc, last = [], "[0:v]"
for i in range(1, len(files)):
    fc.append(f"{last}[{i}:v]xfade=transition=fade:duration={XF}:offset={plan[i]['start']:.3f}[x{i}]")
    last = f"[x{i}]"
fc.append(f"{last}fade=t=in:st=0:d=0.8,fade=t=out:st={total - 1.2:.3f}:d=1.2[vout]")
video = os.path.join(OUT, "video_only.mp4")
run(["ffmpeg", "-y", "-loglevel", "error", *inp, "-filter_complex", ";".join(fc), "-map", "[vout]",
     "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-pix_fmt", "yuv420p", "-r", str(FPS), video])

# ── ซับไตเติล 2 ภาษา ──
fth, fen = {}, {}


def fit(text, path, size, cache, maxw=1780):
    while size > 24:
        f = cache.setdefault(size, ImageFont.truetype(path, size))
        if f.getlength(text) <= maxw:
            return size
        size -= 2
    return size


def ts_ass(t):
    cs = int(round(t * 100)); h, cs = divmod(cs, 360000); m, cs = divmod(cs, 6000); s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def ts_srt(t):
    ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


events = []
for sc in plan:
    its = sc["items"]
    for j, (t, d, key, say, th, en) in enumerate(its):
        a = sc["start"] + t
        nxt = sc["start"] + its[j + 1][0] if j + 1 < len(its) else sc["start"] + sc["len"] - XF
        b = min(a + d + 0.5, nxt - 0.04)
        events.append((a, b, th, en))
ass = os.path.join(OUT, "subs.ass")
with open(ass, "w", encoding="utf-8") as fh:
    fh.write("[Script Info]\nScriptType: v4.00+\nPlayResX: 1920\nPlayResY: 1080\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n"
             "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
             "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
             "Style: TH,Noto Sans Thai,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,0,2,2,60,60,66,222\n"
             "Style: EN,Inter Medium,31,&H00FFE3C7,&H00FFE3C7,&H00000000,&H64000000,0,0,0,0,100,100,0.3,0,1,0,2,2,60,60,22,1\n\n"
             "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    for a, b, th, en in events:
        st = fit(th, TH_FONT, 40, fth)
        se = fit(en, EN_FONT, 31, fen)
        fh.write(f"Dialogue: 0,{ts_ass(a)},{ts_ass(b)},TH,,0,0,0,,{{\\fs{st}\\fad(120,120)}}{th}\n")
        fh.write(f"Dialogue: 0,{ts_ass(a)},{ts_ass(b)},EN,,0,0,0,,{{\\fs{se}\\fad(120,120)}}{en}\n")
for suf, pick in (("TH", lambda th, en: th), ("EN", lambda th, en: en), ("TH-EN", lambda th, en: th + "\n" + en)):
    with open(os.path.join(OUT, f"{NAME}.{suf}.srt"), "w", encoding="utf-8") as fh:
        for k, (a, b, th, en) in enumerate(events, 1):
            fh.write(f"{k}\n{ts_srt(a)} --> {ts_srt(b)}\n{pick(th, en)}\n\n")

# ── เสียงพากย์: ย่อหน้าต่อเนื่อง (ตัดแบ่งเฉพาะที่จุดหยุดหายใจระหว่างประโยค แล้ววางตามจังหวะภาพ) ──
vin, vf, k = [], [], 0
for sc in plan:
    src = os.path.join(Z, sc["id"] + ".wav")
    bnd = sc["starts"] + [sc["dur"]]
    for j, (t, d, key, say, th, en) in enumerate(sc["items"]):
        vin += ["-i", src]
        ms = int(round((sc["start"] + t) * 1000))
        vf.append(f"[{k}:a]atrim={bnd[j]:.3f}:{bnd[j + 1]:.3f},asetpts=PTS-STARTPTS,adelay={ms}|{ms},apad[a{k}]")
        k += 1
voice = os.path.join(OUT, "voice_only.wav")
vf.append("".join(f"[a{j}]" for j in range(k)) + f"amix=inputs={k}:normalize=0:duration=longest,atrim=0:{total:.3f}[v]")
run(["ffmpeg", "-y", "-loglevel", "error", *vin, "-filter_complex", ";".join(vf), "-map", "[v]", "-ar", "48000", "-ac", "1", voice])

# ── เพลงประกอบ: คอร์ดนุ่ม (สังเคราะห์ ไม่มีลิขสิทธิ์) ──
chords = [(220.00, 277.18, 329.63), (196.00, 246.94, 293.66), (174.61, 220.00, 261.63), (196.00, 246.94, 329.63)]
bar, expr = 4.0, []
for j, (f1, f2, f3) in enumerate(chords):
    win = f"between(mod(t,{bar * 4}),{j * bar},{(j + 1) * bar})"
    env = f"(0.5-0.5*cos(2*PI*mod(t,{bar})/{bar}))"
    tone = "+".join(f"sin(2*PI*{f}*t)+0.3*sin(4*PI*{f}*t)" for f in (f1, f2, f3))
    expr.append(f"{win}*{env}*({tone})")
music = os.path.join(OUT, "music.wav")
run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"aevalsrc=exprs='0.04*({'+'.join(expr)})':s=48000:d={total:.2f}",
     "-af", f"lowpass=f=1500,aecho=0.8:0.7:120|260:0.25|0.18,afade=t=in:d=2,afade=t=out:st={total - 3:.2f}:d=3", "-ac", "1", music])

# ── รวม ──
final = os.path.join(OUT, NAME + ".mp4")
afc = ("[2:a]asplit=2[sc][vo];[1:a]volume=0.26[m];[m][sc]sidechaincompress=threshold=0.02:ratio=14:attack=20:release=500[duck];"
       "[duck][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-15:TP=-1.5:LRA=7,aresample=48000[aout]")
subs = ass.replace("\\", "\\\\").replace(":", "\\:")
run(["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-i", music, "-i", voice, "-filter_complex",
     f"[0:v]ass='{subs}'[vs];{afc}", "-map", "[vs]", "-map", "[aout]", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
     "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-movflags", "+faststart", final])
json.dump([{"id": sc["id"], "kind": sc["kind"], "start": round(sc["start"], 2), "len": round(sc["len"], 2),
            "items": [(round(sc["start"] + t, 2), round(d, 2), th, en) for t, d, key, s, th, en in sc["items"]]} for sc in plan],
          open(os.path.join(OUT, "plan.json"), "w"), ensure_ascii=False, indent=1)
print(f"รวม {total:.1f} วินาที → {final}")
